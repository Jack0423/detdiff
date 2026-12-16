"""Checks for what a newcomer sees first: the public demo page and the README's CI example."""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from detdiff.cli import main
from detdiff.demo import build as build_demo

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_demo_page.py"


@pytest.mark.skipif(not SCRIPT.is_file(), reason="scripts are not shipped in the sdist")
def test_demo_page_links_to_repo_and_keeps_report(tmp_path):
    spec = importlib.util.spec_from_file_location("build_demo_page", SCRIPT)
    page = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(page)
    assert main(["demo", "--out", str(tmp_path)]) == 0
    report = (tmp_path / "report.html").read_text(encoding="utf-8")
    html = page.build(report)
    assert 'href="https://github.com/Jack0423/detdiff"' in html
    assert html.count("<title>") == 1 and '<meta name="description"' in html
    data = '<script id="vd-data"'
    assert html.split(data)[1] == report.split(data)[1]  # results and script untouched
    assert "github.com" not in report  # users' own reports get no banner
    with pytest.raises(ValueError, match="exactly one"):
        page.build(report.replace("<body>", "<main>"))


@pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="the example targets ubuntu runners")
@pytest.mark.parametrize("missing_input", [False, True])
def test_readme_actions_example_runs(tmp_path, missing_input):
    yaml = pytest.importorskip("yaml")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    steps = yaml.safe_load(readme.split("```yaml\n")[1].split("```")[0])
    install, compare, summary = steps
    assert install["run"] == "pip install detdiff"
    assert summary["if"] == "always()"
    paths = build_demo(tmp_path / "d")
    for key, name in (("gt", "annotations"), ("baseline", "preds_released"), ("candidate", "preds_new")):
        shutil.copy(paths[key], tmp_path / f"{name}.json")
    if missing_input:
        (tmp_path / "preds_new.json").unlink()
    out = tmp_path / "summary.md"
    env = {**os.environ, "GITHUB_STEP_SUMMARY": str(out)}
    command = compare["run"].replace("detdiff compare", f'"{sys.executable}" -m detdiff compare', 1)
    run = ["bash", "-e", "-c"]
    code = subprocess.run([*run, command], cwd=tmp_path, env=env, capture_output=True).returncode
    assert code == (2 if missing_input else 1)
    subprocess.run([*run, summary["run"]], cwd=tmp_path, env=env, check=True)
    assert out.exists() != missing_input
    if not missing_input:
        assert "diamond" in out.read_text(encoding="utf-8")
