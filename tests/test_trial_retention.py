"""Check accidental staging against the actual repository ignore rules."""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("relative", "ignored"),
    [
        ("artifacts/agent-trials/new/repetition-1/default/transcript.jsonl", True),
        ("artifacts/agent-trials/new/repetition-20/improved/submission/tool.py", True),
        ("artifacts/agent-trials/new/repetition-2/karpathy/launch.json", True),
        ("artifacts/agent-trials/new-report/summary.json", False),
        ("benchmarks/agent-effectiveness/development/protocol-v2.json", False),
    ],
)
def test_trial_staging_boundary(tmp_path: Path, relative: str, ignored: bool) -> None:
    subprocess.run(["git", "init", "--quiet", "--template=", "."], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
    result = subprocess.run(
        ["git", "-c", "core.excludesFile=", "check-ignore", "--no-index", "--quiet", "--", relative],
        cwd=tmp_path,
        check=False,
    )
    assert result.returncode == (0 if ignored else 1)
