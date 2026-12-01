# Paper 4 Phase 20 / Step 1E: target-blind control correction

Date: 2026-12-01. This is an explicitly post-hoc implementation clarification and does not modify the original Phase 18-20 frozen numerical experiment or historical data files.

## Discovered defect
The original reimplemented metadata-ablation runner used `math.isfinite(float(c['normalized_mae']))` as a condition for the so-called numeric-only comparator. `normalized_mae` is an evaluation score computed from concealed reference observations. It is not a valid target-blind admissibility input even though all 2,304 evaluated variants had finite scores, so the condition did not affect the decisions.

## Corrected intentionally weak control
In this verification copy, this line is replaced with `numeric_only=True` to define a deliberately permissive, unconditional-ALLOW control. It is **not** claimed to be a realistic operational numeric-only method. All substantive source-aware procedural, structural RDF subset, and graph-plus-source-reference checks remain unchanged.

## Verification
- Original and corrected `results/provenance_ablation_cases.csv`: BYTE-IDENTICAL for all 2,304 decisions.
- Original and corrected `results/provenance_ablation_summary.csv`: BYTE-IDENTICAL for all four scenario cohorts.
- Source digest verification: 26/26 archived acquisition files.
- `test_ablation_guards.py`: PASS (three clean cases, 15 additional adversarial mutations).
- Expected policy decisions are investigator-defined; 100% conformance by procedural and local RDF implementations is **not** evidence of sensor accuracy, independently validated instrument faults, or standards-complete SHACL compliance.
- The structural RDF subset examines selected SHACL shapes locally; no full third-party SHACL processor was executed.

## Reporting instruction
Call this method an 'unconditional-admission control' or 'deliberately permissive control' in the manuscript. Report the implemented source-aware and RDF graph-plus-reference results separately from both this deliberately weak control and the incomplete structural-RDF subset. Keep this note and the original source code together in reproducibility materials to make the correction auditable.
