# Donor GitHub metadata custody (exported 2026-12-13 via REST API)

Non-Git content of the donor repositories, needed before they can be deleted:
repo settings snapshot, all issues and pull requests (state=all), issue comments,
pull request review comments and reviews, labels, milestones. Git content (all heads
and refs/pull/*) is mirrored under refs/heads/mirror/<repo>/ in this repository.

| repo | issues+PRs | PRs | issue comments | review comments | reviews |
|---|---|---|---|---|---|
| strattester | 124 | 121 | 85 | 0 | 0 |
| meta_analyse | 86 | 84 | 170 | 0 | 0 |

Releases: 0, tags: 0, deployments: 0 (both). Wiki: no wiki git repository exists.
Not exportable through the session proxy: Actions secrets/variables/webhooks/environments
(owner must check them in Settings before deletion) and 1684 / 4693 Actions artifacts
(ephemeral CI outputs; expire by retention). SHA256SUMS covers every exported file.
