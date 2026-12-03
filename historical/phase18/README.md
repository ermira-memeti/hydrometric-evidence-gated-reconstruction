# Recovered Phase 18 development inputs

These are the original canonical observations and API responses recovered on 3 December 2026 from the author-supplied `Paper4(2).zip`. They are supplied to make the earlier method-selection and normalization calculations executable. Recovery does not establish an external timestamp, preregistration, or first-inspection date.

`data/noaa_usgs_2024_canonical.csv` contains the five NOAA/USGS development series. `data/ea_2026_canonical.csv` contains four supplementary EA series required to replay the unchanged historical Phase 18 program and its legacy pooled quantiles. EA observations are not members of the five-series May 2025 numerical test cohort and are not pooled into Phase 19 MAIN calibration.

`raw/` contains the archived API observations and associated metadata. `RECOVERY_MANIFEST.json` records their bytes, hashes and archive locations. NOAA/USGS responses came from `Paper4/Paper4_PlanB_v13/raw/` in the outer archive; EA responses came from its nested `source_archive/Paper4_EA_ThirdProvider_Results_To_Upload.zip`.

The canonical files retain their historical record identifiers, source hashes, URLs, units, quantity and reference fields. No values have been corrected or replaced. The archive must not be interpreted as independently verified sensor truth.

From the repository root:

```bash
python analysis/run_historical_audit.py --repo .
```

The script verifies every canonical observation against its raw source, recreates the original normalizers, windows, model choices and calibration quantiles, and compares the results with the frozen files. It writes the new results to `results/historical_audit/`; it never overwrites `analysis/phase20_output/frozen_inputs/`.

API responses retain the source providers' terms and attribution. The project's software license does not assert ownership of the original provider data. No USGS documentary source PDFs or request workbooks are included here.
