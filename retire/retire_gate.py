#!/usr/bin/env python3
"""Donor retirement gate: prints GO only when strattester/meta_analyse can be deleted.

Read-only. Needs git + gh (authenticated) and network. Never deletes anything.

  python retire/retire_gate.py --archive . --receivers receivers.json [--settings-checked]

receivers.json maps repo -> list of refs that will become the receiving main lines, e.g.
  {"bybit-cluster-grid": ["claude/grid-donor-retire-20261213"], ...}
Checks:
  G1 git custody   live donor heads + refs/pull/* == archive refs/heads/mirror/<donor>/{heads,pull}/*
  G2 metadata      github-metadata SHA256SUMS valid; live issue/PR/comment counts == export
  G3 receivers     no workflow checkout, manifest/lock input, submodule or roster entry naming a donor
  G4 triage        every triage row has a terminal verdict or a decision id from DECISIONS.md
  G5 shared SHAs   UNI CI SHAs of strattester-era commits are reachable in Grid
  G6 settings      owner confirmed donor Actions secrets/variables/webhooks/environments (manual)
  G7 meta receivers every Meta table in UNI meta_tables (D6) has a receiver module on its owner's ref
                   that names the table and the export schema (--meta-ingest meta-ingest.json)
"""
import argparse, csv, hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path

OWNER = "YehorBabenko88"
DONORS = ("strattester", "meta_analyse")
DONOR_RE = re.compile(r"YehorBabenko88/(strattester|meta_analyse)\b|(^|[\s'\"/])(strattester|meta_analyse)/(pyproject\.toml|requirements[^\s'\"]*)", re.M)
TERMINAL = ("PORT", "COVERED", "EXPERIMENT_SUPERSEDED", "SUPERSEDED", "EQUIVALENT", "PORTED",
            "ARCHIVED_NOT_ADOPTED", "RECEIVER_HELD", "verdict")
DEPENDENCY_PATHS = re.compile(r"^(\.github/workflows/.+\.ya?ml|\.gitmodules|(.*/)?(pyproject\.toml|requirements[^/]*\.(txt|in|lock)|package\.json)|integration/[^/]+/input-provenance\.json|coordination/[^/]+\.json)$")
HISTORICAL = re.compile(r"^(release/evidence|acceptance/2026|docs/|integration/windows-candidate/|coordination/repository-audit\.json$)")  # dated snapshots


def run(*cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True).stdout


def ls_remote(url, pattern):
    out = {}
    for line in run("git", "ls-remote", url, pattern).splitlines():
        sha, ref = line.split("\t")
        out[ref] = sha
    return out


def g1(archive):
    problems = []
    # Remote refs of the archive repository (a local checkout does not hold the mirror branches).
    arch = ls_remote(f"https://github.com/{OWNER}/r41-custody-archive", "refs/heads/mirror/*")
    for donor in DONORS:
        live = ls_remote(f"https://github.com/{OWNER}/{donor}", "refs/heads/*")
        live.update(ls_remote(f"https://github.com/{OWNER}/{donor}", "refs/pull/*"))
        for ref, sha in live.items():
            kind, name = ("heads", ref[11:]) if ref.startswith("refs/heads/") else ("pull", ref[10:])
            if arch.get(f"refs/heads/mirror/{donor}/{kind}/{name}") != sha:
                problems.append(f"{donor}:{ref} {sha[:12]} not mirrored")
    return problems


