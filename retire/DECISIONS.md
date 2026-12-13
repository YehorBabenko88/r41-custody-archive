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
