"""Exercise the discovery flag with the same anonymous profile and fixtures."""

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path


def require(value):
    if not value:
        raise ValueError("Anonymous discovery or cleanup changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("qualification", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo.resolve(strict=True) / "tools"))
    import _trial_rpc as rpc
    import qualify_skill_inventory as inv

    base = args.qualification.resolve(strict=True)
    require(inv.check(base)["ok"])
    record = base / "qualification.json"
    initial = inv.digest(record)
    admission = inv.strict_json(record.read_bytes())
    cli, python, git = (Path(admission[key]).resolve(strict=True) for key in ("cli", "python", "git"))
    rows = []
    with tempfile.TemporaryDirectory(prefix="inventory-check-") as raw:
        scratch = Path(raw).resolve(strict=True)
        workspace = scratch / "Fixture Ω"
        workspace.mkdir()
        inv.initialize_fixture(git, workspace, scratch / "git")
        context = inv.create_context(
            scratch / "ctrl", workspace, cli, python, tuple(dict.fromkeys((cli.parent, python.parent)))
        )
        (context.home / "sqlite").mkdir()
        roots = inv.skill_roots(context)
        for root in roots:
            root.mkdir(exist_ok=True)
            if root.name in {".agents", ".codex"}:
                (root / "skills").mkdir(exist_ok=True)

        def observe(phase, enabled, names=()):
            flags = rpc.options(context, inv.MODEL, inv.REASONING_EFFORT)
            setting = "features.skip_host_skill_discovery="
            require([v for v in flags if v.startswith(setting)] == [setting + "true"])
            flags[flags.index(setting + "true")] = setting + str(enabled).lower()
            method = {"id": 2, "method": "skills/list", "params": {"cwds": [str(workspace)], "forceReload": True}}
            with tempfile.TemporaryDirectory(dir=scratch) as out:
                reply = rpc._exchange(
                    context, Path(out) / "rpc", [*flags, *rpc.skill_control_options(context, names)], 5, method
                )
                sample = inv.inventory(reply, workspace, roots=roots)
            rows.append(
                dict(
                    phase=phase,
                    skip=enabled,
                    outside=sample.outside_counts(),
                    owned=len(sample.owned),
                    enabled=sample.enabled,
                    outside_enabled=len(sample.outside_enabled),
                )
            )
            return sample

        original = inv.discover(context, scratch)
        require(not original.owned and not set(original.names).intersection({inv.USER, inv.PROJECT, inv.PROJECT_LAYER}))
        for flag in (True, False):
            require(observe("initial", flag) == original)
        frozen, files = inv.install_fixtures(context, scratch, original)
        for flag in (False, True):
            require(observe("fixtures", flag) == frozen)
        for flag in (True, False):
            frozen.require_disabled(observe("disabled", flag, frozen.names))
        for path in files:
            path.unlink()
            path.parent.rmdir()
        for flag in (False, True):
            require(observe("restored", flag) == original)
    require(not scratch.exists() and inv.digest(record) == initial and inv.check(base)["ok"])
    print(
        json.dumps(
            dict(
                context_sha256=initial,
                cli_sha256=admission["cli_sha256"],
                probe_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                comparisons=rows,
                model_inferences=0,
                complete_trial_boundary_qualified=False,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
