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
