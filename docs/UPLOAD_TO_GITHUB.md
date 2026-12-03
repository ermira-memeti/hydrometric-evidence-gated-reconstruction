# Put this package in your repository

The archive contains a complete repository folder. **Extract it and upload the contents of that folder**, so `README.md`, `requirements.txt`, `analysis/`, `historical/`, `inputs/`, `phase22/`, `results/` and `scripts/` appear at the repository root. Do not upload only the ZIP or create an extra nested repository folder.

For an existing local Git checkout:

1. Copy the package contents into your checkout, replacing the corresponding released files.
2. Remove obsolete root `LICENSE_DECISION_REQUIRED.md` and old draft availability/checklist/citation-template files if they remain from an earlier upload. Their replacements are supplied.
3. Run `python scripts/verify_release.py` and, after installing dependencies, `python scripts/reproduce.py --output runs/reproduction`.
4. Review `git status` and `git diff`. Stage the released files and commit the revision in your usual way. The `.gitignore` excludes regenerated runs and private-source directories.
5. Push the commit to your chosen repository and refresh the anonymous mirror used for review. Check that its README links open and that the download includes all folders before citing that mirror in a submission.

The package does not perform a GitHub push, create a release, assign a DOI or refresh the anonymous mirror. It includes an existing author-attributed MIT license suitable for the public repository. An anonymous mirror must separately apply the review anonymization settings to filenames and file contents required by the journal; the public license retains its attribution.

Use `docs/MANUSCRIPT_RESULTS_MAP.md` to locate every updated numerical result. Preserve the historical source/configuration inputs: their hashes are checked by the reproduction code. Commit changes to your documentation with a regenerated root release manifest, not by changing any historical frozen digest.
