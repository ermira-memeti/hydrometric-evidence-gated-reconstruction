# Phase 22: reproducible policy decisions and optional source verification

The public package contains the **35 structured evaluation inputs**, frozen task register, source/member hashes, policy rules, output schema, and complete gate and scoring code. The repository reproduction command reruns all 140 decisions from these inputs. Narrative evidence notes were removed from the original normalized snapshot; all fields used by the validators are unchanged. `inputs/public_snapshot_manifest.json` records original and released snapshot hashes and the transformation.

Original station ZIP archives, PDF reports, and workbooks are excluded. The released facts are researcher interpretations. Reproducing decisions from those facts does not independently establish that the interpretations are correct, reauthenticate USGS authorship, or verify true sensor errors.

## Public replay

From the repository root, after installing `requirements.txt`:

```bash
python scripts/reproduce.py --output runs/reproduction
```

This creates an isolated working copy, runs `02_execute_gates.py` before `03_score_and_report.py`, and compares decisions, reason codes and source IDs with archived results. Expected labels enter only during scoring. Outputs are in `runs/reproduction/work/phase22/results/` and the validation report is `runs/reproduction/validation_report.json`.

For a direct phase-only replay in a disposable copy:

```bash
python phase22/code/02_execute_gates.py
python phase22/code/03_score_and_report.py
```

These direct commands write `phase22/results/`; use the repository runner to preserve archived output tables.

## Authorized original-document verification

If you already have permission to use them, place the following exact source archives in a local directory outside the repository:

- `01491000-request(1).zip`
- `01646500-request(1).zip`
- `P4_20_results_to_upload(1).zip`

Then run:

```bash
python scripts/reproduce.py --output runs/authorized_reproduction --phase22-source-dir /path/to/authorized/archives
```

This additionally executes `01_prepare_evidence.py`, verifies archive and member hashes against the source registry, extracts the specified evidence, and verifies positive controls from approved archived USGS records. A different archive revision fails verification and is not silently substituted. This run directory contains source-archive copies and must remain private; it is not part of the GitHub release.

## Meaning of the results

The experiment contains 13 documentary requests (12 scorable for designer policy agreement), 12 source-linked positive controls, and 10 constructed synthetic scenarios. The documentary requests arise from seven events and are not independent incident samples.

| Cohort | G0 | Corrected G1 | G2 | G3 RDF prototype |
|---|---:|---:|---:|---:|
| Documentary (12 scorable/13 registered) | 3/12 | 12/12 | 12/12 | 12/12 |
| Source-linked positive controls (12) | 12/12 | 12/12 | 12/12 | 12/12 |
| Constructed synthetic scenarios (10) | 2/10 | 8/10 | 10/10 | 10/10 |

G1–G2 decisions differ only in two synthetic evidence-availability scenarios. G2 and G3 match on all 35 decision tuples. G3 uses a separate RDF traversal/policy evaluator and local structural checks; no complete third-party SHACL engine was executed.

The initial G1 run omitted a static declared-reference comparison and was corrected after scoring; see `docs/G1_COMPARATOR_CORRECTION.md`. Earlier gate code and cohort results are retained in `historical/`. Some frozen expected reason labels fall outside the permitted enumeration, so the manuscript reports decision-class agreement rather than exact agreement with those expected reason strings. Validator output reason codes are schema-checked.

No blinded independent adjudication or physical-fault sensitivity/specificity is established by this experiment.
