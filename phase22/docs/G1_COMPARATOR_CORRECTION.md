# Comparator-fairness correction — immutable audit of initial run

The first full run was saved here before any method code changes. Its G1 accepted synthetic SYN03 despite the input explicitly exposing two mismatched reference IDs (`requested_reference=37.20_NAVD88`, `applicable_reference=37.04_NAVD88`). Frozen G1 rules include **declared reference compatibility**, even though they omit temporal reasoning. This is an implementation defect in the initial G1 comparator, not an additional benefit of time-aware reasoning.

The final main analysis amends G1 only to compare these *explicitly supplied* reference identifiers on an absolute-elevation certification. It does not add `known_at` / `as_of` inference to G1, change frozen input cases, alter designer expectations, or change G2/G3 rules. The original and corrected runs remain reproducible and this intervention is **post-first-score**, so claims about superiority should remain exploratory/internal rule validation.
