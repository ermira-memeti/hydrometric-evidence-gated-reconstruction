# Paper 4 | Step 1E source-linked provenance replay

**Research status as of 2026-12-01:** Numerical robustness tasks passed in the earlier Step 1E partial package. This separate work reproduces the documented May 2025 576+1,728 metadata-ablation design. **Third-party full SHACL validation remains outstanding.**

## Data provenance

- Original frozen Phase 20 cases: 576 eligible May 2025 time windows, 5 stations, same stored case IDs.
- Original acquisition manifest: 26 API-response JSON files (NOAA and USGS), all independently checked for exact SHA-256 and size.
- Clean cases are linked to actual archived boundary observation IDs, timestamps, local reference strings and source hashes; reconstructed values are not represented as new sensor observations.
- Artificial faults: (1) removed source checksum, (2) wrong measurement-series ID, (3) incompatible vertical reference. Exactly one injected fault per modified case. All 1,728 invalid cases are *constructed*, not real-world agency mistakes.

## Independent source-linked results

| Method | Correct / 2304 | False acceptances of 1728 constructed faults | Interpretation |
|---|---:|---:|---|
| Numeric-only | 576 | 1,728 | Cannot discriminate valid from corrupted metadata |
| RDF structural shape subset only | 1,152 | 1,152 | Required-property and datatype checks alone miss well-formed but incompatible metadata |
| Metadata-aware procedural | 2,304 | 0 | Matches the specified software-policy labels |
| RDF + equal source checks | 2,304 | 0 | Same decisions as metadata-aware procedural; no semantic advantage demonstrated |

The procedural and RDF evidence checks both accept all 576 clean cases and defer the 1,728 artificially invalid cases, with **zero decision disagreements**. This confirms *policy conformance on these constructed scenarios*, not independent ability to detect unknown real-world sensor faults, not accuracy of vertical reference transformations, and not suitability for safety-critical water-level decisions.

The two informed validators share the same known source archive and station semantics. Their agreement is expected because the rule sets were constructed to be equivalent; these cases are not an independent blinded external evaluation. There is no novelty claim based solely on 100% software-policy accuracy.

## Execution and limitations

The original Phase 21 ablation execution script is missing from the older archive. The present runner independently reconstructs the documented experiment, validates original reference observations against archived raw API responses, and adds guard tests for additional value-preserving metadata tampering.

A local subset of SHACL Core (`sh:targetClass`, `sh:minCount`, `sh:datatype`) is implemented. This is **not a full W3C SHACL conformance test**. `pyshacl` was absent and installation failed because external package access was unavailable, so complete standards conformance remains a separate checkpoint.

## Research decision

**Step 1E statistical sensitivity + metadata-ablation verification: completed within disclosed scope. Full third-party SHACL: pending.** The next original scientific study is a separate frozen Phase 22 experiment on time-aware USGS instrument and datum evidence (no changes to the 576-case May 2025 baseline). Recommended outcomes are appropriately ACCEPT/QUALIFY/DEFER decisions and reproducible as-of-date evidence handling, not unsupported predictive superiority.
