# Release checklist (every release)
- [ ] `make check` green; CI green on Linux/macOS/Windows × Python 3.9/3.13
- [ ] Clean venv install from built wheel; every README command executed verbatim
- [ ] `visiondiff demo` works; screenshot in README regenerated from current version
- [ ] Codex pre-release review done; no open P0/P1 (docs/REVIEWS.md)
- [ ] No secrets/private paths in repo, wheel or sdist (`unzip -l`, `tar tzf`)
- [ ] Version bumped in `src/visiondiff/__init__.py`; CHANGELOG updated; known limitations current
- [ ] Tag `vX.Y.Z`; GitHub release; PyPI upload via trusted publishing (only once authorized)

## One-time owner settings on GitHub/PyPI (cannot be done from code)
- [ ] Tag ruleset protecting `v*` (only maintainers create/delete release tags)
- [ ] Environment `pypi`: deployment restricted to `v*` tags, required reviewer = owner
- [ ] PyPI trusted publisher: repo + `release.yml` + environment `pypi`
- [ ] Repo topics: computer-vision, object-detection, model-evaluation, regression-testing, coco, yolo, onnx, quantization, mlops