def g2(archive):
    problems = []
    meta = Path(archive) / "github-metadata"
    for line in (meta / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(None, 1)
        if hashlib.sha256((meta / name).read_bytes()).hexdigest() != digest:
            problems.append(f"metadata digest mismatch {name}")
    for donor in DONORS:
        exported = len(json.loads((meta / donor / "issues.json").read_text()))
        comments = len(json.loads((meta / donor / "issue_comments.json").read_text()))
        live = int(run("gh", "api", "--paginate", f"repos/{OWNER}/{donor}/issues?state=all&per_page=100", "--jq", ".[].number").count("\n"))
        live_c = int(run("gh", "api", "--paginate", f"repos/{OWNER}/{donor}/issues/comments?per_page=100", "--jq", ".[].id").count("\n"))
        if (live, live_c) != (exported, comments):
            problems.append(f"{donor}: live issues/comments {live}/{live_c} != export {exported}/{comments}")
    return problems


def scan_tree(repo, ref, workdir):
    """Return donor-dependency hits in dependency-bearing files of repo@ref."""
    bare = Path(workdir) / f"{repo}.git"
    if not bare.exists():
        run("git", "init", "-q", "--bare", str(bare))
    run("git", "-C", str(bare), "fetch", "-q", "--depth=1", f"https://github.com/{OWNER}/{repo}", f"+refs/heads/{ref}:refs/c/{ref}")
    hits = []
    for path in run("git", "-C", str(bare), "ls-tree", "-r", "--name-only", f"refs/c/{ref}").splitlines():
        if not DEPENDENCY_PATHS.match(path) or HISTORICAL.match(path):
            continue
        text = run("git", "-C", str(bare), "show", f"refs/c/{ref}:{path}")
        for m in DONOR_RE.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            hits.append(f"{repo}@{ref}:{path}:{line}: {m.group(0).strip()}")
    return hits


def g3(receivers, workdir):
    problems = []
    for repo, refs in receivers.items():
        for ref in refs:
            problems += scan_tree(repo, ref, workdir)
    return problems


def g4(archive):
    """Every OWNER_DECISION row must map to a recorded decision; Codex rows use the Claude refinement."""
    problems = []
    root = Path(archive)
    ids = set(re.findall(r"\|\s*(D\d+)\s*\|", (root / "retire" / "DECISIONS.md").read_text()))
    with (root / "retire" / "decision-map.tsv").open(newline="") as fh:
        mapped = {(r["triage_file"], r["path"]): r["decision"] for r in csv.DictReader(fh, delimiter="\t")}
    for (name, path), dec in mapped.items():
        if dec not in ids:
            problems.append(f"{name}: {path} mapped to unknown decision {dec}")
    for tsv in sorted((root / "parity").rglob("triage-*.tsv")):
        if tsv.name == "triage-codex-research.tsv":
            continue  # superseded row-by-row by triage-codex-refined.tsv (47 OWNER_DECISION rows) + its 36 PORT rows
        with tsv.open(newline="") as fh:
            rows = list(csv.reader(fh, delimiter="\t"))
        has_header = rows and rows[0][0] == "path"
        col = rows[0].index("refined_verdict") if has_header and "refined_verdict" in rows[0] else 1
        for row in rows[1 if has_header else 0:]:
            verdict = row[col].split()[0] if len(row) > col and row[col].strip() else ""
            if verdict.startswith("OWNER_DECISION"):
                if (tsv.name, row[0]) not in mapped:
                    problems.append(f"{tsv.name}: {row[0]} OWNER_DECISION without decision")
            elif not verdict.startswith(TERMINAL):
                problems.append(f"{tsv.name}: {row[0]} non-terminal verdict {verdict!r}")
    codex = root / "parity" / "gap-20261213" / "triage-codex-research.tsv"
    if codex.exists():
        with codex.open(newline="") as fh:
            rows = list(csv.DictReader(fh, delimiter="\t"))
        with (codex.parent / "triage-codex-refined.tsv").open(newline="") as fh:
            refined = {r["path"] for r in csv.DictReader(fh, delimiter="\t")}
        for r in rows:
            if r["verdict"] != "PORT" and r["path"] not in refined:
                problems.append(f"triage-codex-research.tsv: {r['path']} {r['verdict']} not refined")
    return problems


def g5(receivers, workdir):
    """Every Grid commit pinned by UNI workflows (incl. strattester-era SHAs moved to Grid) must be fetchable from Grid."""
    problems = []
    probe = Path(workdir) / "grid-probe.git"
    run("git", "init", "-q", "--bare", str(probe))
    bare = Path(workdir) / "unified-system.git"
    seen = set()
    for ref in receivers.get("unified-system", []):
        for path in run("git", "-C", str(bare), "ls-tree", "-r", "--name-only", f"refs/c/{ref}", ".github/workflows").splitlines():
            text = run("git", "-C", str(bare), "show", f"refs/c/{ref}:{path}")
            for block in re.finditer(r"repository:\s*YehorBabenko88/bybit-cluster-grid\s*\n(?:\s*[a-z-]+:.*\n){0,4}?\s*ref:\s*([0-9a-f]{40})", text):
                sha = block.group(1)
                if sha in seen:
                    continue
                seen.add(sha)
                fetched = subprocess.run(["git", "-C", str(probe), "fetch", "-q", "--depth=1",
                                          f"https://github.com/{OWNER}/bybit-cluster-grid", sha], capture_output=True)
                if fetched.returncode:
                    problems.append(f"{path}: Grid SHA {sha[:12]} not fetchable from bybit-cluster-grid")
    return problems


META_SCHEMA = "uni.donor-retirement.meta-export.v1"
META_TABLES = "unified_system/donor_retirement/meta_tables.py"


def _show(repo, ref, path, workdir):
    bare = Path(workdir) / f"{repo}.git"
    if not bare.exists():
        run("git", "init", "-q", "--bare", str(bare))
    run("git", "-C", str(bare), "fetch", "-q", "--depth=1", f"https://github.com/{OWNER}/{repo}", f"+refs/heads/{ref}:refs/m/{ref}")
    try:
        return run("git", "-C", str(bare), "show", f"refs/m/{ref}:{path}")
    except subprocess.CalledProcessError:
        return None


def meta_receiver_map(source):
    """{receiver: [table, ...]} from UNI meta_tables.py, loaded in a fresh isolated interpreter."""
    code = ("import importlib.util,json,sys;s=importlib.util.spec_from_file_location('mt',sys.argv[1]);"
            "m=importlib.util.module_from_spec(s);sys.modules['mt']=m;s.loader.exec_module(m);print(json.dumps(m.receiver_map()))")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "meta_tables.py"
        path.write_text(source)
        return json.loads(run(sys.executable, "-I", "-c", code, str(path)))


def g7(receivers, meta_ingest, workdir):
    """meta_ingest: {receiver: [{"repo", "ref", "path"}, ...]}; paper_fills may be served by a separate module."""
    if meta_ingest is None:
        return ["no --meta-ingest map given"]
    problems = []
    uni_ref = receivers["unified-system"][0]
    source = _show("unified-system", uni_ref, META_TABLES, workdir)
    if source is None:
        return [f"unified-system@{uni_ref}: {META_TABLES} missing"]
    for receiver, tables in meta_receiver_map(source).items():
        modules = meta_ingest.get(receiver) or []
        if not modules:
            problems.append(f"{receiver}: no receiver module listed")
            continue
        texts = []
        for item in modules:
            if item["ref"] not in receivers.get(item["repo"], []):
                problems.append(f"{receiver}: {item['repo']}@{item['ref']} is not a final receiver ref")
            text = _show(item["repo"], item["ref"], item["path"], workdir)
            if text is None:
                problems.append(f"{receiver}: {item['repo']}@{item['ref']}:{item['path']} missing")
            else:
                texts.append(text)
        joined = "\n".join(texts)
        for table in tables:
            if not re.search(r"[\"']" + re.escape(table) + r"[\"']", joined):
                problems.append(f"{receiver}: table {table} not named by any receiver module")
        if texts and not any(META_SCHEMA in t for t in texts):
            problems.append(f"{receiver}: no receiver module names {META_SCHEMA}")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", default=".")
    ap.add_argument("--receivers", required=True)
    ap.add_argument("--settings-checked", action="store_true")
    ap.add_argument("--meta-ingest")
    a = ap.parse_args()
    receivers = json.loads(Path(a.receivers).read_text())
    meta_ingest = json.loads(Path(a.meta_ingest).read_text()) if a.meta_ingest else None
    with tempfile.TemporaryDirectory() as work:
        result = {"G1_git_custody": g1(a.archive), "G2_metadata": g2(a.archive),
                  "G3_receiver_dependencies": g3(receivers, work), "G4_triage": g4(a.archive),
                  "G5_shared_shas": g5(receivers, work),
                  "G6_settings": [] if a.settings_checked else ["owner has not confirmed donor Settings (secrets/vars/webhooks/environments)"],
                  "G7_meta_receivers": g7(receivers, meta_ingest, work)}
    verdict = "GO" if not any(result.values()) else "NO_GO"
    print(json.dumps({"verdict": verdict, "checks": {k: {"ok": not v, "problems": v[:50], "count": len(v)} for k, v in result.items()}}, indent=1))
    return 0 if verdict == "GO" else 1


if __name__ == "__main__":
    sys.exit(main())
