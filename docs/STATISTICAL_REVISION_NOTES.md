# Statistical revision and gate reconciliation

This addition is a retrospective audit of the preserved May 2025 case scores. It does not replace any frozen inputs, refit the selector, recalibrate uncertainty, or create a new evaluation cohort. The protocol-aligned calculation is recovered from rules that were already present in `analysis/phase20_output/PROTOCOL_FROZEN.md` and `FROZEN_CONFIG.json`. Its interpretation must still disclose the reporting discrepancy in the earlier manuscript.

## Run

```bash
python run_statistical_revision.py --repo-root /path/to/repository --output /path/to/revision_results
```

The input repository must retain the original relative paths. Required packages are `numpy`, `pandas`, and `matplotlib`. The default bootstrap uses 2,000 replicates, the archived seed `20261109`, and six nonoverlapping five-day UTC blocks. A run completed under Python 3.12.16, NumPy 2.3.5, and pandas 2.2.3. No network connection is required. `--replicates` is available for development, but the manuscript outputs use 2,000.

The script recomputes summaries from case-level records and checks them against archived results. It verifies the protocol hash and all eight frozen input hashes. The completed run passed 59 checks, including reproduction of the previously reported bootstrap bounds to a numerical tolerance of 1e-10. The output `verification_checks.csv` contains every check.

## Changes required in the manuscript

### 1. Report the frozen aggregation rule and preserve the earlier aggregate as a secondary result

The frozen protocol says to average errors within each station and then across the five stations. The earlier main text instead used equal weights for each of the 576 eligible gaps. Four stations contribute 120 cases; Potomac contributes 96. Consequently, the two aggregates differ even with identical predictions and normalizers.

| Method | Equal-station mean NMAE | Equal-gap mean NMAE | Equal-gap median | Equal-gap p90 |
| --- | ---: | ---: | ---: | ---: |
| Persistence | 0.248315 | 0.254736 | 0.143178 | 0.626263 |
| Linear | 0.100322 | 0.103808 | 0.035391 | 0.272874 |
| PCHIP | 0.083655 | 0.086379 | 0.029102 | 0.250000 |
| Harmonic | 0.278031 | 0.264616 | 0.073592 | 0.602305 |
| Frozen selector | 0.060519 | 0.062347 | 0.028205 | 0.182083 |
| Local trend (posthoc) | 0.055399 | 0.057097 | 0.020492 | 0.176258 |

The protocol-aligned relative reduction versus PCHIP is **27.6565%**; the earlier equal-gap reduction is **27.8218%**. Neither number represents improvement at every duration or on every case. Table 4 can report both means plus the pooled median/p90, with explicit column labels. `method_summary.csv`, `method_strata.csv`, and `table4_distribution_intervals.csv` contain full precision.

Adaptive versus PCHIP case comparisons are 192 wins, 281 ties, and 103 losses (33.3%, 48.8%, 17.9%), using an NMAE equality tolerance of 1e-12. Many ties are expected because the frozen selector sometimes chooses PCHIP itself. This does not contradict improvement in mean error. The paired shared-calendar block interval for the win fraction is 29.17–37.91%; it is descriptive and based on six available blocks, not a representative population sample.

### 2. Correct the primary gate definition

Section 4 of the frozen protocol specifies the Phase 19 MAIN screen: conservative interval quantile and normalized halfwidth threshold 0.30. It explicitly identifies the 0.15 rule as a legacy diagnostic. The released `accepted_primary_gate` column instead encodes station-specific quantiles and threshold 0.15. Its historical name must not be treated as a methodological definition.

