# Release checklist (every release)
- [ ] `make check` green; CI green on Linux/macOS/Windows × Python 3.9/3.13
- [ ] Clean venv install from built wheel; every README command executed verbatim
- [ ] `detdiff demo` works; screenshot in README regenerated from current version
- [ ] Codex pre-release review done; no open P0/P1 (docs/REVIEWS.md)
- [ ] No secrets/private paths in repo, wheel or sdist (`unzip -l`, `tar tzf`)
- [ ] Version bumped in `src/detdiff/__init__.py`; CHANGELOG updated; known limitations current
- [ ] Tag `vX.Y.Z`; GitHub release; PyPI upload via trusted publishing (only once authorized)

## PyPI Trusted Publishing (owner, one time; PyPI account required)
Publishing is **off** until the repository variable `PYPI_PUBLISH` is `true`; until then a `v*` tag runs CI + build
and skips the publish job, so no failing upload is ever attempted.

1. Sign in at https://pypi.org (enable 2FA) → *Your projects* → *Publishing* → **Add a new pending publisher**
   (the project does not exist on PyPI yet), choose **GitHub**, and enter exactly:
   | Field | Value |
   |---|---|
   | PyPI Project Name | `detdiff` |
   | Owner | `Jack0423` |
   | Repository name | `detdiff` |
   | Workflow name | `release.yml` |
   | Environment name | `pypi` |
2. In the repo: *Settings → Secrets and variables → Actions → Variables* → new variable `PYPI_PUBLISH` = `true`
   (or `gh variable set PYPI_PUBLISH --body true --repo Jack0423/detdiff`).
3. Publish the existing tag: *Actions → Release → Run workflow* → "Use workflow from" **Tags: v0.1.0**
   (or `gh workflow run release.yml --ref v0.1.0 --repo Jack0423/detdiff`). Approve the `pypi` deployment.
4. Verify in a clean venv: `pip install detdiff==0.1.0 && detdiff demo`, then switch the README install line to
   `pip install detdiff`.

## One-time GitHub settings (done by the maintainer agent where the API allows; see STATE.md)
- [ ] Tag ruleset protecting `v*` (only admins create/update/delete release tags)
- [ ] Environment `pypi`: deployments only from `v*` tags, required reviewer = owner
- [ ] Pages source = GitHub Actions; environment `github-pages` deploys from `main` only
- [x] Description + topics (object-detection, computer-vision, model-evaluation, regression-testing, coco, mlops,
      continuous-integration, machine-learning, python, cli)
