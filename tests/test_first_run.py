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
    set_title = "document.title = D.title;\n"
    assert set_title in report and set_title not in html  # the page keeps its own title at runtime
    assert html.split(data)[1] == report.split(data)[1].replace(set_title, "")  # results and the rest untouched
    assert "github.com" not in report  # users' own reports get no banner
    with pytest.raises(ValueError, match="exactly one"):
        page.build(report.replace("<body>", "<main>"))


@pytest.mark.skipif(
    sys.platform == "win32" or not shutil.which("bash"), reason="the example targets Linux/macOS runners"
)
@pytest.mark.parametrize("missing_input", [False, True])
def test_readme_actions_example_runs(tmp_path, missing_input):
    yaml = pytest.importorskip("yaml")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    steps = yaml.safe_load(readme.split("```yaml\n")[1].split("```")[0])
    install, compare, summary, upload = steps
    assert install["run"] == "pip install detdiff"
    assert summary["if"] == upload["if"] == "always()"
    assert upload["uses"] == "actions/upload-artifact@v4"
    assert upload["with"]["path"] == "${{ runner.temp }}/detdiff.html"
    paths = build_demo(tmp_path / "d")
    for key, name in (("gt", "annotations"), ("baseline", "preds_released"), ("candidate", "preds_new")):
        shutil.copy(paths[key], tmp_path / f"{name}.json")
    if missing_input:
        (tmp_path / "preds_new.json").unlink()
    out = tmp_path / "summary.md"
    runner_temp = tmp_path / "runner temp"  # GitHub empties this directory for every job
    runner_temp.mkdir()
    (tmp_path / "detdiff.md").write_text("stale summary from an earlier run", encoding="utf-8")
    env = {**os.environ, "GITHUB_STEP_SUMMARY": str(out), "RUNNER_TEMP": str(runner_temp)}
    command = compare["run"].replace("detdiff compare", f'"{sys.executable}" -m detdiff compare', 1)
    run = ["bash", "-e", "-c"]
    code = subprocess.run([*run, command], cwd=tmp_path, env=env, capture_output=True).returncode
    assert code == (2 if missing_input else 1)
    subprocess.run([*run, summary["run"]], cwd=tmp_path, env=env, check=True)
    assert out.exists() != missing_input
    assert (runner_temp / "detdiff.html").exists() != missing_input
    if not missing_input:
        assert "diamond" in out.read_text(encoding="utf-8")
