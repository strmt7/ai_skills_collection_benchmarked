from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import report_workflow_contracts as contracts


def write_workflow(root: Path, source: str) -> Path:
    path = root / ".github/workflows/sample.yml"
    path.parent.mkdir(parents=True)
    path.write_text(source, encoding="utf-8")
    return path


def test_reports_declared_runtime_and_artifact_contracts(tmp_path: Path) -> None:
    source = """\
name: Sample
on:
  push:
    paths: ['src/**', '!src/deprecated/**']
  schedule:
    - cron: '21 2 * * 1'
permissions:
  contents: read
concurrency:
  group: example
  cancel-in-progress: true
defaults:
  run:
    shell: bash
jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    strategy:
      matrix:
        python: ['3.11', '3.13']
    steps:
      - uses: actions/setup-python@immutable
        with:
          python-version: ${{ matrix.python }}
          unreported-option: fixture value
      - name: Run checks
        shell: bash
        working-directory: project
        env:
          CATALOG_FIXTURE: unreported fixture value
        run: python -m pytest
      - uses: pnpm/setup@immutable
        with:
          version: 12.16.1
          runtime: node@26.13.0
          install: false
      - id: upload
        uses: actions/upload-artifact@immutable
        with:
          name: package
          path: pkg/*.zip
          retention-days: 7
  consume:
    needs: build
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/download-artifact@immutable
        with:
          name: package
          path: downloaded
  reusable:
    uses: example/published/.github/workflows/run.yml@immutable
    with:
      target: one
"""
    p = write_workflow(tmp_path, source)
    result = contracts.report(tmp_path)
    assert result["schema_version"] == 1
    [workflow] = result["workflows"].values()
    assert workflow["sha256"] == hashlib.sha256(p.read_text(encoding="utf-8").encode()).hexdigest()
    assert workflow["permissions"] == {"contents": "read"}
    assert workflow["on"]["push"]["paths"] == ["src/**", "!src/deprecated/**"]
    assert workflow["on"]["schedule"] == [{"cron": "21 2 * * 1"}]
    assert workflow["concurrency"]["cancel-in-progress"] is True
    assert workflow["defaults"] == {"run": {"shell": "bash"}}
    build = workflow["jobs"]["build"]
    assert build["strategy"]["matrix"]["python"] == ["3.11", "3.13"]
    assert "permissions" not in build
    setup, inline, pnpm, upload = build["steps"]
    assert setup["runtime_inputs"] == {"python-version": "${{ matrix.python }}"}
    assert inline["run_sha256"] == hashlib.sha256(b"python -m pytest").hexdigest()
    assert inline["working-directory"] == "project"
    assert "env" not in inline and "run" not in inline
    assert pnpm["runtime_inputs"] == {"version": "12.16.1", "runtime": "node@26.13.0", "install": False}
    assert upload["id"] == "upload" and upload["artifact_inputs"] == {
        "name": "package",
        "path": "pkg/*.zip",
        "retention-days": 7,
    }
    consumer = workflow["jobs"]["consume"]
    assert consumer["needs"] == "build" and consumer["permissions"]["id-token"] == "write"
    assert consumer["steps"][0]["artifact_inputs"] == {"name": "package", "path": "downloaded"}
    assert workflow["jobs"]["reusable"]["input_names"] == ["target"]


@pytest.mark.parametrize(
    "declaration", ["on: workflow_dispatch", "'on': [workflow_dispatch]", "on: {workflow_dispatch:}"]
)
def test_normalizes_event_forms(tmp_path: Path, declaration: str) -> None:
    write_workflow(tmp_path, declaration + "\njobs: {}\n")
    [workflow] = contracts.report(tmp_path)["workflows"].values()
    assert workflow["on"] == {"workflow_dispatch": {}}


def test_reports_empty_checkout_as_an_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert contracts.main(["--root", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {"errors": ["No GitHub workflow definitions found"]}


def test_selects_one_workflow_in_the_existing_report_format(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    selected = write_workflow(tmp_path, "name: Sample\non: workflow_dispatch\njobs: {}\n")
    selected.with_name("other.yaml").write_text("name: Other\non: push\njobs: {}\n", encoding="utf-8")
    relative = selected.relative_to(tmp_path).as_posix()
    inventory = contracts.report(tmp_path)
    assert len(inventory["workflows"]) == 2
    assert contracts.main(["--root", str(tmp_path), "--workflow", relative]) == 0
    output = capsys.readouterr()
    assert output.err == ""
    assert json.loads(output.out) == {
        "schema_version": inventory["schema_version"],
        "workflows": {relative: inventory["workflows"][relative]},
    }


def test_rejects_unknown_workflow_path(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_workflow(tmp_path, "on: push\njobs: {}\n")
    unknown = ".github/workflows/missing.yml"
    assert contracts.main(["--root", str(tmp_path), "--workflow", unknown]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {"errors": [f"Unknown workflow path: {unknown}"]}
