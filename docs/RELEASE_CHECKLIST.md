# Release checklist (every release)
- [ ] `make check` green; CI green on Linux/macOS/Windows × Python 3.9/3.13
- [ ] Clean venv install from built wheel; every README command executed verbatim
- [ ] `detdiff demo` works; screenshot in README regenerated from current version
- [ ] Codex pre-release review of the **package scope** done; no open P0/P1 (docs/REVIEWS.md). Package scope (A3):
      `src/`, `pyproject.toml`, `tests/`, `.github/workflows/`, `Makefile`, `README.md`, `CHANGELOG.md`, `LICENSE`.
      Guides/case studies/examples are reviewed on their own track; any open security, data-destruction or
      materially-misleading risk there must be fixed, removed or marked unverified before the release
- [ ] No secrets/private paths in repo, wheel or sdist (`unzip -l`, `tar tzf`)
- [ ] Version bumped in `src/detdiff/__init__.py`; CHANGELOG updated; known limitations current
- [ ] Tag `vX.Y.Z`; GitHub release; PyPI upload via trusted publishing (only once authorized)

## Release procedure (maintainer agent; owner keeps the final PyPI gate)
When to release: only when `main` has user-visible fixes/features worth shipping (a reproduced user bug fix is
reason enough; docs-only changes are not). Patch releases for fixes, minor releases for features (after the freeze
is lifted by user evidence).
1. Branch `release/vX.Y.Z`: bump `src/detdiff/__init__.py`, date CHANGELOG, refresh screenshots if UI changed.
2. PR → Codex pre-release review (mandatory, max 3 rounds, no open P0/P1) → CI green → merge.
3. Run this checklist on the merged commit (clean-venv install of the built wheel and sdist, README commands).
4. `git tag -a vX.Y.Z -m "detdiff X.Y.Z"` on that commit and push the tag. The Release workflow re-runs the CI
   matrix, builds, and pauses at the `pypi` environment.
5. Tell the owner (Traditional Chinese) with the direct run link: *Review deployments → pypi → Approve and deploy*.
   The agent never approves deployments.
6. After publish: verify `pip install detdiff==X.Y.Z && detdiff demo` in a clean venv; create the GitHub release
   from the `dist` artifact of the **same run that published** (so hashes match PyPI) with SHA256SUMS; update STATE.md.
A failed or rejected publish is never retried blindly: diagnose, record in STATE.md, ask the owner if it is auth.

## PyPI Trusted Publishing (owner, one time; PyPI account required)
Done 2026-12-13 (`PYPI_PUBLISH=true`). Publishing is skipped whenever the repository variable `PYPI_PUBLISH` is not `true`; until then a `v*` tag runs CI + build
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
