import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import retire_gate as g

ROOT = Path(__file__).resolve().parents[1]


def test_donor_pattern_hits_dependencies_only():
    assert g.DONOR_RE.search("repository: YehorBabenko88/strattester\n")
    assert g.DONOR_RE.search("uv pip compile strattester/pyproject.toml x")
    assert g.DONOR_RE.search('"path": "meta_analyse/requirements.lock"')
    assert not g.DONOR_RE.search("repository: YehorBabenko88/bybit-cluster-grid\n")
    assert not g.DONOR_RE.search("# historical: Strattester volatility formulas")


def test_dependency_path_filter():
    for p in (".github/workflows/a.yml", "pyproject.toml", "x/requirements-ml.txt", "package.json",
              "integration/windows-candidate-receivers/input-provenance.json", "coordination/ownership.v1.json", ".gitmodules"):
        assert g.DEPENDENCY_PATHS.match(p), p
    for p in ("README.md", "grid/provenance.py", "docs/x.json"):
        assert not g.DEPENDENCY_PATHS.match(p), p
    for p in ("release/evidence/a/b.json", "acceptance/20261106/x.json", "integration/windows-candidate/input-provenance.json", "coordination/repository-audit.json"):
        assert g.HISTORICAL.match(p), p


def test_every_owner_decision_is_mapped_to_a_recorded_decision():
    assert g.g4(ROOT) == []


def test_unmapped_owner_decision_is_reported(tmp_path):
    (tmp_path / "retire").mkdir(); (tmp_path / "parity").mkdir()
    (tmp_path / "retire" / "DECISIONS.md").write_text("| D1 | q | d | e |\n")
    (tmp_path / "retire" / "decision-map.tsv").write_text("triage_file\tpath\tdecision\n")
    (tmp_path / "parity" / "triage-x.tsv").write_text("path\tverdict\tnotes\na.py\tOWNER_DECISION why\tn\nb.py\tCOVERED x\tn\nc.py\tMAYBE\tn\n")
    problems = g.g4(tmp_path)
    assert any("a.py OWNER_DECISION" in p for p in problems)
    assert any("c.py non-terminal" in p for p in problems)
    assert not any("b.py" in p for p in problems)


def test_metadata_digests_verify_offline():
    meta = ROOT / "github-metadata"
    import hashlib
    for line in (meta / "SHA256SUMS").read_text().splitlines():
        d, n = line.split(None, 1)
        assert hashlib.sha256((meta / n).read_bytes()).hexdigest() == d


def test_g7_meta_receiver_map_is_read_from_uni_source(tmp_path, monkeypatch):
    src = ("RECEIVERS=('grid','math')\n"
           "def receiver_map():\n    return {'grid':['candles'],'math':['profiles']}\n")
    assert g.meta_receiver_map(src) == {"grid": ["candles"], "math": ["profiles"]}
    shown = {("unified-system", "u", g.META_TABLES): src,
             ("bybit-cluster-grid", "gref", "md/ingest.py"): "S='uni.donor-retirement.meta-export.v1'\nT=('candles',)\n",
             ("math", "mref", "m/ingest.py"): "T=['profilez']\n"}
    monkeypatch.setattr(g, "_show", lambda repo, ref, path, work: shown.get((repo, ref, path)))
    receivers = {"unified-system": ["u"], "bybit-cluster-grid": ["gref"], "math": ["mref"]}
    ingest = {"grid": [{"repo": "bybit-cluster-grid", "ref": "gref", "path": "md/ingest.py"}],
              "math": [{"repo": "math", "ref": "mref", "path": "m/ingest.py"}]}
    problems = g.g7(receivers, ingest, str(tmp_path))
    assert problems == ["math: table profiles not named by any receiver module",
                        "math: no receiver module names uni.donor-retirement.meta-export.v1"], problems
    assert g.g7(receivers, None, str(tmp_path)) == ["no --meta-ingest map given"]
    ingest["grid"][0]["ref"] = "not-final"
    assert any("not a final receiver ref" in p for p in g.g7(receivers, ingest, str(tmp_path)))
