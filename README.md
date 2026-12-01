# Evidence-gated retrospective hydrometric reconstruction

Research code and reproducibility materials accompanying **Paper 4: Evidence-Gated Retrospective Reconstruction of Hydrometric Time Series**. This is a **public-materials release prepared for author review**; it does not claim an assigned DOI, an external preregistration, or independent metrological certification.

## Study at a glance

- Three NOAA tidal-water-level series (6-minute cadence, metres relative to the station's MSL) and two USGS gage-height series (15-minute cadence, feet relative to the station's local gage zero).
- 600 prespecified May 2025 masking candidates; **576 eligible gaps** across five series. The original archive covers May 1–30, 2025.
- Frozen adaptive pooled station-IQR-normalized MAE **0.06235** versus PCHIP **0.08638** (27.8% lower); post-hoc local-trend **0.05710**.
- Frozen whole-gap coverage **541/576 (93.9%)**; **258/576 (44.8%)** windows accepted by the uncertainty gate; **10/258** accepted windows exceeded the illustrative primary maximum-error tolerance; Choptank **0/120** accepted.
- Exploratory crossed-start study: **2,294 eligible masks**, reusing the same May 2025 archive, **not** an independent test cohort.
- Separate Phase 22 source/documentary rule experiment: no observed real-documentary decision advantage of time-aware G2 over corrected static G1; two differences only in constructed temporal-policy tests. No independent field fault-detection accuracy is claimed.

## Start here

Requirements: Python 3.11+ (tested in the research environment with Python 3.13); see `requirements.txt`.

```bash
python -m pip install -r requirements.txt
python scripts/verify_release.py
python analysis/run_final_audit.py
python analysis/run_primary_replay.py
python analysis/bootstrap_recheck/run_step1e_bootstrap.py
python analysis/run_crossed_start_exploratory.py
python analysis/make_extra_figures.py
```

The scripts use their saved relative paths; run them from the repository root. Some scripts *write* regenerated CSV and figures; use a copy or clean Git worktree to compare output changes. Full commands, expected counts and caveats are in [`docs/REPRODUCE.md`](docs/REPRODUCE.md).

Optional retrospective experiments:

```bash
python analysis/replay_method_calibration.py
python experiments/provenance_ablation/run_phase20_provenance_ablation.py
python experiments/provenance_ablation/test_ablation_guards.py
python experiments/shifted_start/shifted_replay/run_shifted.py
python experiments/shifted_start/check_shifted_comparison.py
```

The Phase 21-style method-specific calibration is an **independent reimplementation from surviving specifications**, not a byte-identical replay of unavailable original Phase 21 code. The local-trend comparator, method-specific recalibrations, shifted/crossed-start tests and equal-retention analysis are **exploratory/post-hoc**.

## Contents

| Path | Purpose |
|---|---|
| `analysis/phase20_output/` | Frozen Phase 18/19 inputs, archived public May 2025 NOAA/USGS API files, manifests and checksums |
| `analysis/verified_results/` | Primary frozen replay, case-level scores and screening/exclusion records |
| `analysis/crossed_results/` | Exploratory crossed-duration × start-time replay records |
| `analysis/bootstrap_recheck/` | 2,000-replicate five-day-block bootstrap implementation and summaries |
| `inputs/` | Verified case-level datasets used to regenerate reported audit tables |
| `experiments/provenance_ablation/` | **Target-blind corrected** constructed metadata-policy experiment, 2,304 tasks |
| `experiments/shifted_start/` | Original +1-hour shifted-start replay and matched comparison |
| `phase22/` | Documentary validation code and **aggregate policy comparison results only**; restricted source documents are not included |
| `figures/` | Six available manuscript figures from the v3 editorial artifact |
| `docs/` | Reproducibility, data provenance, release cautions and availability wording |
| `scripts/verify_release.py` | Verifies the release file checksums |

## Publication and scientific limitations

This is retrospective reconstruction with **visible pre- and post-gap context**, not real-time forecasting. Archived measurements are numerical evaluation targets, **not independently calibrated physical ground truth**. Historical interval calibration involves small dependent samples; acceptance thresholds are engineering choices, not deployment certification. The experiment does not establish a universally superior imputer, an operational safety guarantee, a natural sensor-fault detection rate, or third-party SHACL conformance.

The **Phase 22 documentary source files S01–S09 and the original station request ZIPs are intentionally excluded** because reuse permissions and third-party distribution rights have not been resolved. The scripts in `phase22/code/` require authorized source archives for a complete documentary replay. A public reader can reproduce the main numerical experiment and the constructed metadata ablation from the included public inputs, and inspect the published Phase 22 group-level comparisons, but cannot independently reconstruct the withheld source evidence from this release alone. See [`phase22/README.md`](phase22/README.md).

## Attribution and license

Author names, approved software/data licensing and final citation metadata must be confirmed by the research owners before public publication. **No software license is granted by this bundle.** See `LICENSE_DECISION_REQUIRED.md`. The original NOAA/USGS records should retain provider attribution and must not be misrepresented as author-created observations.

No repository URL or DOI is claimed until an actual GitHub release and archival deposit exist. See [`docs/DATA_CODE_AVAILABILITY_DRAFT.md`](docs/DATA_CODE_AVAILABILITY_DRAFT.md).
