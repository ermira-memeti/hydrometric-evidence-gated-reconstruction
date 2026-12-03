# Data and code availability

The numerical data, experimental code, and reproduction instructions are supplied in the accompanying reproducibility package. The anonymous review repository is:

https://anonymous.4open.science/r/hydrometric-evidence-gated-reconstruction-E612/

The package contains the original NOAA/USGS API responses and metadata for May 2025; recovered Phase 18 raw and canonical training inputs; the Phase 19 acquisition archive; unchanged historical configurations, source snapshots and hashes; and executable scripts for historical selection/calibration, May reconstruction, local-trend calibration, block-bootstrap summaries, shifted/crossed-start sensitivity, and provenance checks. Separate revision outputs document protocol-consistent and legacy gate results, normalization periods, event exclusions, distributional statistics, official NOAA tide-plus-residual predictions, and natural-gap decisions. The additional-period archive includes all 35 June–December 2025 responses, the original design freeze, pre-scoring cadence amendment, historically selected policies, aligned and strict executions, source audits, and every scored or excluded window. A command-level README and results-to-manuscript map identify each reproduction path.

The original frozen input bytes and previously reported case results remain unchanged. Newly generated outputs are stored separately with their script/configuration and data provenance. The original Phase 21 execution scripts were not recovered; the included implementation regenerates the reported exploratory method-specific calculations from the surviving specifications and archived inputs, without claiming identical original source code. The public runner checks regenerated outputs against the preserved reference results and records the software environment.

Phase 22 policy decisions are reproducible from the included structured, source-linked input snapshots and frozen policy/task definitions. The supplied original code also retains an authorized-source extraction route. The original USGS documentary sources S01–S09, including internal station exports and third-party GNSS records, are not publicly redistributed. Regenerating rule decisions from the snapshots does not independently authenticate the underlying documentary assertions; rechecking their extraction requires authorized access to the original documents.

The author-owned research software is distributed under the MIT License in LICENSE.md. Original NOAA/USGS data and third-party documents retain their provider attribution and applicable reuse conditions; the software license does not relicense those materials.

The accompanying package is identified by a release manifest and file hashes. No external archival DOI or independently timestamped preregistration is claimed. The manuscript distinguishes the original chronological benchmark, corrected reporting, post-hoc comparisons, and any additional-period execution records.
