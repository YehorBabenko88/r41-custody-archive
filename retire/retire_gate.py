#!/usr/bin/env python3
"""Donor retirement gate: prints GO only when strattester/meta_analyse can be deleted.

Read-only. Needs git + gh (authenticated) and network. Never deletes anything.

  python retire/retire_gate.py --archive . --receivers receivers.json [--settings-checked]

receivers.json maps repo -> list of refs that will become the receiving main lines, e.g.
  {"bybit-cluster-grid": ["claude/grid-donor-retire-20261213"], ...}
Checks:
  G1 git custody   live donor heads + refs/pull/* == archive refs/heads/mirror/<donor>/{heads,pull}/*
  G2 metadata      github-metadata SHA256SUMS valid; full live versioned REST metadata content == digest-bound export
  G3 receivers     no workflow checkout, manifest/lock input, submodule or roster entry naming a donor
  G4 triage        every triage row has a terminal verdict or a decision id from DECISIONS.md
  G5 shared SHAs   UNI CI SHAs of strattester-era commits are reachable in Grid
  G6 settings      owner confirmed donor Actions secrets/variables/webhooks/environments (manual)
  G7 source coverage closed Meta table mapping, owner-bound declarations and non-stub APIs
  G8 preservation independent installed-dataset preservation/restore evidence (NOT_RUN; never inferred from source)
"""
import argparse, ast, csv, hashlib, json, re, subprocess, sys, tempfile
from pathlib import Path

OWNER = "YehorBabenko88"
DONORS = ("strattester", "meta_analyse")
DONOR_RE = re.compile(r"YehorBabenko88/(strattester|meta_analyse)\b|(^|[\s'\"/])(strattester|meta_analyse)/(pyproject\.toml|requirements[^\s'\"]*)", re.M)
TERMINAL = ("PORT", "COVERED", "EXPERIMENT_SUPERSEDED", "SUPERSEDED", "EQUIVALENT", "PORTED",
            "ARCHIVED_NOT_ADOPTED", "RECEIVER_HELD", "verdict")
DEPENDENCY_PATHS = re.compile(r"^(\.github/workflows/.+\.ya?ml|\.gitmodules|(.*/)?(pyproject\.toml|requirements[^/]*\.(txt|in|lock)|package\.json)|integration/.+\.json|docs/.*/cohort\.json|coordination/[^/]+\.json)$")
HISTORICAL = re.compile(r"^(release/evidence|acceptance/2026|integration/windows-candidate/|coordination/repository-audit\.json$)")  # dated snapshots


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


METADATA_ENDPOINTS = {
    "repo": "", "issues": "/issues?state=all&per_page=100",
    "pulls": "/pulls?state=all&per_page=100",
    "issue_comments": "/issues/comments?per_page=100",
    "review_comments": "/pulls/comments?per_page=100",
    "labels": "/labels?per_page=100", "milestones": "/milestones?state=all&per_page=100",
}


def _metadata_content(value, *, repository=False):
    """Canonical full REST objects: edits, IDs and pagination gaps all matter."""
    if repository:
        if not isinstance(value, dict) or type(value.get("id")) is not int:
            raise ValueError("invalid repository metadata")
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    if not isinstance(value, list) or any(not isinstance(x, dict) or type(x.get("id")) is not int for x in value):
        raise ValueError("invalid metadata records")
    if len({x["id"] for x in value}) != len(value):
        raise ValueError("duplicate metadata IDs")
    return json.dumps(sorted(value, key=lambda x: x["id"]), sort_keys=True,
                      separators=(",", ":"), ensure_ascii=True)


