# Donor gap scan v2 (2026-12-13)

Def-level scan over ALL donor branches (strattester 235 refs, meta_analyse 97 refs; tests excluded)
against receivers main + review/r41-* + claude/*-donor-* branches (Grid d69b4f9d, Math 2b6ba5b0, UNI cf501d90, Terminan review 5d1e5a7).
A public top-level def/class (or method of a class absent from receivers) is "missing" when no receiver defines that name.
Name match is a weak signal in both directions: "missing" can still be an EQUIVALENT under another name.
Result: strattester 236/407 files with gaps (796 names; only 40 files are on donor main), meta_analyse 67/150 (292 names; none on meta main).
Semantic triage of each row: see triage-*.tsv (added as reviewed).

## Semantic triage (2026-12-13)
- `triage-st-infra.tsv` (64 rows): PORT 1 / COVERED 34 / EXPERIMENT_SUPERSEDED 23 / OWNER_DECISION 6
- `triage-st-compute.tsv` (89 rows): PORT 3 / COVERED 20 / EXPERIMENT_SUPERSEDED 36 / OWNER_DECISION 30
- `triage-meta.tsv` (67 rows): PORT 1 / COVERED 24 / EXPERIMENT_SUPERSEDED 39 / OWNER_DECISION 3
- Codex scope (top-level research/, research/alphafold_training, research/mwi_offline, tools/ls5_history, scripts/): pending `triage-codex-research.tsv`.
Ports: Grid claude/grid-donor-strattester-20261213@8ffa413, Math claude/math-donor-strattester-20261213@12cf22a, UNI claude/uni-donor-meta-20261213@16a97f1.
Link fixes: Math claude/math-donor-links-20261213@c8f16f2, Grid claude/grid-donor-links-20261213@fdcd155, Terminan claude/terminan-donor-links-20261213@050361d, UNI claude/uni-donor-deps-20261213@f9ea8be.
