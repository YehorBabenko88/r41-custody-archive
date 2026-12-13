# Donor retirement decisions (2026-12-13)

Taken by Claude under the owner's explicit delegation ("доработай все что нужно для
возможности полного удаления доноров"; earlier: "решение можешь сам принимать").
All are reversible while donor Git history stays mirrored in r41-custody-archive.

| ID | Question | Decision | Effect on triage rows |
|---|---|---|---|
| D1 | Grid history contract v1.2 with turnover (gateway_query, history_export_v12, history_snapshot_v12, observation_materializer, numeric_dto.amount_total, minute_record_v12) | Not adopted. Grid stays on accepted v1.1. Donor v1.2 code stays in archive custody; a future v1.2 must be designed in Grid. | OWNER_DECISION -> ARCHIVED_NOT_ADOPTED |
| D2 | Torch AlphaFold/Evoformer/protein-geometry research program (26 rows, synthetic-only branches) | Not adopted; no torch in math-sdk core. Archive custody only. | -> ARCHIVED_NOT_ADOPTED |
| D3 | grid/backtest (strategy engine, research runner, strattester_jobs table) in Grid main | Not a deletion blocker (code already in a receiver). Relocation to Math is an ownership follow-up (Codex task). | -> RECEIVER_HELD (Grid), follow-up |
| D4 | Producer-signed funding + signed coverage manifest (authenticated_funding, funding_coverage_manifest + 2 wrappers) | Not required. Grid's token-protected /market/v1/derivatives remains the source; Math keeps reporting source_authentication/funding_completeness NOT_ATTESTED. | -> EXPERIMENT_SUPERSEDED |
| D5 | Windows-native launcher/sandbox admission, g0_windows_access | Dropped; UNI service_actuator / lab ACL modules cover runtime needs. Archive custody only. | -> ARCHIVED_NOT_ADOPTED |
| D6 | Data in existing Meta installs (meta_analyse PG schema) | Port retirement_receipt + offline_paper_delivery into UNI as an operator data-retirement tool (read-only receipts; no deletion of the source DB by the tool). | -> PORT (UNI) |
| D7 | Data in strattester_jobs PG table (Grid main grid/backtest) | Travels with D3; table stays readable in Grid until relocation migrates it. | -> RECEIVER_HELD |
| D8 | UNI collector-offline-qualified test that forbids bybit-cluster-grid | Owner-authorized policy change: the test must forbid donor repositories instead; workflow checks out Grid at the same SHAs. | link fix |
| D9 | UNI coordination baseline listing 6 modules | New rev with 4 receiving modules; historical acceptance baselines kept unchanged. | link fix |
| D10 | Actions secrets/variables/webhooks/environments of donors | Not readable via session proxy: owner checks Settings before deletion (checklist item). | manual gate |
| D11 | Three rows Codex re-opened from COVERED (r72): donor funding settlement window `(start,end]` with exit endpoints, donor cadence-generated funding roster, donor Stage-E source/checkpoint/exposure contract (tools/ls5_history) | Codex's counterexamples accepted: Math coverage is partial, so the rows are not COVERED. The donor behaviours are not adopted: Math's canonical funding policy (explicit expected roster, canonical rejection of exit endpoints) and its strict decision clocks govern; the donor code was branch-only research (AlphaFold-training program, D2) and a contract-only stub that always returned CONTRACT_ONLY_REAL_OOS_BLOCKED. A future cadence generator or Stage-E contract must be designed in Math. Archive custody only. | -> ARCHIVED_NOT_ADOPTED |
| D12 | Gate scope (r72): Codex's G8 requires installed Meta data preservation/restore evidence | Kept as a hard gate for retiring a Meta **source database**. Deleting the donor **repositories** does not touch installed databases, and the export/receipt tool and all receivers live in UNI/Grid/Math/Terminan, so repository deletion is gated by G1-G7 (+G6 manual). The gate reports both verdicts; the global verdict stays the strict one (G1-G8). | scoped verdicts |

## r71 update (2026-12-13, Claude)

- D3/D7 executed: Grid main `grid/backtest` (85697845) moved into Math `python/math_backtest` (branch claude/math-backtest-20261213 105ae266, integrated in claude/math-donor-final-20261213 2c0e1837). `strattester_jobs` -> `math_backtest_jobs`, with a one-way read-only legacy copy helper. Grid's removal of `grid/backtest` is a follow-up and not done.
- D6 receivers implemented: Grid `market_data/meta_bundle_ingest.py` (f376b341), Math `math_research/meta_profiles_ingest.py` (b24b389), Terminan `terminan/meta_levels_import.py` + existing `paper_ledger.import_meta_fills` (9fdf8ff, on Terminan main lineage). Each one cross-checked against a bundle written by UNI's real exporter run on a fake read-only source, not on a real Meta PostgreSQL database.
- Gate G7 added: every Meta table in the UNI map is named by a receiver module on its owner's final ref.
- LS5 physical-dev harness moved to Unified + Math + Terminan (UNI fdc14a0a). Linux bootstrap DIRECT_TARGET_PASS; native Windows LS5 NOT_RUN; render stage NOT_RUN (no renderer at pinned Terminan).
- Terminan receiver lineage is `main` (91c7f5e). The earlier claude/terminan-donor-links-20261213 is on an unrelated review lineage and is superseded for levels by main's Math-owned levels adapter.