def g2(archive):
    problems = []
    meta = Path(archive) / "github-metadata"
    digests = {}
    try:
        for line in (meta / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split(None, 1)
            name = name.removeprefix("./")
            if (not re.fullmatch(r"[0-9a-f]{64}", digest) or name in digests
                    or Path(name).is_absolute() or ".." in Path(name).parts):
                raise ValueError("invalid manifest entry")
            digests[name] = digest
            if hashlib.sha256((meta / name).read_bytes()).hexdigest() != digest:
                problems.append(f"metadata digest mismatch {name}")
    except (OSError, ValueError):
        return ["metadata digest manifest invalid or unavailable"]
    for donor in DONORS:
        for name, suffix in METADATA_ENDPOINTS.items():
            relative = f"{donor}/{name}.json"
            if relative not in digests:
                problems.append(f"metadata file not digest-bound: {relative}")
                continue
            try:
                exported = json.loads((meta / relative).read_text(encoding="utf-8"))
                command = ["gh", "api", "-H", "Accept: application/vnd.github+json",
                           "-H", "X-GitHub-Api-Version: 2022-11-28"]
                if name != "repo":
                    command += ["--paginate", "--slurp"]
                live = json.loads(run(*command, f"repos/{OWNER}/{donor}{suffix}"))
                if name != "repo":
                    if not isinstance(live, list) or any(not isinstance(page, list) for page in live):
                        raise ValueError("invalid paginated metadata")
                    live = [row for page in live for row in page]
                if _metadata_content(exported, repository=name == "repo") != _metadata_content(live, repository=name == "repo"):
                    problems.append(f"live metadata content differs: {relative}; refresh export before retirement")
            except (OSError, ValueError, subprocess.CalledProcessError):
                # Never echo API bodies or command output into gate reports.
                problems.append(f"live metadata unavailable or invalid: {relative}")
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


def _grid_checkout_pins(text):
    """Parse YAML mappings, independent of order/quotes; ambiguous YAML fails closed."""
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("PyYAML required: install retire/requirements.txt") from exc
    class UniqueLoader(yaml.SafeLoader):
        pass
    def mapping(loader, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            if key in result:
                raise ValueError("duplicate YAML mapping key")
            result[key] = loader.construct_object(value_node, deep=deep)
        return result
    UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    try:
        workflow = yaml.load(text, Loader=UniqueLoader)
        jobs = workflow.get("jobs", {})
        if not isinstance(jobs, dict):
            raise ValueError("invalid workflow jobs")
        pins = []
        for job in jobs.values():
            if not isinstance(job, dict):
                raise ValueError("invalid workflow job")
            for step in job.get("steps", []):
                if not isinstance(step, dict):
                    raise ValueError("invalid workflow step")
                if not str(step.get("uses", "")).lower().startswith("actions/checkout@"):
                    continue
                options = step.get("with", {})
                if not isinstance(options, dict):
                    raise ValueError("invalid checkout inputs")
                repo = options.get("repository")
                if repo is None:
                    continue  # checkout of this Unified repository
                if not isinstance(repo, str) or "${{" in repo:
                    raise ValueError("unresolved checkout repository")
                if repo.lower() == f"{OWNER}/bybit-cluster-grid".lower():
                    sha = options.get("ref")
                    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
                        raise ValueError("Grid checkout requires immutable full SHA")
                    pins.append(sha)
        return pins
    except (yaml.YAMLError, AttributeError, TypeError) as exc:
        raise ValueError("invalid workflow YAML") from exc


def g5(receivers, workdir):
    """Verify every parsed Grid checkout pin is fetchable from its receiver."""
    problems = []
    probe = Path(workdir) / "grid-probe.git"
    run("git", "init", "-q", "--bare", str(probe))
    bare = Path(workdir) / "unified-system.git"
    seen = set()
    for ref in receivers.get("unified-system", []):
        for path in run("git", "-C", str(bare), "ls-tree", "-r", "--name-only", f"refs/c/{ref}", ".github/workflows").splitlines():
            if not path.endswith((".yml", ".yaml")):
                continue
            text = run("git", "-C", str(bare), "show", f"refs/c/{ref}:{path}")
            try:
                pins = _grid_checkout_pins(text)
            except ValueError as exc:
                problems.append(f"{path}: checkout pin verification unavailable: {exc}")
                continue
            for sha in pins:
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
    """Use the already frozen G3 commit; never re-fetch a moving ref per file."""
    bare = Path(workdir) / f"{repo}.git"
    if not bare.exists():
        run("git", "init", "-q", "--bare", str(bare))
    commit = None
    for namespace in ("c", "m"):
        try:
            candidate = run("git", "-C", str(bare), "rev-parse", "--verify",
                            f"refs/{namespace}/{ref}^{{commit}}").strip()
            if re.fullmatch(r"[0-9a-f]{40}", candidate):
                commit = candidate
                break
        except subprocess.CalledProcessError:
            pass
    if commit is None:
        run("git", "-C", str(bare), "fetch", "-q", "--depth=1", f"https://github.com/{OWNER}/{repo}", f"+refs/heads/{ref}:refs/m/{ref}")
        commit = run("git", "-C", str(bare), "rev-parse", "--verify", f"refs/m/{ref}^{{commit}}").strip()
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            return None
    try:
        return run("git", "-C", str(bare), "show", f"{commit}:{path}")
    except subprocess.CalledProcessError:
        return None


REQUIRED_META_TABLES = {
    "grid": ["candles", "executions", "data_gaps", "orderbook_observations", "open_interest_samples",
             "archive_sources", "historical_trades", "archive_import_checkpoints", "archive_coverage"],
    "math": ["profiles"],
    "terminan": ["paper_fills", "level_map", "level_sync_journal", "checkpoints"],
}
META_OWNER_REPOS = {"grid": "bybit-cluster-grid", "math": "math", "terminan": "Terminan"}
META_APIS = {"grid": {"verify_bundle", "ingest_bundle"},
             "math": {"verify_bundle", "ingest_bundle"},
             "terminan": {"verify_meta_export", "MetaLevelArchive.import_bundle", "PaperReplayLedger.import_meta_fills"}}


def meta_receiver_map(source):
    """Read versioned contract declarations without executing fetched Python."""
    tree = ast.parse(source)
    constants = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                constants[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
        if isinstance(node, ast.FunctionDef) and node.name == "receiver_map":
            body = [x for x in node.body if not (isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant))]
            if len(body) == 1 and isinstance(body[0], ast.Return):
                try:
                    return ast.literal_eval(body[0].value)
                except (ValueError, TypeError):
                    pass
    result = {receiver: [] for receiver in REQUIRED_META_TABLES}
    for node in tree.body:
        if (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "_TABLES" for t in node.targets)
                and isinstance(node.value, (ast.Tuple, ast.List))):
            for call in node.value.elts:
                if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name) or call.func.id != "_t" or len(call.args) < 4:
                    raise ValueError("unsupported Meta table declaration")
                name = ast.literal_eval(call.args[0])
                receiver_node = call.args[3]
                receiver = constants.get(receiver_node.id) if isinstance(receiver_node, ast.Name) else ast.literal_eval(receiver_node)
                if receiver not in result or not isinstance(name, str) or name in sum(result.values(), []):
                    raise ValueError("invalid or duplicate Meta table")
                result[receiver].append(name)
    return result


