"""Exercise the portable llms.txt command from a separate document directory."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

FORMATTER = Path(__file__).resolve().parents[1] / "included/improved/skills/wiki-llms-index/scripts/render_llms_txt.py"


def run_formatter(directory: Path, manifest: bytes, *options: str) -> subprocess.CompletedProcess[bytes]:
    """Run the standalone formatter with one local manifest.

    Parameters
    ----------
    directory : Path
        Directory containing the local documentation routes.
    manifest : bytes
        Exact manifest input written beside the planned index.
    options : str
        Additional formatter command arguments.

    Returns
    -------
    subprocess.CompletedProcess[bytes]
        Exit status and untouched stdout and stderr bytes.
    """
    input_path = directory / "index.json"
    input_path.write_bytes(manifest)
    return subprocess.run(
        [sys.executable, "-I", "-B", str(FORMATTER), str(input_path), *options],
        cwd=directory,
        capture_output=True,
        check=False,
        timeout=15,
    )


def test_minimal_title(tmp_path: Path) -> None:
    result = run_formatter(tmp_path, b'{"title":"Project"}')
    assert result.returncode == 0
    assert result.stdout == b"# Project\n"
    assert result.stderr == b""


def test_literal_heading_and_link_destination(tmp_path: Path) -> None:
    manifest = {
        "title": "Project",
        "details": ["# Literal heading"],
        "sections": [
            {
                "title": "Optional",
                "links": [{"label": "Reference [1]", "url": "https://example.invalid/?p=a&amp;z=b"}],
            },
        ],
    }
    result = run_formatter(tmp_path, json.dumps(manifest).encode())
    assert result.returncode == 0
    assert result.stderr == b""
    assert result.stdout == (
        b"# Project\n\n\\# Literal heading\n\n## Optional\n\n"
        b"- [Reference \\[1\\]](<https://example.invalid/?p=a&amp;amp;z=b>)\n"
    )


def test_full_retains_source_content(tmp_path: Path) -> None:
    source = tmp_path / "guide (v1).md"
    source.write_bytes("---\r\ntitle: guide\r\n---\r\n# Example\r\nLine one\u2028line two\r\n".encode())
    manifest = {
        "title": "Project",
        "sections": [
            {
                "title": "Guide",
                "links": [
                    {"label": "Guide", "url": "./guide%20(v1).md", "source": source.name},
                ],
            }
        ],
    }
    result = run_formatter(tmp_path, json.dumps(manifest).encode(), "--full")
    assert result.returncode == 0
    assert result.stderr == b""
    assert (
        result.stdout
        == (
            '# Project\n\n## Guide\n\n<doc title="Guide" path="guide (v1).md">\n'
            "# Example\nLine one\u2028line two\n</doc>\n"
        ).encode()
    )


@pytest.mark.parametrize(
    ("manifest", "diagnostic"),
    [
        (b'{"title":"One","title":"Two"}', b"Duplicate manifest field"),
        (
            b'{"title":"One","sections":[{"title":"Guide","links":[{"label":"Guide","url":"missing.md"}]}]}',
            b"Local documentation path does not exist",
        ),
    ],
)
def test_invalid_input_emits_no_index(tmp_path: Path, manifest: bytes, diagnostic: bytes) -> None:
    result = run_formatter(tmp_path, manifest)
    assert result.returncode == 1
    assert result.stdout == b""
    assert diagnostic in result.stderr
