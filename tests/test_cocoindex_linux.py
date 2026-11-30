"""Exercise the Linux wheel and lock transformations without downloads."""

from __future__ import annotations

import hashlib
import io
import zipfile

import pytest
from verify_cocoindex_linux import canonical_wheel, linux_requirements


def sample_wheel(creator: int, contents: bytes = b"provider fixture") -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        member = zipfile.ZipInfo("provider.py")
        member.create_system = creator
        archive.writestr(member, contents)
    return output.getvalue()


def test_wheel_normalizes_creator_metadata_only() -> None:
    canonical = sample_wheel(0)
    expected = hashlib.sha256(canonical).hexdigest()
    assert canonical_wheel(canonical, expected) == canonical
    assert canonical_wheel(sample_wheel(3), expected) == canonical
    with pytest.raises(ValueError, match="differs from the pinned wheel"):
        canonical_wheel(sample_wheel(3, b"changed fixture"), expected)


def test_lock_changes_only_torch_requirement() -> None:
    torch = {"version": "2.15.0+cpu", "url": "https://example.invalid/torch.whl", "sha256": "c" * 64}
    original = (
        b"numpy==2.5.4 --hash=fixture\ntorch==2.15.0 \\\n    --hash=sha256:a \\\n    --hash=sha256:b\ntqdm==4.70.1\n"
    )
    expected = (
        f"numpy==2.5.4 --hash=fixture\ntorch @ https://example.invalid/torch.whl#sha256={torch['sha256']} "
        f"--hash=sha256:{torch['sha256']}\ntqdm==4.70.1\n"
    ).encode("ascii")
    assert linux_requirements(original, torch) == expected
    with pytest.raises(ValueError, match="Expected one torch requirement"):
        linux_requirements(original + original, torch)