def _module_contract(source):
    """AST source coverage only, never proof that a dataset was ingested/restored."""
    tree = ast.parse(source)
    literals = set()
    apis = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            literals.update(n.value for n in ast.walk(node.value) if isinstance(n, ast.Constant) and isinstance(n.value, str))
    def implemented(node):
        return any(isinstance(x, ast.Call) for statement in node.body for x in ast.walk(statement))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and implemented(node):
            apis.add(node.name)
        elif isinstance(node, ast.ClassDef):
            for method in node.body:
                if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)) and implemented(method):
                    apis.add(node.name + "." + method.name)
    return literals, apis


def g7(receivers, meta_ingest, workdir):
    """SOURCE_COVERAGE only: declared v1 map, owner repository and non-stub APIs."""
    if meta_ingest is None:
        return ["no --meta-ingest map given"]
    problems = []
    if not isinstance(meta_ingest, dict) or set(meta_ingest) != set(REQUIRED_META_TABLES):
        return ["Meta ingest map must name exactly grid, math and terminan"]
    uni_refs = receivers.get("unified-system", [])
    if not uni_refs:
        return ["no final Unified receiver ref"]
    for uni_ref in uni_refs:
        source = _show("unified-system", uni_ref, META_TABLES, workdir)
        if source is None:
            problems.append(f"unified-system@{uni_ref}: {META_TABLES} missing")
            continue
        try:
            table_map = meta_receiver_map(source)
            if (not isinstance(table_map, dict) or set(table_map) != set(REQUIRED_META_TABLES)
                    or any(not isinstance(table_map[k], list) or set(table_map[k]) != set(v)
                           or len(table_map[k]) != len(v) for k, v in REQUIRED_META_TABLES.items())):
                raise ValueError("incomplete or changed v1 mapping")
        except (ValueError, TypeError, SyntaxError):
            problems.append(f"unified-system@{uni_ref}: invalid closed Meta v1 table mapping")
    for receiver, tables in REQUIRED_META_TABLES.items():
        modules = meta_ingest.get(receiver)
        if not isinstance(modules, list) or not modules:
            problems.append(f"{receiver}: no receiver module listed")
            continue
        literals, apis = set(), set()
        for item in modules:
            if not isinstance(item, dict) or set(item) != {"repo", "ref", "path"} or any(not isinstance(v, str) or not v for v in item.values()):
                problems.append(f"{receiver}: invalid receiver module descriptor")
                continue
            if item["repo"] != META_OWNER_REPOS[receiver]:
                problems.append(f"{receiver}: receiver module belongs to wrong owner repository")
                continue
            if item["ref"] not in receivers.get(item["repo"], []):
                problems.append(f"{receiver}: {item['repo']}@{item['ref']} is not a final receiver ref")
                continue
            if (not item["path"].endswith(".py") or Path(item["path"]).is_absolute()
                    or ".." in Path(item["path"]).parts):
                problems.append(f"{receiver}: invalid receiver module path")
                continue
            text = _show(item["repo"], item["ref"], item["path"], workdir)
            if text is None:
                problems.append(f"{receiver}: {item['repo']}@{item['ref']}:{item['path']} missing")
            else:
                try:
                    found, implemented = _module_contract(text)
                    literals.update(found); apis.update(implemented)
                except SyntaxError:
                    problems.append(f"{receiver}: invalid receiver module Python")
        for table in tables:
            if table not in literals:
                problems.append(f"{receiver}: table {table} not declared by any receiver module")
        if META_SCHEMA not in literals:
            problems.append(f"{receiver}: no receiver module declares {META_SCHEMA}")
        for api in sorted(META_APIS[receiver] - apis):
            problems.append(f"{receiver}: required non-stub API missing: {api}")
    return problems


