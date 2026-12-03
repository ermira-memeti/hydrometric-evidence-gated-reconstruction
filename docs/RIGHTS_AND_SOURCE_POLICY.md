# Sources, attribution, and release scope

## Included materials

This package includes author-owned experimental software, researcher-generated analyses and figures, public NOAA/USGS observation and metadata responses, recovered historical training inputs, the public historical calibration archive, and official NOAA prediction responses. Source URLs, acquisition metadata, and file digests retain the relation to the original data providers.

The Phase 22 release additionally includes structured researcher-interpreted documentary facts, source identifiers/member hashes, task definitions and policy decisions. Narrative evidence notes were removed from the original structured snapshots without changing validator inputs. The transformation is documented in `phase22/inputs/public_snapshot_manifest.json`.

## Original documentary sources excluded

The source documents S01–S09, station request ZIPs, original correspondence and third-party GNSS report/workbook files are not part of the public package. Their presence in the private research archive does not establish permission for unrestricted distribution. Full independent verification of documentary extraction requires authorized access to those source materials.

The code offers separate public structured-input and authorized-source extraction modes. The latter creates private working copies; its output directory must not be committed. `.gitignore` excludes these run directories and the known original-source locations. It is a publication aid, not a substitute for checking the files actually selected for upload.

## License boundary

The MIT license applies to author-owned software and its software documentation. It does not relicense original agency datasets or third-party materials. Preserve provider attribution and the source conditions associated with any reused material. No legal clearance or transfer of third-party rights is asserted here.

## Scientific meaning

Original observations, approved agency revisions, reconstructed estimates, structured documentary interpretations and synthetic policy cases are distinct evidence types. The package preserves those distinctions. Checksums establish file consistency; policy replay establishes computational reproducibility. Neither establishes independent physical reference truth or externally adjudicated sensor-fault accuracy.
