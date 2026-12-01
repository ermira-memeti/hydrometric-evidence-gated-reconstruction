# Reproducing the Paper 4 results

Run from the repository root after `python -m pip install -r requirements.txt`.

| Command | Check/result | Status |
|---|---|---|
| `python scripts/verify_release.py` | Check all released file sizes and SHA-256 values | File integrity only |
| `python analysis/run_final_audit.py` | Recalculate core tables, 576 eligible, 541 covered, 258 issued, 10 over primary tolerance, station/duration outputs | Verified from archived case-level output |
| `python analysis/run_primary_replay.py` | Verify 26 original May API response files and 8 frozen inputs, replay 576 cases | Frozen primary evaluation |
| `python analysis/replay_method_calibration.py` | Recompute PCHIP/local-trend exploratory calibration from 2024 archived Phase19 observations and May cases | Independent reimplementation, not preserved original script |
| `python analysis/bootstrap_recheck/run_step1e_bootstrap.py` | 2,000 five-day-block replicates, seed 20261109, two weighting/resampling policies | Descriptive bootstrap |
| `python analysis/run_crossed_start_exploratory.py` | 2,294 eligible cases from 2,400 scheduled crossed masks | Post-hoc, same holdout archive |
| `python analysis/make_extra_figures.py` | Regenerate crossed-start and equal-retention plots | Figure regeneration |
| `python experiments/provenance_ablation/run_phase20_provenance_ablation.py` | 2,304 constructed policy decisions and 26/26 source checks | Independently reimplemented source-consistency checks |
| `python experiments/provenance_ablation/test_ablation_guards.py` | Target-blind control and adversarial mutation checks | Post-hoc implementation clarification |
| `python experiments/shifted_start/shifted_replay/run_shifted.py` | 566 shifted eligible cases | Exploratory, same May 2025 archive |
| `python experiments/shifted_start/check_shifted_comparison.py` | 566 matched cases; +0.00300 difference | Descriptive matched comparison |

## Experimental provenance

The Phase 20 protocol and frozen estimator-selection/uncertainty inputs were **locally fixed 9 November 2026** before downloading and examining the historical May 2025 evaluation archive. Not an externally preregistered prospective deployment. The pre/post context is visible; concealed targets are used for scoring only.

The `analysis/phase20_output/frozen_inputs/` directory must not be edited. `analysis/phase20_output/FROZEN_CONFIG.json` lists SHA-256 checksums for the eight frozen research inputs. `analysis/phase20_output/acquisition_manifest.json` lists the 26 NOAA/USGS raw API responses. The original raw data have not been silently replaced with interpolated values.

Original Phase 21 execution scripts were not recovered. `analysis/replay_method_calibration.py` independently reimplements the documented method-specific calibration. Calibration and local-trend comparisons are exploratory due to analysis of the held-out May observations.

`phase22/` does not provide a complete independent documentary replay; the permission-restricted original station archives are purposefully withheld. The published Phase 22 table reflects researcher-defined policy decisions, not physically adjudicated sensor truth. Its G1 fairness correction, out-of-enumeration reason-code expectations and unexecuted third-party SHACL processor are disclosed in the phase-specific README.

## Definitions of three different error objects

1. Window **MAE** is mean absolute hidden-point deviation.
2. **Whole-gap error** is the maximum deviation among all hidden points; empirical coverage requires this maximum to lie inside the envelope.
3. The exploratory risk–retention plots use mean **IQR-normalized maximum gap error**, not mean NMAE.

All pooled NMAE scores average gap-level errors, not raw physical units. They are normalized by station-specific *historical 2024* IQRs. No comparison should treat NOAA MSL and USGS local gage zero as a common absolute reference.
