# Development environment

The primary interpreter is CPython 3.12.3. `scripts/setup-env.sh` installs the editable project and the locked
development group using uv. Run `python -m br_wagons doctor` to confirm the venv and verify FreeCAD 1.1.4
(`4fd3bf320d9566a27e60069fc8387448aaa3a094`), OCCT 7.8.1 and separate Python 3.13.16.

Commit shared `.run` configurations only. Repositories use regular Git for these deliveries. Original archives and
native files are each below GitHub's 100 MB file cap. Git LFS client, quota and checksum round-trip remain
unverified. Revisit LFS when an asset requires it and validate retrieval on a private test ref before enabling it.

Full-fleet runs are manual. All checks should use the shared CLI or the underlying selector and gate modules run by
GitHub Actions. Keep CLI reports outside the tracked tree. Report path reuse fails.
