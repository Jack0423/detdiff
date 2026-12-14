"""Structural checks for GitHub Actions workflows (actionlint is run in CI)."""

import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(
    not (ROOT / ".github" / "workflows").is_dir(), reason="workflows are not shipped in the sdist"
)
WORKFLOWS = ROOT / ".github" / "workflows"


def _load(name: str) -> dict:
    data = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    # PyYAML (YAML 1.1) parses the bare key `on` as boolean True.
    data["on"] = data.pop(True, data.get("on"))
    return data


@pytest.mark.parametrize("name", sorted(p.name for p in WORKFLOWS.glob("*.yml")))
def test_workflow_parses_and_jobs_have_steps(name: str) -> None:
    wf = _load(name)
    assert wf["jobs"]
    for job in wf["jobs"].values():
        if "uses" in job:  # reusable-workflow job
            assert str(job["uses"]).startswith("./.github/workflows/")
            continue
        assert job["runs-on"]
        assert job["steps"]


@pytest.mark.parametrize("name", sorted(p.name for p in WORKFLOWS.glob("*.yml")))
def test_third_party_actions_pinned_to_full_sha(name: str) -> None:
    for job in _load(name)["jobs"].values():
        for step in job.get("steps", []):
            uses = step.get("uses")
            if uses and not uses.startswith("./"):
                assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", uses), uses


def test_release_runs_only_on_version_tags() -> None:
    wf = _load("release.yml")
    assert wf["on"]["push"] == {"tags": ["v*"]}
    assert set(wf["on"]) == {"push", "workflow_dispatch"}
    assert wf["permissions"] == {"contents": "read"}


def test_release_uses_trusted_publishing_without_tokens() -> None:
    text = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
    assert "secrets." not in text and "password" not in text
    publish = _load("release.yml")["jobs"]["publish"]
    assert publish["permissions"] == {"id-token": "write"}
    assert publish["needs"] == "build"
    wf = _load("release.yml")
    assert wf["jobs"]["build"]["needs"] == "ci"
    assert wf["jobs"]["ci"]["uses"] == "./.github/workflows/ci.yml"
    assert "workflow_call" in _load("ci.yml")["on"]
    assert any(str(s.get("uses", "")).startswith("pypa/gh-action-pypi-publish@") for s in publish["steps"])


def test_release_tag_check_reads_real_version() -> None:
    init = (ROOT / "src" / "detdiff" / "__init__.py").read_text(encoding="utf-8")
    assert re.search(r'__version__ = "([^"]+)"', init)


def test_publish_is_opt_in_via_repository_variable() -> None:
    publish = _load("release.yml")["jobs"]["publish"]
    assert "vars.PYPI_PUBLISH == 'true'" in publish["if"]
    assert "refs/tags/v" in publish["if"]
    assert "refs/tags/v" in _load("release.yml")["jobs"]["ci"]["if"]
