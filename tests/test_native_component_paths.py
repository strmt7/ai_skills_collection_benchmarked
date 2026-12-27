"""Portable metadata from native component control runs."""

import json
import runpy
import shutil
from pathlib import Path

import pytest

METHOD = Path(__file__).resolve().parents[1] / "benchmarks/component-controls/native-testing"


def test_recorded_command_keeps_arguments_without_host_paths(tmp_path):
    record = runpy.run_path(str(METHOD / "run_native.py"))["recorded_command"]
    compiler = tmp_path / "compiler" / "clang++.exe"
    workspace = tmp_path / "scratch"
    program = workspace / "dictionary-loader.exe"
    assert record([str(compiler), "--version"], compiler, workspace) == ["<compiler>", "--version"]
    args = [str(program), "-runs=1", "-dict=portable.dict"]
    assert record(args, compiler, workspace) == ["<workspace>/dictionary-loader.exe", *args[1:]]
    assert args[0] == str(program)
    with pytest.raises(ValueError, match="Unexpected native executable"):
        record([str(tmp_path / program.name)], compiler, workspace)


def test_published_commands_reject_host_executables(tmp_path):
    directory = shutil.copytree(METHOD, tmp_path / "benchmarks/component-controls/native-testing")
    (tmp_path / "tools").mkdir()
    shutil.copyfile(METHOD.parents[2] / "tools/_windows_owned_python.py", tmp_path / "tools/_windows_owned_python.py")
    check = runpy.run_path(str(directory / "run_native.py"))["check"]
    assert check() == 0
    data = json.loads((directory / "result.json").read_bytes())
    data["controls"][0]["arguments"][0] = str(tmp_path / "clang++.exe")
    (directory / "result.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="portable executable"):
        check()
