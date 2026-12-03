# Revised manuscript result map

Paths are relative to the repository root. Regenerated outputs are in the corresponding folders within the reproduction run's working copy. Original `inputs/` and `analysis/verified_results/` case files preserve the legacy reporting path; the revised main summaries are in `results/revision/`.

| Manuscript content | Source/result | Reproduction command |
| --- | --- | --- |
| Table 1 IQR values and exact training dates | `results/historical_audit/phase18_exact_periods.csv`, `phase18_raw_to_canonical_verification.csv`; `results/revision/normalizer_reconciliation.csv` | `python analysis/run_historical_audit.py --repo . --output runs/historical_audit` |
| Table 2 selected methods | `results/historical_audit/phase18_method_selection_verification.csv` | Historical audit |
| September calibration/tuning and power-event sensitivity | `results/historical_audit/phase19_split_coverage.csv`, `potomac_event_sensitivity_summary.csv`, `potomac_event_excluded_cases.csv` | Historical audit |
| Main and legacy gate definitions | `analysis/phase20_output/PROTOCOL_FROZEN.md`, `frozen_inputs/phase19_interval_quantiles.csv`; `results/revision/gate_case_decisions.csv` | `python analysis/run_statistical_revision.py --repo-root . --output runs/revision` |
| Table 4 mean/median/P90/wins and intervals | `results/revision/method_summary.csv`, `bootstrap_summary_extended.csv`, `table4_distribution_intervals.csv` | Statistical revision |
| Tables 5–6 station/duration results | `results/revision/method_strata.csv`, `gate_summary_all_strata.csv` | Statistical revision |
| Original-unit MAE/RMSE and NRMSE | `results/revision/station_errors_original_units.csv`, `station_duration_errors_original_units.csv`, `nrmse_supplementary.csv` | Statistical revision; local-trend archived RMSE unavailable is explicitly marked |
| Table 7 main/legacy envelopes | `results/revision/gate_summary.csv`; legacy post-hoc method comparison in `analysis/calibration_method_metrics_verified.csv` | Statistical revision plus method calibration |
| Conditional accepted/abstained coverage | `results/revision/gate_summary_all_strata.csv` | Statistical revision |
| Choptank floor sensitivity | `results/revision/choptank_gate_lower_bounds.csv`, `choptank_allowance_floor_sensitivity.csv` | Statistical revision; allowance changes only, no concealed retuning |
| Duration decomposition | `results/revision/duration_improvement_decomposition.csv` | Statistical revision |
| Corrected Figures 2–4 | `results/revision/figures/F1_method_errors_protocol_aligned.png`, `F2_acceptance_by_duration_protocol_aligned.png`, `F3_station_acceptance_protocol_aligned.png` | Statistical revision |
| Figure 5 and crossed start | `analysis/crossed_results/`; corrected summaries `results/revision/crossed_start_MAIN_gate_summary.csv`, `crossed_start_method_summary.csv` | Full runner |
| Figure 6 equal-retention diagnostic | `analysis/exploratory_equal_retention_risk.csv`, `figures/F5_equal_retention_risk.png` | Full runner; uses legacy method-specific calibration |
| NOAA tide-plus-residual comparison | `results/noaa_residual/`; cached data and retrieval provenance `additional_data/noaa_predictions_2025_05/` | `python analysis/run_noaa_residual_baseline.py --repo . --output runs/noaa_residual` |
| Real missing Potomac slots | `results/natural_outages/` | `python analysis/run_natural_outage_demo.py --output runs/natural_outages` |
| Controlled provenance ablation | `experiments/provenance_ablation/results/` | Full runner |
| Table 8 documentary decisions | `phase22/inputs/`, `phase22/results/`, `inputs/phase22_case_level_decisions.csv` | Full runner; see `phase22/README.md` for source access limits |
| Section 3.8 additional-period design and cadence amendment | `additional_data/june_december_2025/design/`, `cadence_amendment/`, `acquisition_manifest.json` | Preserved records; do not rerun `freeze`, `acquire`, or `amend` against this archive |
| Table 9 and Section 4.8 additional-period results | `results/additional_period_aligned/method_gate_summary.csv`, `bootstrap_summary.csv`, `method_gate_summary_all_strata.csv` | `python analysis/run_additional_period_cadence.py evaluate --mode aligned --repo . --output runs/additional_period_aligned` |
| Strict original-cadence sensitivity | `results/additional_period_strict/` | Same command with `--mode strict` and a separate output directory |
| Independent additional-period source/arithmetic verification | `results/additional_period_verification_checks.csv` | `python analysis/verify_additional_period.py --repo . --results runs` after running both modes under `runs/` |

`results/reproducibility/reproduction_validation.json` records the successful public execution. `phase22_source_mode_equivalence.json` records the locally checked equivalence of public structured-input and authorized-source execution; it is not independent documentary adjudication.
