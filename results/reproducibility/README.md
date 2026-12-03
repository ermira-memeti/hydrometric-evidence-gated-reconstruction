# Executed reproduction record

`reproduction_validation.json` records the completed offline run: 19 stages and 14 comparisons of regenerated results with the released references. All comparisons passed. The additional-period verifier independently passed 140 source/arithmetic checks. Each stage identifies its executed code hash and a log under `logs/`. Log paths are relative; disposable workspace prefixes in log text are replaced with a dot.

`generated_output_fingerprints.csv` records bytes produced by that execution. These are run fingerprints, not the release integrity manifest. Timing fields, run timestamps, RDF serialization order and gzip headers can vary while the compared scientific results remain identical. Use the root release manifest to verify the distributed files themselves.

`phase22_source_mode_equivalence.json` records the separate authorized-source check and its exact stable-decision agreement with public structured-input replay. It does not establish independent physical truth or independent interpretation of the documentary sources. Restricted original station documents are not included.

`public_release_inventory.json` records the file inventory and documentary-source exclusion check performed before final packaging.
