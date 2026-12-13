# r41-custody-archive (private, append-only)

Off-repo historical custody for R41 consolidation. **Do not delete branches here.** Owner-authorized storage location (decision delegated to Claude, CLOSE-62).

- Branches `custody/<repo>/<sha>` point at exact historical commits that are no longer referenced in their source repositories (W46 retention roster, math#165 #7591516834: 305 rows = Grid 147, UNI 155, Math 3; a superset of the UNI F 274-row roster).
- They were fetched with full history (no depth) from GitHub by SHA, `git fsck --full --strict` = 0, and the bundles were verified and restored 305/305 before the push.
- The per-row table (repo, OID, exit, type, tree) is in `results.tsv`, SHA256 4f9094ae69812fa54628c50d6309ad9ebb3e6112cf989f7ec878ea133dc46924.
- Evidence: https://github.com/YehorBabenko88/math/issues/166#issuecomment-7656900973
- Two stray test branches (`custody-math-test`, `claude/custody-math-test` → math 80f90875) also point at a roster commit. Branch deletion is blocked by session policy, so they are kept.

Verify (independent):
```bash
git clone --mirror https://github.com/YehorBabenko88/r41-custody-archive a.git
git -C a.git fsck --full --strict
cut -f1,2 results.tsv | while IFS=$'\t' read r s; do git -C a.git cat-file -t $s; done | sort | uniq -c   # expect 305 commit
```

## Full-ref mirrors (CLOSE-62, same session)
Branches `mirror/<repo>/<heads|tags|pull>/<name>` hold an exact copy of every ref, taken by full-history fetch (no depth) with `fsck --full --strict` = 0:

| repo | refs archived | scope |
|---|---|---|
| strattester (donor) | 471/471 | heads + tags + all PR head/merge refs |
| meta_analyse (donor) | 261/261 | heads + tags + all PR refs |
| bybit-cluster-grid | 351/351 | heads + tags |
| math | 261/261 | heads + tags |
| unified-system | 182/182 | heads + tags |
| Terminan | 135/135 | heads + tags |

PR refs of the four receivers stay in their own repositories. Re-archive them if a receiver is ever deleted.
The independent mirror-clone check compared every ref against `git ls-remote` of its source: 0 missing / 0 different. Archive ref list SHA256 989c0f8d01035e8e5ea15425cda0603397cbc5fa82e3099f48328a4a2a1ad4fd.
This is a point-in-time snapshot. Before any branch, PR or donor deletion, re-run the fetch for refs that moved later.

## Donor retirement gate
`retire/retire_gate.py --archive . --receivers retire/receivers.json [--settings-checked]` prints GO only when
strattester and meta_analyse can be deleted: G1 all donor heads/PR refs mirrored here, G2 GitHub metadata export
(`github-metadata/`) complete and intact, G3 no receiver dependency on a donor (workflows, manifests, locks,
coordination rosters; historical evidence excluded), G4 every triage row terminal or mapped to a decision in
`retire/DECISIONS.md` via `retire/decision-map.tsv`, G5 Grid SHAs pinned by UNI CI fetchable, G6 owner checked
donor Settings. Read-only; it never deletes. `receivers.json` must name the refs that become the receiving main lines.