| Quantity | Station q, 0.15 legacy | Conservative q, 0.30 MAIN |
| --- | ---: | ---: |
| Covered gaps | 541/576 (93.9236%) | 558/576 (96.8750%) |
| Equal-station mean coverage | 93.9167% | 97.0000% |
| Accepted gaps | 258/576 (44.7917%) | 293/576 (50.8681%) |
| Equal-station mean acceptance | 46.1250% | 52.0417% |
| Coverage among accepted gaps | 238/258 (92.2481%) | 275/293 (93.8567%) |
| Mean station-specific accepted coverage | 92.3404% across 4 supported stations | 89.5824% across 5 supported stations |
| Coverage among rejected gaps | 303/318 (95.2830%) | 283/283 (100%) |
| Accepted primary-tolerance exceedances | 10/258 (3.8760%) | 14/293 (4.7782%) |
| Accepted secondary-tolerance exceedances | 4/258 (1.5504%) | 4/293 (1.3652%) |

Report pooled counts alongside station-level performance. The conservative gate's higher overall coverage does **not** establish adequate conditional coverage after selection. In particular, Choptank covers only **16/28 accepted gaps (57.14%)**, despite covering 108/120 overall. Battery exceeds the primary illustrative tolerance in **7/65 accepted gaps (10.77%)**. This conflicts with any blanket station-conditional adequacy claim. The fixed-unit tolerances are illustrative stress thresholds, not instrument accuracy or regulatory requirements.

| Station | Eligible | MAIN accepted | Covered overall | Covered among accepted | Accepted primary exceedances |
| --- | ---: | ---: | ---: | ---: | ---: |
| Battery | 120 | 65 | 119 | 64/65 | 7/65 |
| Key West | 120 | 65 | 115 | 60/65 | 3/65 |
| San Francisco | 120 | 58 | 120 | 58/58 | 4/58 |
| Choptank | 120 | 28 | 108 | 16/28 | 0/28 |
| Potomac | 96 | 77 | 96 | 77/77 | 0/77 |

All eight combinations of frozen quantile variant and thresholds 0.15/0.30 are retained in `gate_case_decisions.csv` and `gate_summary_all_strata.csv`. These diagnostics should not be ranked to choose a new gate on May 2025 data.

### 3. Qualify the duration claim

| Gap duration | Equal-station adaptive NMAE | Equal-station PCHIP NMAE | MAIN accepted | MAIN primary exceedances among accepted |
| --- | ---: | ---: | ---: | ---: |
| 30 min | 0.036986 | 0.037312 | 115/146 | 0/115 |
| 60 min | 0.038842 | 0.039888 | 122/146 | 0/122 |
| 180 min | 0.078735 | 0.073753 | 41/142 | 10/41 |
| 360 min | 0.087850 | 0.184057 | 15/142 | 4/15 |

The selector is slightly better at 30 and 60 min, worse at 180 min, and much better at 360 min. For 30–180 min combined, equal-station NMAE is 0.051489 versus 0.050265, making adaptive 2.435% worse; equal-gap NMAE is 0.052894 versus 0.051560, making adaptive 2.587% worse. The 360-min group accounts for more than 100% of the net equal-gap gain because the combined shorter groups offset part of that gain. `duration_improvement_decomposition.csv` reports the exact additive decomposition of the pooled difference.

### 4. Choptank's zero output under the legacy gate is structural

The frozen visible scale is `max(0.025*IQR, 0.05*IQR + 0.5*abs(right-left))`. At the stored IQR of 0.04 ft, its minimum is 0.002 ft. The station quantiles for durations 30/60/180/360 min are 10/5/5/25, giving minimum halfwidths of 0.020/0.010/0.010/0.050 ft. Every minimum exceeds the legacy 0.006-ft allowance. No target-specific boundary difference can change that conclusion while the rule remains frozen.

An explicitly posthoc **allowable halfwidth floor** of 0.010 ft admits 28/120 gaps, but only 16/28 are covered. It therefore does not solve the conditional-coverage limitation. This sensitivity leaves the intervals and quantiles unchanged. It is not an uncertainty-scale floor, an instrument-accuracy assumption, or a proposed new operational rule. Raising the visible-scale floor alone while keeping multipliers fixed cannot increase acceptance. A redesigned normalizer or scale requires calibration on development data and new evaluation.

### 5. Include uncertainty and original-unit errors without changing their meaning

