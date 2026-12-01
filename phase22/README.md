# Phase 22: publication-safe code and aggregate policy results

**Original documentary source ZIPs, PDF reports, workbooks, internal-system exports, GNSS processing reports, and unredacted source registries are intentionally omitted.** Some may be third-party materials or internal-use documentation. Do not reconstruct or republish those files without permission review.

This directory preserves the actual Phase 22 Python scripts, RDF shape declarations, protocol rule/schema definitions, aggregate comparison results, and G1 comparator-correction note. The code has not been altered to simulate missing documentary sources. **It cannot reproduce the documentary results from this public package alone**; authorized source files are required.

35 registered tasks: 13 documentary requests (12 scorable for designer policy agreement), 12 source-linked positive controls, 10 constructed synthetic policy scenarios. The groups are not independent incident samples. Outcomes:

| Cohort | G0 | Corrected G1 | G2 | G3 RDF prototype |
|---|---:|---:|---:|---:|
| Documentary (12 scorable/13 registered) | 3/12 | 12/12 | 12/12 | 12/12 |
| Source-linked positive controls (12) | 12/12 | 12/12 | 12/12 | 12/12 |
| Constructed synthetic (10) | 2/10 | 8/10 | 10/10 | 10/10 |

G1–G2 changes occur **only in two constructed time-of-evidence cases**, not in the real documentary cases. G3 matched the G2 decision classes; **third-party standards-compliant SHACL execution was not performed**. The first G1 run omitted a static reference-version check and was corrected; see `docs/G1_COMPARATOR_CORRECTION.md`. Frozen expected reason codes include values outside the permitted vocabulary, so agreement is reported for **decision classes**, not exact reason-code conformance.

This experiment was internally interpreted and not blinded or independently physically adjudicated. It demonstrates software-policy agreement, not natural sensor-fault sensitivity or specificity.
