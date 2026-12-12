# Donor functional-parity crosswalk (automated, executed 2026-12-12)

`scan.py` compares each donor file against the receiver trees (main + review/r41-* of
bybit-cluster-grid, math, Terminan, unified-system, snapshot = archive mirror refs):

- `exact`: the donor blob OID is present verbatim in a receiver tree;
- `ast_identical`: top-level/nested function and class definitions whose normalized AST
  (docstrings stripped) occurs in any receiver Python file;
- `name_present`: a definition with the same name exists in a receiver (weak signal only).

Inputs: strattester `main` (290 files), meta_analyse `gpt/f-meta-artifact-guard-20261126`
(latest content branch, 785 files; meta `main` only holds README/RETIRED).
This is structural evidence for the W parity ledger, NOT behavioural parity or a DROP decision.

## Semantic disposition (2026-12-12)

`disposition.tsv` maps every donor capability group to PORTED / EQUIVALENT /
SUPERSEDED / DROP_CANDIDATE / NON_GIT_CUSTODY with the receiving evidence
(review branches, not main):

- Grid `claude/grid-donor-free-20261212` @ d69b4f9d
- Math `claude/math-donor-capabilities-20261212` @ 2b6ba5b0
- UNI `claude/uni-donor-free-20261212` @ cf501d9

`names.json` is the name-level crosswalk. This is reviewer evidence only;
it does not grant RETIRE_APPROVED.
