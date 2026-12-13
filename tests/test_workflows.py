"""Structural checks for GitHub Actions workflows (actionlint is run in CI)."""

import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[1]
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
        assert job["runs-on"]
        assert job["steps"]


def test_release_runs_only_on_version_tags() -> None:
    wf = _load("release.yml")
    assert wf["on"] == {"push": {"tags": ["v*"]}}
    assert wf["permissions"] == {"contents": "read"}


def test_release_uses_trusted_publishing_without_tokens() -> None:
    text = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
    assert "secrets." not in text and "password" not in text
    publish = _load("release.yml")["jobs"]["publish"]
    assert publish["permissions"] == {"id-token": "write"}
    assert publish["needs"] == "build"
    assert any(str(s.get("uses", "")).startswith("pypa/gh-action-pypi-publish@") for s in publish["steps"])


def test_release_tag_check_reads_real_version() -> None:
    init = (ROOT / "src" / "visiondiff" / "__init__.py").read_text(encoding="utf-8")
    assert re.search(r'__version__ = "([^"]+)"', init)
