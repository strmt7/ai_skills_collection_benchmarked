"""Contract tests for native trial evidence and its shared JSON decoder."""

import math
import sys

import pytest
from _trial_transcript import parse_events, strict_json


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