The equal-station five-day block interval for adaptive minus PCHIP mean NMAE is [-0.030648, -0.015659]. The interval for adaptive minus posthoc local trend is [0.000031, 0.010214]. The shared-calendar alternative gives [-0.037283, -0.013145] and [0.000028, 0.010578] for equal-gap differences. The two resampling designs correspond to different weighting schemes and should not be presented as interchangeable intervals.

The extended results preserve both designs. New pooled median, p90, and paired-win intervals use the shared-calendar resamples so that all methods remain paired and common date shocks remain together. These are exploratory descriptive intervals over one month with only six blocks.

The normalizer reconciliation confirms that all five IQRs in the evaluated case records match the frozen station profiles. Adaptive mean MAE in original units is Battery 0.035819 m, Key West 0.015613 m, San Francisco 0.024535 m, Choptank 0.006177 ft, and Potomac 0.007996 ft. These errors measure agreement with archived readings, not an independent physical reference.

`station_errors_original_units.csv` and `station_duration_errors_original_units.csv` report MAE, mean per-gap RMSE, and maximum-error summaries for the four baselines and frozen selector. `nrmse_supplementary.csv` reports mean per-gap RMSE divided by the frozen IQR; it is not the square root of a pooled mean-square error. Local-trend RMSE is left missing because the archived case output does not contain it; local-trend MAE is recoverable from its NMAE and the verified IQR. Retain RMSE/NRMSE definitions if these supplementary outputs are cited.

### 6. Crossed-start sensitivity remains posthoc

For the existing 2,294 crossed-start cases, equal-station NMAE is 0.060646 for adaptive and 0.083299 for PCHIP. Applying the already-frozen MAIN rule gives 2,239/2,294 covered (97.6024%), 1,154/2,294 accepted (50.3051%), and 1,099/1,154 accepted gaps covered (95.2340%), with 59 primary and 20 secondary tolerance exceedances. These reuse May observations and do not constitute new data or an untouched holdout.

## Output map

| Output | Purpose |
| --- | --- |
| `revision_metrics.json` | Main numerical reconciliation for manuscript editing |
| `normalizer_reconciliation.csv` | Evaluated vs frozen IQR values |
| `method_summary.csv` | Six-method means, medians, p90, paired wins/ties/losses |
| `method_strata.csv` | Station, duration, and station-by-duration normalized scores |
| `station_errors_original_units.csv` | Station-level MAE, RMSE, and maximum-error summaries |
| `station_duration_errors_original_units.csv` | Full station-by-duration physical-unit scores |
| `nrmse_supplementary.csv` | Mean normalized per-gap RMSE, with missing local-trend RMSE explicit |
| `duration_improvement_decomposition.csv` | Additive contribution of each duration to pooled gain |
| `gate_case_decisions.csv` | Auditable per-case recomputation for all frozen gate variants |
| `gate_summary.csv`, `gate_summary_all_strata.csv` | Pooled and station-first coverage/acceptance plus selected risks |
| `choptank_gate_lower_bounds.csv` | Proof of structural zero acceptance under the legacy gate |
| `choptank_allowance_floor_sensitivity.csv` | Posthoc allowance-floor results with unchanged intervals |
| `bootstrap_summary_extended.csv` | Both resampling designs, estimates, and percentile bounds |
| `table4_distribution_intervals.csv` | Pooled mean, median, p90, and win intervals for Table 4 or supplement |
| `*_bootstrap_replicates.csv` | Complete reproducible bootstrap draws |
| `crossed_start_MAIN_cases.csv`, `crossed_start_MAIN_gate_summary.csv` | Reconciled MAIN-gate crossed-start sensitivity |
| `crossed_start_method_summary.csv` | Both weighting schemes for the crossed-start method comparison |
| `figures/F1_*`, `figures/F2_*`, `figures/F3_*` | Protocol-aligned PNG and PDF figures |
| `verification_checks.csv`, `run_metadata.json` | Numeric reconciliation, input/script hashes, and environment |

The three new figures were visually checked for readable labels and unclipped content. Their captions distinguish equal-station bars from pooled numerator/denominator annotations.
