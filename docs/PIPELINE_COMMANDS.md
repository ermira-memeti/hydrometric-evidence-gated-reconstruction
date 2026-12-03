# Executing the released experiments

Use Python 3.10 or later and install the root requirements. Run from the repository root:

```bash
python -m pip install -r requirements.txt
python scripts/reproduce.py --output runs/reproduction
```

The output directory must be absent or empty. The command creates a separate working copy, regenerates numerical outputs in dependency order, replays the structured-fact policy experiment, executes the historical audit and revision summaries, reruns the NOAA prediction-plus-residual comparison from the released cache, and writes a validation report. It makes no network requests. Archived frozen input files and archived result tables are not overwritten.

## Individual new analyses

```bash
python analysis/run_historical_audit.py --repo . --output runs/historical_audit
python analysis/run_statistical_revision.py --repo-root . --output runs/revision
python analysis/run_noaa_residual_baseline.py --repo . --output runs/noaa_residual
python analysis/run_natural_outage_demo.py --output runs/natural_outages
```

The statistical revision reads preserved case-level files and compares station-weighted summaries and the 0.30 conservative gate with the archived 0.15 station gate. The original historical replay keeps its original variable names and output definitions for reproducibility. The corrected manuscript summaries are in `results/revision/`, not the archived legacy tables.

The natural-outage application is an illustration of applicability checks and provenance. It has no observed targets and reports no measured reconstruction errors or empirical coverage. Unsupported durations and insufficient context are deferred.

## Acquisition code

The original Phase19 and Phase20 acquisition scripts are preserved byte-for-byte under `historical/acquisition/`. Inspect their fixed request plans without downloading:

```bash
python scripts/reacquire_archived_period.py 19 --output acquisitions/phase19_plan
python scripts/reacquire_archived_period.py 20 --output acquisitions/phase20_plan
```

To actually reacquire, choose another new directory and add `--execute`. Reacquisition never replaces the released archived observations; APIs may return revised data. The Phase19 wrapper fixes the original plan date to 6 November 2026 so the source-window schedule does not slide with today's date. The numerical reproduction command uses released archival bytes instead.

For the added NOAA comparator only, `--download` on its analysis command can create an additional official-prediction archive. Keep any new download separate from the released cache and label its retrieval date.

## Phase22 source modes

See `phase22/README.md`. Public mode replays gates from released researcher-interpreted structured facts. Full extraction additionally requires the authorized original archives, which are not distributed. Both modes were executed during the revision and produced identical 140 stable decision tuples. This equality does not constitute independent adjudication of the documentary facts.

## Limits of completeness

All implemented estimator, uncertainty, masking, comparison, gate, scoring, provenance, and plotting routines used for the released experiments are included. Original Phase21 execution scripts were not recovered; their independent method-calibration/local-trend reconstruction is explicitly identified. Frozen historical source code retains its original form and is configured by the supplied runners. No new experiment is represented as an original preregistered or blinded test.


## June–December 2025 additional-period replay

The full reproduction command also runs both preserved cadence policies from the cached public source responses. It does not acquire data, create a new freeze, or overwrite an amendment. Standalone offline commands are:

```bash
python analysis/run_additional_period_cadence.py evaluate --mode aligned --repo . --output runs/additional_period_aligned
python analysis/run_additional_period_cadence.py evaluate --mode strict --repo . --output runs/additional_period_strict
python analysis/verify_additional_period.py --repo . --results runs
```

Both result directories must be present beneath the directory passed to `--results`. The aligned analysis contains 4,198 eligible windows and the strict analysis 3,447; each evaluates seven policies. The all-in-one runner compares every regenerated case metric, decision and source-boundary identifier with the released results, accounts for all 4,280 planned windows in each mode, and executes the independent source/arithmetic verifier.

The cadence amendment was recorded after inspection of source timestamps and quality information and before the additional-period error scoring. Grid alignment only selects existing source records; it does not interpolate observations. The strict policy is retained as a sensitivity. The documentation and frozen records are in `additional_data/june_december_2025/`. These internal chronology records do not establish external preregistration or previously unseen data across all earlier work.
