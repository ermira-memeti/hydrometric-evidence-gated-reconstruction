# Paper 4 | Step 1E: independent provenance-ablation replay

Date: 2026-12-01. This package preserves the May 2025 frozen 576-case retrospective benchmark and original 26 archived NOAA and USGS API responses. Files were acquired in the earlier experiment; it does not change frozen methods, prior results, or the numerical prediction outputs.

## Run

From the extracted folder, with Python 3.10+, pandas and rdflib installed:

```bash
python run_phase20_provenance_ablation.py
python test_ablation_guards.py
```

- Original 576 cases from `inputs/phase20_frozen_adaptive.csv`.
- Archived source JSON and acquisition manifest in `inputs/raw/` and `inputs/acquisition_manifest.json`.
- Three synthetic invalid changes per clean case: removed left-boundary SHA-256, replaced measurement-series identity, incompatible vertical reference.
- 2,304 total controlled policy evaluations; 576 expected ALLOW and 1,728 expected DEFER.
- `results/verified_source_manifest.csv` verifies SHA-256 of all 26 original archived response files.
- The procedural and graph-based checks use matching evidence and equivalent validation policies; graph path checks the RDF representation against the independently parsed archived registry. Structural shape checks alone use only `sh:targetClass`, `sh:minCount`, `sh:datatype` from `inputs/phase20_ablation_shapes.ttl`.

## Scientific interpretation

This is an independent reimplementation of the original manuscript's *documented ablation design*. The original Phase 21 execution code was not available; it is **not byte-for-byte equivalence** to that unavailable code. The expected outcomes are constructed software-policy decisions, not field sensor ground truth, independent experts' labels, new acquired station data, or evidence of actual provider corruption. Raw source file hashes show archive consistency, not measurement accuracy. A post-hoc policy-conformance exercise does not establish broad detection sensitivity.

**Full external standards-compliant SHACL validation has NOT run**. This environment does not have pySHACL installed and cannot access its package registry; structural checks are intentionally labeled as a limited local subset. For an external run, install `pyshacl` and use the same serialized case graphs, adapting the optional library's validator interface. Real source-value, series-identity, and reference checks cannot be replaced by structural shape validation alone.

An RDF representation and a fully informed procedural implementation have identical output decisions. No ontology-specific superiority is claimed.

## Output

- `results/results_summary.json`: full metrics, explicit caveats.
- `results/provenance_ablation_cases.csv`: all 2,304 case decisions.
- `results/provenance_ablation_summary.csv`: breakdown by fault family.
- `results/*.ttl`: sample RDF graphs of clean and corrupted inputs.
- `results/verified_source_manifest.csv`: 26 hash checks.
