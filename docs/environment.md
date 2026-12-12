# Development environment

The primary interpreter is CPython 3.12.3. `scripts/setup-env.sh` installs the editable project and the locked
development group using uv. Run `python -m br_wagons doctor` to confirm the venv and verify FreeCAD 1.1.4
(`4fd3bf320d9566a27e60069fc8387448aaa3a094`), OCCT 7.8.1 and separate Python 3.13.16.

Commit shared `.run` configurations only. This repository uses regular Git. Verify Git LFS retrieval, quota and checksum round-trip on a private test ref before enabling LFS.

Full-fleet runs are manual. All checks should use the shared CLI or the underlying selector and gate modules run by
GitHub Actions. Keep CLI reports outside the tracked tree. Report path reuse fails.

Some delivered files exceed GitHub's individual Git file limit. They are stored as ordered 64 MiB parts. The
manifest identifies the complete logical file with size and SHA-256 and lists its parts. The repository keeps
the exact original bytes, including archives and oversized source assets. Restore to a new file outside the
immutable source directory:

```bash
python -m br_wagons restore-original --model BBA \
  --path Source/original/BR_BBA_R01_Complete_Project.zip \
  --output /tmp/BR_BBA_R01_Complete_Project.zip
```

The restore command checks complete-file SHA-256. Git LFS is not installed locally and the authenticated billing
usage API requires an additional scope, so available storage and bandwidth remain unverified. See
[GitHub's Git LFS billing](https://docs.github.com/en/billing/concepts/product-billing/git-lfs).
