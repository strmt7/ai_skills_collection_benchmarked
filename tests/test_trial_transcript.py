"""Contract tests for native trial evidence and its shared JSON decoder."""

import json
import math
import sys
from pathlib import Path

import pytest
from _trial_execution_evidence import failure_measurements
from _trial_transcript import parse_events, strict_json
from summarize_agent_trials import verify_transcript


@pytest.mark.parametrize("number", ["1e309", "-1.8e308", "1.7976931348623159e308", "NaN", "Infinity", "-Infinity"])
def test_nonfinite_values_cannot_enter_evidence_or_hide_in_a_final_event(number: str) -> None:
    raw = ('{"type":"item.completed","item":{"values":[0,' + number + "]}}").encode()
    for payload in (raw, raw.decode(), bytearray(raw)):
        with pytest.raises(ValueError, match="non-finite"):
            strict_json(payload)
    with pytest.raises(ValueError, match="invalid event on line 2"):
        parse_events(b'{"type":"turn.started"}\n' + raw, allow_truncated_final=True)


def test_native_numeric_types_and_float_boundaries_survive_decoding() -> None:
    number, maximum, subnormal, zero, flag = strict_json("[9007199254740993,1.7976931348623157e308,5e-324,-0.0,true]")
    assert type(number) is int and number == 2**53 + 1
    assert maximum == sys.float_info.max and subnormal == math.ulp(0.0)
    assert zero == 0 and math.copysign(1, zero) == -1
    assert flag is True


def test_repeated_keys_and_truncated_final_events_remain_distinct() -> None:
    first = b'{"type":"turn.started"}\n'
    assert parse_events(first + b'{"type":', allow_truncated_final=True) == [{"type": "turn.started"}]
    with pytest.raises(ValueError, match="invalid event on line 2"):
        parse_events(first + rb'{"type":"a","\u0074ype":"b"}', allow_truncated_final=True)


@pytest.mark.parametrize("ascii_only", [True, False])
def test_interruptions_at_every_byte_boundary_preserve_only_finished_events(ascii_only: bool) -> None:
    first = {"type": "item.completed", "item": {"type": "command_execution"}}
    last = {
        "type": "item.completed",
        "item": {"text": 'é, 雪, 🎨, "quoted", \\ and \n', "data": [True, False, None, -1.2e-15, 4e22, {}]},
    }
    prefix = json.dumps(first).encode() + b"\r\n"
    raw = json.dumps(last, ensure_ascii=ascii_only).encode()
    for stop in range(1, len(raw)):
        cut = prefix + raw[:stop]
        assert parse_events(cut, allow_truncated_final=True) == [first]
        with pytest.raises(ValueError):
            parse_events(cut)
        with pytest.raises(ValueError):
            parse_events(cut + b"\n", allow_truncated_final=True)
    for ending in (b"", b"\n", b"\r\n"):
        assert parse_events(prefix + raw + ending, allow_truncated_final=True) == [first, last]


@pytest.mark.parametrize(
    "tail",
    [
        b"not-json",
        b" ",
        b"[",
        b'{"type":]',
        b'{"type":"irrecoverable",}',
        b'{"type":"ok"}trailing',
        b'{"type":tRue',
        b'{"type":00',
        b'{"type":1.e',
        b'{"type":3e+2e',
        b'{"type":true.',
        rb'{"type":"\q',
        rb'{"type":"\u12z',
        b'{"type":"\xed\xa0',
        b'{"type":"\xf4\x90',
        b'{"type":\xe2',
        b'{"type":"\\\xe2',
        b'{"type":"ok"}\xe2',
    ],
)
def test_malformed_final_bytes_are_not_interruption_evidence(tail: bytes) -> None:
    with pytest.raises(ValueError, match="transcript"):
        parse_events(b'{"type":"turn.started"}\n' + tail, allow_truncated_final=True)


def test_failed_attempt_replay_distinguishes_unavailable_and_zero_commands(tmp_path: Path) -> None:
    path = tmp_path / "transcript.jsonl"
    prefix = b'{"type":"turn.started"}\n'
    process = b'{"exit_code":1}'
    incomplete = prefix + b'{"type":"message","text":"\xf0\x9f'
    path.write_bytes(incomplete)
    interrupted = failure_measurements(incomplete, process)
    assert interrupted == {"commands_completed": 0, "process_exit_code": 1, "usage": None, "transcript_error": None}
    verify_transcript(tmp_path, {"status": "timed_out", **interrupted})

    malformed = prefix + b'{"type":broken'
    path.write_bytes(malformed)
    with pytest.raises(ValueError, match="invalid event on line 2"):
        verify_transcript(tmp_path, {"status": "timed_out", **interrupted})
    unavailable = failure_measurements(malformed, process)
    assert unavailable["commands_completed"] is unavailable["usage"] is None
    assert unavailable["transcript_error"] == "transcript contains an invalid event on line 2"
    verify_transcript(tmp_path, {"status": "timed_out", **unavailable})
