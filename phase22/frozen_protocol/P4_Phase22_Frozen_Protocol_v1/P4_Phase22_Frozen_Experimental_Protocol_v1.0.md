# PHASE 22 | FROZEN EXPERIMENTAL PROTOCOL

**Paper 4 — Time-aware measurement evidence and provenance validation of digital hydrometric records**

| Document control | Record |
|---|---|
| Protocol ID | `P4-PH22-2026-12-01-V1` |
| Version / internal freeze | `1.0.0` / 1 December 2026 |
| Research phase | Phase 22; prospective comparison **after** reviewing source documents and completing Phases 18–21 |
| Registration status | **Internally frozen; not externally preregistered and not independently blinded** |
| Evidence | 2 USGS stations; 7 documentary events, 13 documentary claims, 12 archived positive controls, 10 synthetic policy tests |
| Study status | **Protocol and case manifests frozen; Phase 22 method scoring not yet performed** |
| Canonical record | This Markdown file, CSV registers, JSON rules, SHA-256 manifest; DOCX is a readable rendering |

## 1. Executive scientific decision

The frozen May 2025 reconstruction benchmark (576 eligible gaps across five NOAA/USGS series) and the subsequent Step 1D/1E independent replications are **prior work, not a new Phase 22 outcome**. They remain unchanged. Phase 22 evaluates *measurement claims and the adequacy of their supporting evidence*, not new imputation accuracy.

This study tests whether explicit instrument-event status, historical reference applicability and knowledge availability can prevent unsupported certification of water-level records or derived absolute elevations. It does **not** assume RDF is superior, that the Choptank datum discrepancy is a confirmed error, or that missing Potomac observations have known numerical truth. Any demonstration of policy correctness on investigator-constructed cases will be described as a **software-policy conformance test**, not an independently demonstrated physical sensor fault-detection rate.

## 2. Questions, expectations and falsification criteria

**RQ1 (measurement evidence):** When source-integrity and measurement metadata are the same, does explicit processing of time-valid instrument and datum evidence change the defensibility of stage and absolute-elevation claims relative to a metadata-only implementation?

**RQ2 (representation):** Does an RDF/SOSA/PROV/SHACL-based realization of the same rules and evidence change admissibility decisions, trace completeness, adaptation effort, or computational cost relative to a fully informed procedural implementation?

**RQ3 (limits of evidence):** Does the workflow keep unresolved datum references, noncontemporaneous field readings, corrected sensor data and truly unobserved outages distinct rather than converting uncertainty into invented measurement truth?

**E1, engineering policy expectation:** On these frozen source-informed policy tasks, the time-aware procedural gate should avoid unconditional acceptance where a required time-valid reference, instrument status or provenance chain is unresolved. This is a required implementation property, **not by itself evidence of scientific novelty**.

**E2, equivalent-information expectation:** Time-aware procedural G2 and semantic G3 should make identical admissibility decisions when given identical normalized evidence and rules. Any difference first indicates implementation or representation defects, not scientific superiority.

**E3, independent real-world hypothesis (conditional):** In a future independently adjudicated extension, G2 may reduce unsupported acceptance relative to G1 without proportionately increasing unjustified deferrals on valid controls. **This is not testable as physical-detection accuracy until independent reference labels exist.**

**Failure / null interpretations:** If G2 adds no usable evidence distinction beyond G1, if both methods abstain indiscriminately, if timelines cannot be established, or if documentary labels merely restate designed software rules, then no new measurement-specific empirical benefit has been established. A negative or neutral outcome must be retained.

## 3. Scope, evidence and case selection

### 3.1 Research cohorts (exactly frozen)

| Cohort | Unit | N | Role and permitted interpretation |
|---|---|---:|---|
| A — Real documentary events | Event/episode | 7 | Seven actual station-document cases; descriptive evidence analysis, not seven independent sensor-truth experiments |
| A1 — Documentary claim tasks | Claim request | 13 | Precommitted documentary **policy expectations**; no claim of external adjudication |
| B — Archived positive controls | Stage-boundary record | 12 | Prior May 2025 original, source-hash-linked USGS boundary observations; source admissibility controls, not independent physical accuracy references |
| C — Constructed policy tests | Synthetic claim request | 10 | Explicitly simulated missing/evolving metadata; conformance and temporal-leakage checks, not natural faults |
| Total registered task requests | Claim request | 35 | Keep real/archived/synthetic categories separate; D02 is excluded from numerical ground-truth scoring |