PRESERVATION_SCHEMA = "custody.meta-preservation-readback.v1"


def _readback_bytes(root, relative):
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ValueError("invalid readback path")
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("readback path escapes evidence root")
    target = root / path
    for candidate in (target, *target.parents):
        if candidate == root.parent:
            break
        if candidate.is_symlink() or getattr(candidate, "is_junction", lambda: False)():
            raise ValueError("linked evidence path")
    if (not target.is_file() or target.resolve().is_relative_to(root.resolve()) is False
            or target.stat().st_nlink != 1 or target.stat().st_size > 256 * 1024 * 1024):
        raise ValueError("missing or oversized readback")
    return target.read_bytes()


def _canonical_rows(raw):
    count = 0
    for line in raw.splitlines(keepends=True):
        if not line.endswith(b"\n") or line.endswith(b"\r\n"):
            raise ValueError("noncanonical readback line ending")
        value = json.loads(line)
        if not isinstance(value, list):
            raise ValueError("readback row must be a canonical array")
        encoded = json.dumps(value, sort_keys=True, ensure_ascii=True,
                             separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"
        if encoded != line:
            raise ValueError("noncanonical readback row")
        count += 1
    return count


def g8(receivers, evidence_path, expected_sha256, expected_source_commit, workdir):
    """Verify independently pinned preservation artifact plus actual source/readback bytes.

    This is comparison evidence, not an attestation that a live database was tested.
    The expected artifact digest and donor source pin must come from an independent
    qualified handoff, never be computed by the gate from a caller's acceptance flag.
    """
    if evidence_path is None:
        return ["NOT_RUN: qualified Meta preservation/readback evidence not supplied"]
    try:
        if (not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
                or not isinstance(expected_source_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", expected_source_commit)):
            raise ValueError("independent artifact SHA256 and donor source commit required")
        path = Path(evidence_path).absolute()
        raw = _readback_bytes(path.parent, path.name)
        if hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise ValueError("qualified evidence artifact digest mismatch")
        value = json.loads(raw)
        if not isinstance(value, dict) or set(value) != {"schema", "source_commit", "receiver_refs", "source_inventory", "tables"}:
            raise ValueError("invalid closed preservation evidence schema")
        if value["schema"] != PRESERVATION_SCHEMA or value["source_commit"] != expected_source_commit:
            raise ValueError("preservation schema or donor pin mismatch")
        pins = {}
        if set(receivers) != {"bybit-cluster-grid", "math", "Terminan", "unified-system"}:
            raise ValueError("preservation requires all four final receivers")
        for repo, refs in receivers.items():
            if not isinstance(refs, list) or not refs:
                raise ValueError("empty final receiver refs")
            pins[repo] = {ref: run("git", "-C", str(Path(workdir) / f"{repo}.git"),
                                     "rev-parse", f"refs/c/{ref}^{{commit}}").strip() for ref in refs}
            if any(not re.fullmatch(r"[0-9a-f]{40}", pin) for pin in pins[repo].values()):
                raise ValueError("unresolved receiver commit")
        if value["receiver_refs"] != pins:
            raise ValueError("preservation receiver commit mismatch")
        tables = value["tables"]
        expected = {table: owner for owner, names in REQUIRED_META_TABLES.items() for table in names}
        inventory = value["source_inventory"]
        if (not isinstance(inventory, list) or any(not isinstance(x, str) for x in inventory)
                or len(inventory) != len(expected) or set(inventory) != set(expected)):
            raise ValueError("source inventory differs from the closed Meta v1 mapping")
        if not isinstance(tables, list) or len(tables) != len(expected):
            raise ValueError("preservation must cover every Meta v1 table")
        seen = set()
        files = set()
        for item in tables:
            if not isinstance(item, dict) or set(item) != {"table", "receiver", "source_rows", "received_rows", "restored_rows", "source_count", "received_count", "restored_count", "sha256"}:
                raise ValueError("invalid closed table readback witness")
            table = item["table"]
            if not isinstance(table, str) or table in seen or expected.get(table) != item["receiver"]:
                raise ValueError("duplicate or foreign preservation table")
            seen.add(table)
            counts = [item[k] for k in ("source_count", "received_count", "restored_count")]
            if (any(type(n) is not int or n < 0 for n in counts) or len(set(counts)) != 1
                    or not isinstance(item["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])):
                raise ValueError("invalid preservation row count or digest")
            for field in ("source_rows", "received_rows", "restored_rows"):
                relative = item[field]
                if not isinstance(relative, str):
                    raise ValueError("invalid witness path")
                identity = (path.parent / relative).resolve()
                if identity in files:
                    raise ValueError("source, received and restored witnesses must be independent files")
                files.add(identity)
                content = _readback_bytes(path.parent, relative)
                if hashlib.sha256(content).hexdigest() != item["sha256"] or _canonical_rows(content) != counts[0]:
                    raise ValueError("preservation digest/count mismatch")
        return []
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError):
        # Evidence may contain data; reports expose no row values or API output.
        return ["BLOCKED: qualified Meta preservation/readback evidence invalid or unavailable"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", default=".")
    ap.add_argument("--receivers", required=True)
    ap.add_argument("--settings-checked", action="store_true")
    ap.add_argument("--meta-ingest")
    ap.add_argument("--preservation-evidence", "--meta-preservation", dest="meta_preservation")
    ap.add_argument("--preservation-sha256", "--meta-preservation-sha256", dest="meta_preservation_sha256")
    ap.add_argument("--meta-source-commit")
    a = ap.parse_args()
    receivers = json.loads(Path(a.receivers).read_text())
    meta_ingest = json.loads(Path(a.meta_ingest).read_text()) if a.meta_ingest else None
    with tempfile.TemporaryDirectory() as work:
        result = {"G1_git_custody": g1(a.archive), "G2_metadata": g2(a.archive),
                  "G3_receiver_dependencies": g3(receivers, work), "G4_triage": g4(a.archive),
                  "G5_shared_shas": g5(receivers, work),
                  "G6_settings": [] if a.settings_checked else ["owner has not confirmed donor Settings (secrets/vars/webhooks/environments)"],
                  "G7_meta_source_coverage": g7(receivers, meta_ingest, work),
                  "G8_meta_preservation_restore": g8(receivers, a.meta_preservation, a.meta_preservation_sha256, a.meta_source_commit, work)}
    verdict = "GO" if not any(result.values()) else "NO_GO"
    # D12: repository deletion does not touch installed databases; G8 gates source-DB retirement.
    repo_checks = [k for k in result if not k.startswith("G8_")]
    scoped = {"donor_repository_deletion": "GO" if not any(result[k] for k in repo_checks) else "NO_GO",
              "meta_source_database_retirement": verdict}
    print(json.dumps({"verdict": verdict, "scoped_verdicts": scoped, "checks": {k: {"ok": not v, "problems": v[:50], "count": len(v)} for k, v in result.items()}}, indent=1))
    return 0 if verdict == "GO" else 1


if __name__ == "__main__":
    sys.exit(main())
