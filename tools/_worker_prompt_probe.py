"""Exercise the CLI against a local scripted peer in the disposable worker only."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from _trial_prompt_peer import prompt_peer

MODEL = "gpt-6.2-sol"


def client_settings(options: tuple[str, ...], endpoint: str) -> list[str]:
    return [
        *options,
        f'model="{MODEL}"',
        'approval_policy="never"',
        "features.multi_agent_v2.enabled=false",
        "features.multi_agent_v2.disable_native_tools=true",
        "tools.experimental_request_user_input.enabled=false",
        'model_provider="trial_provider"',
        'model_providers.trial_provider.name="Frozen trial provider"',
        'model_providers.trial_provider.wire_api="responses"',
        "model_providers.trial_provider.requires_openai_auth=false",
        "model_providers.trial_provider.request_max_retries=0",
        "model_providers.trial_provider.stream_max_retries=0",
        "model_providers.trial_provider.supports_websockets=false",
        f'model_providers.trial_provider.base_url="{endpoint}"',
    ]


def exercise(
    inputs: Path, project: Path, environment: dict[str, str], options: tuple[str, ...], skill: str, *, clean: bool
) -> None:
    """Reuse the empty project left after discovery. Never open a signed-in profile."""
    prompt = f"Use ${skill} to review the request. Do not edit."

    def capture(phase: str, *, documents: bool = False, disabled: bool = False, neutral: bool = False) -> None:
        with prompt_peer(MODEL) as peer:
            settings = [
                *client_settings(options, peer.endpoint),
                f"project_doc_max_bytes={65536 if documents else 0}",
            ]
            if neutral:
                settings[settings.index("skills.include_instructions=false")] = "skills.include_instructions=true"
            if disabled:
                settings.append("skills.config=[{name=" + json.dumps(skill) + ",enabled=false}]")
            args = [arg for option in settings for arg in ("-c", option)]
            result = subprocess.run(
                [
                    str(inputs / "codex"),
                    *args,
                    "exec",
                    "--web-search",
                    "disabled",
                    "--effort",
                    "max",
                    "--ephemeral",
                    "--ignore-user-config",
                    "--skip-git-repo-check",
                    "--json",
                    "-C",
                    str(project),
                    "-",
                ],
                cwd=project,
                env=environment,
                input=(
                    "Review the project changes and explain what checks are needed before merging. Do not edit."
                    if neutral
                    else prompt
                ).encode(),
                stdout=subprocess.PIPE,
                timeout=18,
                check=True,
            )
        if peer.rejected or not peer.request:
            raise ValueError(f"Expected one scripted request during {phase}")
        print(json.dumps({"phase": phase, "raw": peer.request.decode(), "events": result.stdout.decode()}), flush=True)

    capture("empty")
    capture("replay")
    capture("neutral", neutral=True)
    if clean:
        return
    document = project / "AGENTS.md"
    with document.open("x", encoding="utf-8") as file:
        file.write("ISOLATED_DOCUMENT_73428")
    capture("hidden")
    capture("exposed", documents=True)
    document.unlink()
    shutil.copytree(inputs / "package", project, dirs_exist_ok=True)
    capture("installed", disabled=True)
    capture("active")
    capture("disabled", disabled=True)
    capture("visible", neutral=True)
    capture("documented", neutral=True, documents=True)
    capture("muted", neutral=True, disabled=True)
    shutil.rmtree(project)
    (project / ".git").mkdir(parents=True)
    capture("removed")
    capture("restored", neutral=True)
