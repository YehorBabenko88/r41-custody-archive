# Donor gap scan v2 (2026-12-13)

Def-level scan over ALL donor branches (strattester 235 refs, meta_analyse 97 refs; tests excluded)
against receivers main + review/r41-* + claude/*-donor-* branches (Grid d69b4f9d, Math 2b6ba5b0, UNI cf501d90, Terminan review 5d1e5a7).
A public top-level def/class (or method of a class absent from receivers) is "missing" when no receiver defines that name.
Name match is a weak signal in both directions: "missing" can still be an EQUIVALENT under another name.
Result: strattester 236/407 files with gaps (796 names; only 40 files are on donor main), meta_analyse 67/150 (292 names; none on meta main).
Semantic triage of each row: see triage-*.tsv (added as reviewed).
