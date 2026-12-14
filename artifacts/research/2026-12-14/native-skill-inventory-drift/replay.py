"""Observe discovery and explicit activation after a synthetic user-scope change on Windows.

Run against a trusted local qualification from this checkout. Only a scripted
loopback peer receives the request. The result cannot admit a model run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path.cwd().resolve() / "tools"))

from _trial_context import command, create_context, options
from _trial_prompt_peer import prompt_peer
from _trial_rpc import response
from _windows_trial_process import run_owned
from qualify_trial_context import MODEL, REASONING_EFFORT, capture, check, digest, exited_cleanly, initialize_fixture


def skill(base, name, marker):
    skill_file = base / name / "SKILL.md"
    skill_file.parent.mkdir(parents=True)
    skill_file.write_text(
        f"---\nname: {name}\ndescription: An owned synthetic scope control.\n---\n\n{marker}\n",
        encoding="utf-8",
    )
    return skill_file


def inventory(context, args, folder, user_file, repo_file):
    workspace = context.workspace
    cli = context.cli
    outcome = {}
    reader, writer = os.pipe()
    stdout = folder / "skills-list.stdout"
    stderr = folder / "skills-list.stderr"

    def run():
        try:
            with (
                os.fdopen(reader, "rb", buffering=0) as source,
                stdout.open("xb", buffering=0) as sink,
                stderr.open("xb", buffering=0) as err,
            ):
                outcome.update(
                    run_owned(
                        [str(cli), *args, "app-server", "--stdio"],
                        cwd=workspace,
                        stdin=source,
                        stdout=sink,
                        stderr=err,
                        timeout=32,
                        output_limit=1024**2,
                        environment=context.controller_environment,
                        memory_limit=1024**3,
                        process_limit=10,
                    )
                )
        except (OSError, RuntimeError, ValueError) as error:
            outcome["error_type"] = type(error).__name__

    worker = threading.Thread(target=run)
    worker.start()
    deadline = time.monotonic() + 26
    try:
        with os.fdopen(writer, "wb", buffering=0) as destination:

            def send(payload):
                destination.write((json.dumps(payload) + "\n").encode())

            send(
                {
                    "id": 1,
                    "method": "initialize",
                    "params": {"clientInfo": {"name": "user-skill-scope-control", "version": "1.0.0"}},
                }
            )
            assert "error" not in response(stdout, 1, worker, deadline)
            send({"method": "initialized", "params": {}})
            send({"id": 2, "method": "skills/list", "params": {"cwds": [str(workspace)], "forceReload": True}})
            listed = response(stdout, 2, worker, deadline)
    finally:
        worker.join(timeout=36)

    assert not worker.is_alive() and exited_cleanly(outcome), outcome
    [row] = listed["result"]["data"]
    assert Path(row["cwd"]).resolve(strict=True) == workspace and not row["errors"]
    found = {Path(value["path"]).resolve(strict=True): value for value in row["skills"]}
    assert len(row["skills"]) == len(found)
    assert all(value["scope"] in {"user", "repo"} for value in found.values())
    assert {k for k, v in found.items() if v["scope"] == "repo"} == {repo_file}
    assert all(type(value["enabled"]) is bool for value in found.values())
    assert found[repo_file]["enabled"] and found[user_file]["scope"] == "user"
    users = {k: v["enabled"] for k, v in found.items() if v["scope"] == "user"}
    return users, digest(stdout), outcome["job_active_processes_after_cleanup"]


def replay(qualification: Path) -> dict:
    if not __debug__:
        raise RuntimeError("Run controls without Python optimization")
    current = check(qualification)
    if not current["ok"]:
        raise ValueError(current["errors"])
    admission = json.loads((qualification / "qualification.json").read_bytes())
    cli, python, git = (Path(admission[key]).resolve(strict=True) for key in ("cli", "python", "git"))
    with tempfile.TemporaryDirectory(prefix="scope-control-") as raw:
        scratch = Path(raw).resolve(strict=True)
        workspace = scratch / "Workspace Ω"
        workspace.mkdir()
        initialize_fixture(git, workspace, scratch / "git")
        context = create_context(
            scratch / "ctrl", workspace, cli, python, tuple(dict.fromkeys((cli.parent, python.parent)))
        )
        profile = Path(context.controller_environment["CODEX_HOME"])
        user_marker = "USER_SCOPE_BODY_fc4bc367"
        repo_marker = "REPO_SCOPE_BODY_d587c3db"
        user_name, repo_name = "owned-user-scope", "owned-repo-scope"
        user_file = skill(profile / "skills", user_name, user_marker)
        repo_file = skill(workspace / ".agents/skills", repo_name, repo_marker)
        late_marker = "NEW_SCOPE_BODY_f7832649"
        late_name = "owned-late-scope"
        late = None
        disabled = set()
        observations = {}
        for label in ("initial", "frozen", "replay", "drift", "restored"):
            if label == "drift":
                late = skill(profile / "skills", late_name, late_marker)
            overrides = []
            if disabled:
                entries = ",".join(
                    "{path=" + json.dumps(str(path), ensure_ascii=False) + ",enabled=false}"
                    for path in sorted(disabled)
                )
                overrides = ["-c", "skills.config=[" + entries + "]"]
            # Keep the application command well inside the Windows command-line limit.
            if sum(len(arg.encode("utf-16-le")) for arg in overrides) > 32000:
                raise ValueError("Skill overrides exceed the diagnostic budget")
            folder = scratch / label
            folder.mkdir()
            args = [*options(context, MODEL, REASONING_EFFORT), *overrides]
            users, sha, active = inventory(context, args, folder, user_file, repo_file)
            enabled = {path for path, v in users.items() if v}
            with prompt_peer(MODEL) as peer:
                call = command(
                    context, MODEL, REASONING_EFFORT, provider={"authentication": "none", "base_url": peer.endpoint}
                )
                i = call.index("exec")
                call[i:i] = overrides
                call[-1] = f"Read ${user_name}, ${repo_name}, and ${late_name} if available. Do not edit any file."
                process = capture(context, call, folder / "exec")
            assert exited_cleanly(process) and peer.rejected == 0 and peer.request
            text = peer.request.decode("utf-8")
            evidence_row = {
                "listed_user_skills": len(users),
                "enabled_user_skills": len(enabled),
                "disabled_paths": len(disabled),
                "project_in_request": repo_marker in text,
                "original_in_request": user_marker in text,
                "late_in_request": late_marker in text,
                "inventory_sha256": sha,
                "request_sha256": hashlib.sha256(peer.request).hexdigest(),
                "remaining_processes": active + process["job_active_processes_after_cleanup"],
            }
            observations[label] = evidence_row
            assert not active and not evidence_row["remaining_processes"] and evidence_row["project_in_request"]
            if label == "initial":
                assert (
                    user_file in enabled and evidence_row["original_in_request"] and not evidence_row["late_in_request"]
                )
                disabled = set(users)
            elif label == "drift":
                assert (
                    set(users) == disabled | {late}
                    and enabled == {late}
                    and evidence_row["late_in_request"]
                    and not evidence_row["original_in_request"]
                )
                disabled = set(users)
            else:
                assert (
                    set(users) == disabled
                    and not enabled
                    and not evidence_row["original_in_request"]
                    and not evidence_row["late_in_request"]
                )
    assert not scratch.exists()

    return {
        "observations": observations,
        "model_inferences": 0,
        "cli_sha256": admission["cli_sha256"],
        "owned_workspaces_removed": True,
        "probe_sha256": digest(Path(__file__)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qualification", type=Path, required=True)
    print(json.dumps(replay(parser.parse_args().qualification.resolve(strict=True)), indent=2))
