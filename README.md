# Evidence-gated reconstruction of hydrometric time series

Research software and archived inputs for **Evidence-Gated Retrospective Reconstruction of Hydrometric Time Series: A Chronologically Separated, Source-Verifiable Evaluation**.

This revision release (3 December 2026) contains the complete executable implementation used for the released numerical experiments, the public documentary-policy replay, the manuscript corrections, and their case-level results. The original historical inputs and reported results remain preserved. New analyses and corrected summaries have separate paths.

## Start here

Use Python 3.12 for the environment tested in this release. From this directory:

```bash
python -m pip install -r requirements-tested.txt
python scripts/verify_release.py
python scripts/reproduce.py --output runs/reproduction
```

`requirements.txt` also gives compatible dependency ranges. A virtual environment is recommended for installation. The reproduction command is **offline**: it uses the included archived responses and creates a new working directory. It never replaces original observations, frozen configurations, or reference result tables. Choose a different output directory if the first already exists.

Read `runs/reproduction/validation_report.json` for the result of each stage and the comparisons with preserved results. Stage logs are in the same run directory. The released validation receipt is in [`results/reproducibility/reproduction_validation.json`](results/reproducibility/reproduction_validation.json).

**Do not rerun original scripts directly inside archived result directories if you intend to preserve the release byte-for-byte.** Use the runner or the individual commands with a new output directory in [the command guide](docs/PIPELINE_COMMANDS.md).

## Which results belong to the revised paper?

| Analysis | Inputs and implementation | Outputs to use |
| --- | --- | --- |
| Original May 2025 point predictions and archived reporting path | `analysis/phase20_output/`, `analysis/run_primary_replay.py` | `analysis/verified_results/` and `inputs/` retain the old station-multiplier/0.15 gate and equal-gap summaries |
| Corrected main May summaries | `analysis/run_statistical_revision.py` | [`results/revision/`](results/revision/): equal-station errors, conservative/0.30 MAIN gate, conditional coverage, distributional summaries and bootstrap intervals |
| Original training and calibration reproduction | `historical/phase18/`, `analysis/P4_19_results_to_upload.zip`, `analysis/run_historical_audit.py` | [`results/historical_audit/`](results/historical_audit/): exact periods, recovered selections, quantiles, event-exclusion sensitivity |
| Exploratory local-trend smoother and method-specific envelopes | `analysis/replay_method_calibration.py` | Regenerated `analysis/verified_results/` in the run working copy; preserved counterparts in `inputs/` |
| Shifted- and crossed-start sensitivity | `experiments/shifted_start/`, `analysis/run_crossed_start_exploratory.py` | Archived legacy outputs plus corrected crossed MAIN summaries in `results/revision/` |
| NOAA official tide plus linear boundary residual | `additional_data/noaa_predictions_2025_05/`, `analysis/run_noaa_residual_baseline.py` | [`results/noaa_residual/`](results/noaa_residual/): 360 matched coastal cases; post-hoc point-accuracy comparison |
| Natural Potomac gaps | `analysis/run_natural_outage_demo.py` | [`results/natural_outages/`](results/natural_outages/): decisions and provenance for 118 missing slots in 82 runs, with no truth-based scores |
| Additional June–December 2025 evaluation | `additional_data/june_december_2025/`, `analysis/run_additional_period_cadence.py` | [`results/additional_period_aligned/`](results/additional_period_aligned/) and [`results/additional_period_strict/`](results/additional_period_strict/); raw responses, preacquisition design and pre-scoring cadence amendment included |
| Controlled provenance ablation | `experiments/provenance_ablation/` | 576 controls plus 1,728 modified cases and validator decisions |
| Documentary policy experiment | `phase22/inputs/`, `phase22/protocol/`, `phase22/code/` | 140 decisions for 35 structured tasks; [public and authorized-source modes](phase22/README.md) |

The detailed [manuscript-to-output map](docs/MANUSCRIPT_RESULTS_MAP.md) identifies the corrected tables and figures. [Historical audit notes](docs/HISTORICAL_AUDIT.md) explain the training dates, reporting increments, masking, and September event sensitivity.

## Why the May headline figures changed

The preserved local protocol specifies **station-first averaging** and the Phase 19 **conservative interval multiplier with a normalized half-width threshold of 0.30**. The earlier reporting script instead used equal gap weights and a station-only multiplier with threshold 0.15. The revision reports the protocol-consistent summaries and retains the earlier outputs as a legacy sensitivity; it does not alter frozen source files or retrospectively disguise that reporting correction.

| Quantity | Revised main summary | Earlier reporting sensitivity |
| --- | ---: | ---: |
| Adaptive mean NMAE | 0.060519, equal station weights | 0.062347, equal gap weights |
| PCHIP mean NMAE | 0.083655, equal station weights | 0.086379, equal gap weights |
| Adaptive relative reduction | 27.66% | 27.82% |
| Pooled whole-gap coverage | 558/576 (96.9%) | 541/576 (93.9%) |
| Pooled accepted windows | 293/576 (50.9%) | 258/576 (44.8%) |
| Pooled accepted-window coverage | 275/293 (93.9%) | 238/258 (92.2%) |

The mean of station coverage percentages is 97.0% and mean station acceptance is 52.0% under MAIN; these differ from pooled percentages because station counts differ. Choptank's accepted-window coverage is only 16/28 (57.1%). Overall coverage does not establish station-conditional reliability. The adaptive–PCHIP gain is concentrated in the six-hour schedule; the shorter pooled schedules slightly favour PCHIP.

