from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest
import setup_crawl4ai_linux as setup

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux profile ownership and lock")
IDENTITY = "a" * 64


@pytest.fixture
def active_profile(tmp_path, monkeypatch):
    base = tmp_path / "owned"
    base.mkdir()
    setup.admit_owner(base, setup.ROOT, setup.PURPOSE)
    home = base / "profile-111111111111"
    home.mkdir()
    pointer = base / "active.json"
    pointer.write_bytes(
        json.dumps(
            {"schema_version": 1, "identity": IDENTITY, "profile": home.name, "profile_home": str(home)}
        ).encode()
    )
    monkeypatch.setattr(setup.owned, "input_identity", lambda *args: IDENTITY)
    monkeypatch.setattr(setup.wheel, "linux_profile", lambda *args: ({}, b""))
    monkeypatch.setattr(setup.platform, "machine", lambda: "x86_64")
    return base, home, pointer


def test_existing_profile_reuses_verified_runtime_without_install_inputs(active_profile, monkeypatch):
    base, home, pointer = active_profile
    before = pointer.read_bytes()
    monkeypatch.setattr(setup.Crawler, "verify", lambda self, profile: {"ok": True, "home": str(profile)})
    monkeypatch.setattr(setup.Crawler, "install", lambda *args: pytest.fail("A valid profile must be reused"))
    result = setup.execute(argparse.Namespace(home=base, operation="setup"))
    assert result["ok"] and not result["installed"] and result["home"] == str(home)
    assert pointer.read_bytes() == before


def test_recovery_keeps_active_pointer_until_the_replacement_browser_launches(active_profile, monkeypatch):
    base, old, pointer = active_profile
    before = pointer.read_bytes()
    new = base / "profile-222222222222"

    def verify(self, profile: Path, *, prefix: str = "verify"):
        if profile == old:
            raise ValueError("unqualified browser payload")
        return {"ok": True, "home": str(profile)}

    def install(*args):
        new.mkdir(exist_ok=True)
        return new

    def unavailable(*args):
        raise ValueError("native browser unavailable")

    args = argparse.Namespace(home=base, operation="setup")
    monkeypatch.setattr(setup.Crawler, "verify", verify)
    monkeypatch.setattr(setup.Crawler, "install", install)
    monkeypatch.setattr(setup.Crawler, "probe_browser", unavailable)
    with pytest.raises(ValueError, match="native browser unavailable"):
        setup.execute(args)
    assert pointer.read_bytes() == before and old.is_dir()
    assert [path.read_bytes() for path in base.glob("operations/*/rejected-active.native")] == [before]
    monkeypatch.setattr(setup.Crawler, "probe_browser", lambda *args: {"automation_disclosed": True})
    result = setup.execute(args)
    assert result["installed"] and result["recovered_previous_profile"] and old.is_dir()
    assert json.loads(pointer.read_bytes())["profile_home"] == str(new)


def test_active_profile_at_a_different_path_requires_recreation(active_profile, monkeypatch):
    base, _, pointer = active_profile
    value = json.loads(pointer.read_bytes())
    value["profile_home"] = str(base / "previous" / value["profile"])
    pointer.write_text(json.dumps(value), encoding="utf-8")
    monkeypatch.setattr(setup.Crawler, "verify", lambda *args: pytest.fail("A moved runtime must not launch"))
    with pytest.raises(ValueError, match="new location"):
        setup.execute(argparse.Namespace(home=base, operation="check"))


def test_changed_inputs_during_live_launch_cannot_activate_a_profile(active_profile, monkeypatch):
    base, _, pointer = active_profile
    before = pointer.read_bytes()
    new = base / "profile-222222222222"

    def verify(self, profile: Path, *, prefix: str = "verify"):
        if prefix == "verify":
            raise ValueError("unqualified browser payload")
        return {"ok": True, "home": str(profile)}

    def launch(*args):
        monkeypatch.setattr(setup.owned, "input_identity", lambda *args: "b" * 64)
        return {"automation_disclosed": True}

    monkeypatch.setattr(setup.Crawler, "verify", verify)
    monkeypatch.setattr(setup.Crawler, "install", lambda *args: new)
    monkeypatch.setattr(setup.Crawler, "probe_browser", launch)
    with pytest.raises(ValueError, match="inputs changed"):
        setup.execute(argparse.Namespace(home=base, operation="setup"))
    assert pointer.read_bytes() == before