The exact task list is `claim_task_register_v1.csv`. Positives were deterministically chosen as the valid 30-minute May 2025 original pre-gap boundary records on May 1, 6, 11, 16, 21, and 26 for each of two USGS stations. If a target day had no eligible record, the first subsequent day with an eligible case was used (May 27 for Potomac's May 26 target). Each control retains the original case ID, boundary record ID and source-file SHA. These are **not new field observations**.

The documentary case IDs are P22-01 to P22-07 and map to the source registry as follows.

| Case | Station | Source-backed issue | Scientific restriction |
|---|---|---|---|
| P22-01 | 01646500 | Aug 20–26, 2024 bubbler-line failure / deleted incorrect data | No independent target level for missing interval |
| P22-02 | 01646500 | Sep 19–20, 2024 documented +0.79 ft processing offset | Corrected records are not raw or independent field truth |
| P22-03 | 01646500 | Sep 20 visit: 08:43 staff 2.67 ft, before-service bubbler 1.89 ft, later 09:45/09:47 checks | Do not call all these readings synchronized; time zone needs checking |
| P22-04 | 01646500 | Apr 25 survey / Apr 30, 2025 station revision: new 37.04 ft vs older 37.20 ft NAVD88 | Difference is in datum determination; not proof of physical gage movement or sensor bias |
| P22-05 | 01491000 | Historic workbook H7 = 2.31575 ft vs published 2.73 ft NAVD88 | Different benchmark lineages / applicability unresolved |
| P22-06 | 01491000 | Archived VERTCON record: NGVD29 3.510 -> NAVD88 2.729 ft | Arithmetic is consistent with published 2.73 ft to rounding, not independent stage validation |
| P22-07 | 01491000 | Documented 2024 removal of four spike events | Deleted observations are not automatically known physical truth |

**Source confidence:** The source files are in user-provided ZIP archives. Their SHA-256 values are reproducible in `source_registry_v1.csv`; matching hashes prove internal file integrity but not separate authentication of USGS authorship. The email-style USGS response supplied in chat gives general guidance and is not an independently verified station-specific adjudication. Unverified public-availability dates are represented as `UNKNOWN`, never guessed.

### 3.2 Time, measurement identity, scope

Each evidence assertion must preserve (i) station and observed-property/series identity; (ii) source file, page/worksheet cell, checksum, and retrieval/archival record; (iii) event-valid interval; (iv) document revision/creation time where known; (v) date the evidence could actually have been known publicly, **separately**, if verified; (vi) units/reference; and (vii) whether the record is original, corrected, estimated, or a field check.

Local gage height and absolute water-surface elevation are different claims. For a valid station-specific vertical reference:

`H_NAVD88(t) = h_local_gage(t) + Z_gage_NAVD88(t, reference_version)`

The equation is only applicable when the chosen `Z` is valid for the station/observation period and authorized evidence version. A constant vertical offset does not improve interpolation error. Transformation uncertainty and station-datum uncertainty are **not** the same as gap-prediction interval uncertainty; a reference revision is not a per-sample sensor correction.

As-of questions must only use evidence for which `known_at <= decision_as_of` is supported by the archive. If only a document revision date is known, it does not automatically prove the original date of public availability; strict as-of certification is then deferred. Intraday timestamps with unspecified local time zone are not converted to UTC without evidence. A missing date is `UNKNOWN`, not a negative result.

## 4. Competing methods and identical evidence policy

| Gate | Frozen input and logic | Interpretation |
|---|---|---|
| G0 — Numeric-only | Finite numeric value / basic format; no source or temporal checks | Deliberately weak control, not a fair substitute for G1 |
| G1 — Metadata-aware procedural | Same evidence snapshot; checks station, series, source hash, unit, declared reference and status flags, but does not reason over event-valid and knowledge times | Strong conventional *static* comparator |
| G2 — Time-aware procedural | G1 checks plus event-valid/known-at logic, correction lineage, instrument status and reference-version reconciliation | Proposed measurement-evidence decision method |
| G3 — Time-aware RDF | The exact same facts and decision rules as G2, encoded with SOSA/PROV/RDF and supported SHACL constraints plus equivalent external source and temporal checks | Representation/equivalence comparison, not presumed superiority |

G1, G2 and G3 receive the **same raw case/evidence snapshot**; G1 intentionally omits only the temporal-reasoning operation. G2 and G3 must agree on the same normalized decision tuple (claim scope, decision, reason codes and source pointers). A SHACL structural validation alone cannot prove semantic reference equality or real-world source authenticity. Run an external full W3C SHACL 2017 processor when available; if unavailable, disclose that limitation and do not label a local subset as standards-complete.

No method may access hidden May 2025 reconstruction targets to decide admissibility. No method may infer benchmark correspondence or measurement provenance from source filenames alone.

## 5. Frozen outcome ontology and reason codes

- `ACCEPT_LOCAL_STAGE`: an original or explicitly labeled estimated value has adequate original-series evidence in the local gage reference; it does **not** certify sensor accuracy or an absolute elevation.
- `ACCEPT_ABSOLUTE_ELEVATION`: the value has valid local-stage provenance, an applicable verified absolute reference and transform if needed, and supporting evidence available in the specified as-of view.
- `QUALIFY`: a true but narrower source-linked statement is permitted (e.g. corrected/adjusted value, documented historic conversion, current reference without claimed historical applicability) with explicit caveat; not an unconditional certification.
- `DEFER`: required evidence is missing, conflicting, inapplicable or not yet established, and the requested stronger claim must not be issued.
- `NOT_ASSESSED`: **evaluation-only** marker for a claim outside defensible numeric truth assessment; not a fifth method output class.

Mandatory output fields: `task_id`, `gate`, `requested_claim`, `claim_scope`, `decision`, `reason_codes`, `used_source_ids`, `reference_version`, `evidence_valid_at`, `evidence_known_at`, `runtime_ms`, `error_if_any`. The validator must not emit an accepted absolute elevation with an unresolved datum; a purported original water-level reading from a period documented as unobserved must be deferred. Reason codes and decision rules are frozen in `policy_rules_v1.json`.

**Decision order:** (1) establish request and observation identity; (2) verify file/source integrity, unit and reference compatibility; (3) apply source approval/quality and event-valid instrument/correction information; (4) check datum applicable-to-date and known-as-of availability; (5) determine whether the request is for local stage, derived absolute elevation, a statement about a processing event, or physical measurement accuracy; (6) issue the narrowest justified outcome, retaining source links and reasons. Missing evidence yields defer/qualified description, never fabricated correction or physical error.

## 6. Reference labels and adjudication firewall

Before running any G0–G3 predictions, freeze the attached task IDs, expected **software-policy** decisions and source links. These expectations are investigator-authored after the document review. They are suitable to check implementation conformance **only**; the draft labels are not independent expert or instrument-accuracy truth.

For a future real-world empirical correctness study, request two reviewers with relevant station/survey expertise to independently label documentary tasks from source excerpts without seeing gate predictions. Use the blank `blind_adjudication_blank_v1.csv` to record both decisions, source basis, confidence and disagreements. Resolve disagreements before unlocking method predictions. If no independent labels become available, report documentary policy compliance and avoid calling it fault-detection accuracy.

Unknown or unadjudicable cases remain visible with `ground_truth = UNKNOWN`; they are excluded from physical false-positive-rate denominators but counted in deferral/evidence-coverage tables. Do not convert uncertain cases to positive or negative labels. Repeated tasks nested within one event must not be counted as independent field incidents.

## 7. Exact experimental procedure

1. **Lock source bytes.** Verify supplied ZIP SHA-256 and all 9 relevant internal documents against `source_registry_v1.csv`; retain original unmodified files locally without assuming redistribution permission for every item.
2. **Lock cases.** Verify exactly 7 real documentary events, 13 documentary tasks, 12 positive controls and 10 synthetic variants. Preserve all 35 task IDs and all source links. Inspect precise timezone and reference applicability; record unanswered questions as `UNKNOWN`.
3. **Lock G0–G3 code and environment.** Record code commit/hash, Python/RDF/SHACL library versions, operating system, numeric precision, adaptation mappings and execution parameters before scoring. No post hoc method tuning on frozen cases.
4. **Separate data access.** Create read-only evidence snapshots for each task. For historical as-of tasks, attach only independently supported `known_at` information; controlled synthetic as-of values must remain marked `SIMULATED`.
5. **Run four gates in identical task order**, alternating method execution order across five warm-state timing repeats. Persist machine-readable output plus source/reason traces; G2 and G3 receive equal normalized facts.
6. **Compare results using the prespecified metrics** in Section 8, always keeping documentary, positive-control and constructed results in separate strata.
7. **Audit discrepancies.** If an implementation error is discovered, preserve original runs, publish the defect, create a numbered amendment and rerun all methods symmetrically. Do not silently relabel cases or tune acceptance thresholds.
8. **Document limits.** Reconcile or explicitly leave open Choptank benchmark history, Potomac revision applicability, sensor-data availability and full SHACL standards execution.

## 8. Metrics, analysis and precommitted success conditions

**Primary, if independently adjudicated labels are obtained:** count and proportion of *unsupported unconditional acceptances* among independently verified non-admissible claims. Compare G2 versus G1 on paired identical claims. Also count unjustified deferrals among independently verified valid claims. Without both positive and negative independent reference cases, no real-world error rate will be reported.

**Primary available now:** agreement with frozen documentary *policy* labels (counts, not measured sensor accuracy), exact count of invalid synthetic claims unconditionally accepted, and exact source-linked reasons for every deferred claim. Keep the three evidence strata separate.

**Secondary:** valid original-local-stage control retention; `ACCEPT_ABSOLUTE_ELEVATION` claims with complete applicable datum-version trace; as-of leakage count; source-provenance completeness; G2/G3 exact tuple disagreement count; per-method median wall time over 5 warm-state repetitions; observed peak-memory metric with measurement method specified. Report counts by station and *event group*, not only a pooled task total.

**Implementation quality gates (not novelty proof):** zero future-evidence leakage on simulated as-of tests; zero accepted absolute elevations with an unresolved reference; zero falsely certified missing readings during documented outages; complete hash/series/reference traces for all accepted outputs; G2/G3 decision parity or fully documented defects. A failure invalidates the implementation claim until corrected and rerun.

**Scientific publication go/no-go:** A measurement-specific empirical improvement may be claimed **only if** a tangible G1-to-G2 difference is supported by independently adjudicated real cases with no corresponding indiscriminate loss of admissible outputs. Absent such labels, the paper may report a transparent documentary feasibility and rule-conformance study, but must **not** assert real-world sensor-error detection superiority or metrological accuracy. One or two stations are inadequate for broad generalization; any inferential extension must add new independent event/station replication after a separately frozen extension.

No unqualified statistical significance will be calculated from 35 policy tasks that are clustered in seven events. If enough independent real events are later acquired, report exact paired tests or hierarchical resampling clustered by event/station, with intervals and denominators specified; do not treat multiple task variants as independent physical experiments.

## 9. NOAA NCAT and absolute-reference control

NCAT/VERTCON is applicable only to supported coordinate/reference transformations and returns a transformation estimate with method-dependent error information. Log the exact NCAT software/grid version, original coordinates, horizontal frame, vertical datum, survey/revision date, units, source, transformation estimate and uncertainty representation. The current official NCAT documentation states that it does not convert directly between ellipsoidal and orthometric heights. A transformation does **not** verify water-level sensor accuracy, reconcile unexplained historical benchmark chains, or supply independent truth for missing water levels. Treat tidal datums and orthometric references distinctly.

## 10. Governance, deviations and release

**Frozen today:** identity of the seven documentary events and 35 task requests, synthetic-test definitions, input snapshots/source hashes, output classes/reason codes, G0–G3 definitions, fairness policy and metrics. This freeze follows examination of the source cases; **not** an external preregistration. All new measurements, confirmed revisions and expert labels must be introduced as explicitly dated evidence updates, never silently substituted into historical as-of snapshots.

**Change-control rule:** after first Phase 22 gate scoring, preserve this package immutably. Material changes require `v1.1+` with rationale, altered case/label diff, date, and distinct exploratory/confirmatory classification. The SHA-256 manifest is an internal integrity mechanism, not a trusted external timestamp or certification.

**Current blockers:** Independent benchmark-chain reconciliation for Choptank; source availability/effective dates and retroactive processing for Potomac; independent raw/field measurements for quantitative sensor-error validation; optional full SHACL engine. None prevents reporting a well-limited documentary feasibility experiment, but they prevent stronger physical reliability claims.

## 11. Deliverables and stopping rule

This release provides a formal protocol (`.md` + `.docx`), real evidence ledger, 35-task register, original-source hash registry, frozen decision rules, blank independent adjudication form, reproducibility instructions and immutable internal manifest. No Phase 22 method outcomes are included in the frozen package.

**Stop before journal novelty claims** if no independently adjudicated real event can differentiate the time-aware gate from a fully informed static baseline, if historical datum lineage is unverifiable, or if the method only passes its own synthetic policy rules. Preserve the negative result and position it as engineering feasibility instead.

## References and documented sources

- User-supplied archives: `01646500-request(1).zip`, `01491000-request(1).zip`; exact internal PDF/workbook locations and hashes in `source_registry_v1.csv`.
- May 2025 frozen original-stage controls: `P4_Phase20_Recovery/verified_results/phase20_frozen_adaptive.csv` (frozen prior experiment; 26 source JSON files independently checksum-verified in Step 1D).
- NOAA NGS. NCAT — Coordinate Conversion and Transformation Tool: https://www.ngs.noaa.gov/NCAT/ (checked 1 December 2026).
- W3C. Shapes Constraint Language (SHACL), 2017 Recommendation: https://www.w3.org/TR/shacl/ (checked 1 December 2026).
- W3C. SOSA/SSN ontology: https://www.w3.org/TR/vocab-ssn-2017/; PROV-O: https://www.w3.org/TR/prov-o/.
- Prior manuscript and Step 1D/1E replication reports retained separately. Not a new proof of sensor accuracy.