Stronger comparators further bound the accuracy claim: the post-hoc local-trend mean is 0.055399 under equal station weights, and the NOAA tide-plus-residual comparator has NMAE 0.019087 on the same 360 coastal cases, versus 0.043835 for the adaptive selector. These comparisons do not establish calibrated issuance for the added NOAA estimator.

## Additional June–December 2025 evaluation

The revision includes a newly acquired seven-month period at the same five stations. The expanded selector adds the fixed local-trend smoother as a candidate, with all method choices and interval coefficients based only on the original 2024 training and calibration masks. The candidate set, historical choices, gap schedule, bootstrap design and engine were recorded before acquisition in this execution. Internal timestamps do not establish external preregistration or first-ever non-exposure.

A Potomac change from 15-minute to 5-minute sampling required a documented source-QA amendment **before scoring**. The aligned analysis selects actual approved observations at the original 15-minute timestamps; it never averages or interpolates them. The strict sensitivity keeps the original cadence criterion and explicitly excludes incompatible masks. Both frozen engines and both results are preserved.

| Quantity | Grid-aligned additional period |
| --- | ---: |
| Eligible/planned artificial gaps | 4,198/4,280 |
| Expanded-selector equal-station NMAE | 0.043216 |
| PCHIP equal-station NMAE | 0.069985 |
| Original-selector equal-station NMAE | 0.049758 |
| Fixed local-trend equal-station NMAE | 0.045389 |
| Expanded-selector whole-gap coverage | 4,124/4,198 (98.24%) |
| Expanded-selector accepted windows | 2,281/4,198 (54.34%) |
| Coverage among accepted windows | 2,211/2,281 (96.93% pooled; 93.73% mean of station percentages) |
| Choptank coverage among accepted windows | 127/171 (74.27%) |

The expanded selector's aggregate error is 38.25% lower than PCHIP's. Fixed local trend nevertheless performs better in December, and Choptank's conditional undercoverage remains. The strict run preserves the aggregate method ordering but contains only 47 Potomac windows, all in June. See the [additional-period README](additional_data/june_december_2025/README.md) for the complete chronology, 43-block bootstrap, source QA, exclusions and verification results. The main reproduction command runs both modes offline and compares their case-level outputs with the archived results.

This release covers May plus seven additional months at five existing stations. It does not add a full 12-month cohort, new stations, independently characterized flow/storm strata, or physical truth for naturally missing observations.

## Data and execution provenance

- Phase 18 training inputs have been recovered. Raw-to-canonical checks cover 8,811 observations and reproduce all 36 original selection cells, including the 20 cells used in the five-series study.
- Choptank's 0.04 ft IQR comes from 336 readings over approximately 3.5 days in September 2024; it is not an annual IQR. All five frozen normalizers match the May case records.
- Phase 19 calibration is 8–14 September 2024. The documented Potomac 19–20 September event lies in the 15–21 September tuning split. Explicit event-exclusion sensitivities retain the 0.30 threshold. Archived approved values are not adjusted by 0.79 ft a second time.
- Each artificial gap is masked separately. PCHIP uses four observations on each side, eight total. The local harmonic model uses up to 24 hours on each side, within a continuous segment.
- Original acquisition URLs, timestamps, record identities, and digests are included. Hashes verify byte consistency; they are not external timestamps, scientific preregistration, or physical sensor certification.
- The original Phase 21 execution source was not recovered. The included implementation independently reconstructs those exploratory computations from archived specifications and inputs. It must not be described as the recovered original program.

The [mentor response](docs/MENTOR_RESPONSE.md) maps each requested correction to its implementation and states which optional extensions remain outside the release. The [upload guide](docs/UPLOAD_TO_GITHUB.md) explains how to place these files at the repository root and update the anonymous review mirror.

## Documentary reproduction and source access

The public Phase 22 code runs from released **structured derived facts**, task definitions, rules and source identifiers. Narrative documentary excerpts were removed, while computational fields were preserved. The public replay matches all 140 stable decision tuples obtained locally from the authorized original-document extraction.

Original S01–S09 station PDFs, workbooks, private correspondence and request ZIPs are **not included**. Reproducing rule decisions from the derived facts does not independently validate their documentary interpretation. Authorized extraction is supported separately, as explained in [`phase22/README.md`](phase22/README.md). Generated authorized-source workspaces must stay outside the published package.

## Acquiring data again

Archived responses are the authoritative inputs for reproducing these results. APIs can revise historical observations. Original acquisition programs and a safe wrapper are included under `historical/acquisition/` and `scripts/reacquire_archived_period.py`; the wrapper defaults to producing a plan and requires a new destination for execution. See [commands](docs/PIPELINE_COMMANDS.md). Do not substitute a new download for a frozen archive and still call it an identical reproduction.

## License and citation

Author-owned software and software documentation are under the [MIT License](LICENSE.md), copyright 2026 Ermira Memeti and contributors. Agency data and third-party documents retain their original source attribution and applicable conditions. See [source and release scope](docs/RIGHTS_AND_SOURCE_POLICY.md).

For citation, name this software repository and the exact commit or release snapshot used. No archival DOI is claimed by this package. Keep the record's estimated/observed status when using its outputs, and cite NOAA/USGS as the original observation providers.
