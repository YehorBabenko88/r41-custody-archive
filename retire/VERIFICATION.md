# Retirement gate evidence contracts

The gate remains read-only. Install its YAML parser with `python -m pip install -r retire/requirements.txt` before invocation. Missing parser support fails G5 closed.

G2 validates the hash-manifest coverage and full content of all seven exported REST metadata kinds for both donors: repository, issues, pull requests, issue comments, review comments, labels and milestones. It uses API version 2022-11-28, explicit pagination and complete object comparison sorted by immutable ID. Same-count edits, duplicate IDs, missing exports, unreadable API responses and schema changes block the gate. API bodies and metadata row values are never included in diagnostic messages. An API content change requires an authorized fresh export; the gate does not rewrite it.

G3 scans active integration JSON and cohort files under docs, including both runtime-selected cohorts. Explicit dated evidence exclusions remain. G5 parses checkout mappings irrespective of YAML order, quoting or flow notation; duplicate YAML keys, unresolved repository expressions and non-full Grid commit pins are rejected. G7 reuses the immutable G3-fetched commit instead of fetching a moving branch separately for every source file.

G7 is **SOURCE_COVERAGE**, not ingestion acceptance: it reads the closed v1 fourteen-table ownership map with AST, never executes fetched Python, ignores comments/docstrings as declarations, binds modules to each owner's repository/final ref, and checks declared schema/table strings plus required non-stub exported APIs. These checks do not prove implementation behavior or that any installed data was preserved.

G8 is a separate required **preservation artifact comparison**. Without qualified evidence it reports NOT_RUN and prevents global GO even when G1–G7 pass. Existing G6 manual Settings confirmation remains separate. Invoke with:

```
python retire/retire_gate.py --archive . --receivers retire/receivers.json --meta-ingest retire/meta-ingest.json --preservation-evidence <qualified.json> --preservation-sha256 <independently-expected-sha256> --meta-source-commit <independently-expected-donor-code-commit>
```

The expected digest and donor source pin must come from an independently qualified preservation handoff. Computing the expected digest from an unreviewed submitted artifact does not establish that trust. No `accepted`, `preserved`, `restored` or other caller boolean is accepted.

The closed `custody.meta-preservation-readback.v1` JSON schema has exactly:

- `schema`: that schema string.
- `source_commit`: the externally expected forty-character donor source commit.
- `receiver_refs`: a map of all four receiving repositories to `{final_ref: full_commit}`. The gate resolves the actual frozen G3 refs and requires exact equality.
- `source_inventory`: exactly the fourteen source-table names from the closed v1 ownership map. Unknown, omitted and duplicate names block qualification.
- `tables`: exactly one witness per source table. Each witness has exactly `table`, `receiver`, `source_rows`, `received_rows`, `restored_rows`, `source_count`, `received_count`, `restored_count`, `sha256`.

Each witness path is relative to the evidence JSON directory and names a distinct actual file. Absolute/traversing paths, links/junctions/hardlinks, missing files and files above 256 MiB are refused. Each file contains canonical ASCII JSON arrays, one per LF-terminated line (`sort_keys=True`, `ensure_ascii=True`, compact separators, no NaN). Source, received and independently restored readback bytes must each match the supplied SHA256 and all three strict nonnegative integer counts must equal the actual canonical row count. Booleans are not integer counts. The evidence JSON itself is bound by the independently expected artifact SHA256.

This verifier qualifies the supplied comparison artifacts. It does not independently observe a live database or physical restore. Its source inventory and source/readback extraction must be included in the independent handoff qualification. No such installed-data preservation or physical restore was performed in this change: **NOT_RUN**. Unit-test positive fixtures are explicitly synthetic and are not retirement evidence.

Validation is scoped to the gate. Offline mocked APIs and synthetic witness files exercise same-count edits, field-order changes, missing tables, unknown inventory, altered receiver/source pins, corrupt readbacks, wrong artifact digests, boolean counts, linked/escaping paths and caller acceptance flags. A composed mocked G1–G7 pass with no G8 evidence remains NO_GO. No remote gate, donor deletion, database mutation or deployment is part of these tests.
