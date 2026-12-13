# Release checklist (every release)
- [ ] `make check` green; CI green on Linux/macOS/Windows × Python 3.9/3.13
- [ ] Clean venv install from built wheel; every README command executed verbatim
- [ ] `visiondiff demo` works; screenshot in README regenerated from current version
- [ ] Codex pre-release review done; no open P0/P1 (docs/REVIEWS.md)
- [ ] No secrets/private paths in repo, wheel or sdist (`unzip -l`, `tar tzf`)
- [ ] Version bumped in `src/visiondiff/__init__.py`; CHANGELOG updated; known limitations current
- [ ] Tag `vX.Y.Z`; GitHub release; PyPI upload via trusted publishing (only once authorized)
