# Reproduction guide

The maintained command guide is [PIPELINE_COMMANDS.md](PIPELINE_COMMANDS.md). Start with the repository-root `README.md` for installation and the analysis map.

```bash
python -m pip install -r requirements-tested.txt
python scripts/verify_release.py
python scripts/reproduce.py --output runs/reproduction
```

Use a new output directory. The run uses included archival data offline, writes logs and regenerated outputs separately, and fails on a numerical or categorical mismatch. The root release manifest concerns this delivered package; historical acquisition and frozen-configuration manifests remain separate and unchanged.

The revised main May summaries use the 0.30 conservative gate and equal station weights. Legacy outputs remain labelled and preserved. Source-free Phase22 execution uses public derived facts; full documentary extraction requires authorized original documents. See [RIGHTS_AND_SOURCE_POLICY.md](RIGHTS_AND_SOURCE_POLICY.md).
