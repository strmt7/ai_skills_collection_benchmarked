"""Synthetic first-turn requests with independently generated session identifiers."""

import json
from uuid import uuid4

from qualify_trial_context import MODEL, REASONING_EFFORT


def message(prompt):
    session, turn = str(uuid4()), str(uuid4())
    ids = dict(turn_id=turn, root_turn_id=turn, thread_id=session, session_id=session)
    details = dict(
        **ids,
        installation_id="fixture",
        context_window_id=str(uuid4()),
        window_number=0,
        window_id=session + ":0",
        turn_started_at_unix_ms=12345,
        model=MODEL,
        reasoning_effort=REASONING_EFFORT,
    )
    meta = {
        **ids,
        "x-codex-turn-metadata": json.dumps(details),
        "x-codex-window-id": session + ":0",
        "x-codex-installation-id": "fixture",
    }
    return dict(
        model=MODEL,
        reasoning={"effort": REASONING_EFFORT},
        client_metadata=meta,
        instructions="unchanged",
        tools=[],
        prompt_cache_key=session,
        input=[{"role": "user", "content": [{"type": "input_text", "text": prompt}]}],
    )
