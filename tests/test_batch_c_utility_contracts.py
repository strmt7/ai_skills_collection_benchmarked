"""Exercise streamed progress and the documented offline JSON schema subset."""

from __future__ import annotations

import pytest
from _lib_c._progress import log_progress, progress_iter
from _lib_c._schema import validate_against_schema


def test_unsized_progress_remains_lazy(monkeypatch, capsys):
    monkeypatch.setattr("time.monotonic", lambda: 0.0)
    consumed = []

    def source():
        for item in range(3):
            consumed.append(item)
            yield item

    iterator = progress_iter(source(), label="work", step=2)
    assert next(iterator) == 0
    assert consumed == [0]
    assert capsys.readouterr().err == ""
    assert list(iterator) == [1, 2]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "[work] 2 (0.0s)\n[work] 3 (0.0s)\n"


@pytest.mark.parametrize("total", [None, 3])
def test_sized_progress_keeps_count_format(monkeypatch, capsys, total):
    monkeypatch.setattr("time.monotonic", lambda: 0.0)
    assert list(progress_iter([1, 2, 3], label="work", step=2, total=total)) == [1, 2, 3]
    log_progress("finished")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "[work] 2/3 (0.0s)\n[work] 3/3 (0.0s)\nfinished\n"


@pytest.mark.parametrize("length", [0, 4])
def test_unsized_progress_does_not_repeat_final_count(monkeypatch, capsys, length):
    monkeypatch.setattr("time.monotonic", lambda: 0.0)
    assert list(progress_iter(iter(range(length)), label="work", step=2)) == list(range(length))
    assert capsys.readouterr().err == ("[work] 2 (0.0s)\n[work] 4 (0.0s)\n" if length else "")


@pytest.mark.parametrize("options", [{"step": 0}, {"step": -1}, {"step": True}, {"total": -1}, {"total": True}])
def test_invalid_progress_arguments_fail_before_input_consumption(options):
    def source():
        pytest.fail("input consumed before argument validation")
        yield None

    with pytest.raises(ValueError):
        next(progress_iter(source(), label="work", **options))


@pytest.mark.parametrize(
    ("instance", "constant", "match"),
    [
        (True, 1, False),
        (False, 0, False),
        (1, 1.0, True),
        ([True, {"x": False}], [1, {"x": 0}], False),
        ({"a": 1, "b": [None]}, {"b": [None], "a": 1.0}, True),
        ([1, 2], [1], False),
        (None, None, True),
        (True, True, True),
    ],
)
def test_const_uses_json_value_identity(instance, constant, match):
    errors = validate_against_schema(instance, {"const": constant})
    assert (not errors) is match


@pytest.mark.parametrize("type_declaration", ["unrecognized", ["string", "null"]])
def test_unsupported_type_does_not_disable_other_supported_constraints(type_declaration):
    assert validate_against_schema("observed", {"type": type_declaration, "const": "expected"}) == [
        "<root>: expected const 'expected', got 'observed'"
    ]


def test_supported_schema_checks_remain_sorted_and_unique():
    schema = {
        "type": "object",
        "required": ["missing", "missing"],
        "properties": {"items": {"type": "array", "minItems": 2, "items": {"type": "number"}}},
        "additionalProperties": False,
    }
    assert validate_against_schema({"items": [True], "extra": None}, schema) == [
        "<root>: additional property 'extra' not permitted",
        "<root>: required property 'missing' is missing",
        "items: expected at least 2 items, got 1",
        "items[0]: expected number, got boolean",
    ]


def test_explicit_total_does_not_buffer_unsized_inputs(monkeypatch, capsys):
    monkeypatch.setattr("time.monotonic", lambda: 0.0)
    consumed = []

    def source():
        for item in range(3):
            consumed.append(item)
            yield item

    iterator = progress_iter(source(), label="work", step=2, total=3)
    assert next(iterator) == 0
    assert consumed == [0]
    assert list(iterator) == [1, 2]
    assert capsys.readouterr().err == "[work] 2/3 (0.0s)\n[work] 3/3 (0.0s)\n"


def test_progress_tty_refresh_format(monkeypatch):
    import io
    import sys

    class Terminal(io.StringIO):
        def isatty(self):
            return True

    output = Terminal()
    monkeypatch.setattr(sys, "stderr", output)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr("time.monotonic", lambda: 0.0)
    assert list(progress_iter(iter([1, 2, 3]), label="work", step=2)) == [1, 2, 3]
    assert output.getvalue() == "\r[work] 2 (0.0s)  \r[work] 3 (0.0s)  \n"


@pytest.mark.parametrize(
    ("verbose", "configured", "expected"),
    [(True, "error", "DEBUG"), (False, "warning", "WARNING"), (False, "invalid", "INFO"), (False, None, "INFO")],
)
def test_cli_logging_preserves_existing_handlers(monkeypatch, verbose, configured, expected):
    import logging

    from _lib_b.logging_utils import setup_cli_logging

    root = logging.getLogger()
    handlers = list(root.handlers)
    original_level = root.level
    if configured is None:
        monkeypatch.delenv("LOG_LEVEL", raising=False)
    else:
        monkeypatch.setenv("LOG_LEVEL", configured)
    try:
        assert setup_cli_logging("utility-qualification", verbose=verbose).name == "utility-qualification"
        assert root.handlers == handlers
        assert root.level == logging.getLevelName(expected)
    finally:
        root.setLevel(original_level)


def test_io_keeps_existing_json_serialization_and_text_contract(tmp_path):
    from _lib_c._io import load_json, read_text, write_json_canonical, write_text

    json_path = tmp_path / "nested" / "data.json"
    data = {"z": 1, "a": "\u00e9"}
    write_json_canonical(json_path, data)
    expected = b'{\n  "a": "\\u00e9",\n  "z": 1\n}\n'
    assert json_path.read_bytes() == expected
    assert load_json(json_path) == data
    write_json_canonical(json_path, dict(reversed(list(data.items()))))
    assert json_path.read_bytes() == expected

    text_path = tmp_path / "nested" / "text.txt"
    write_text(text_path, "first\r\nsecond\rthird\n")
    assert text_path.read_bytes() == b"first\r\nsecond\rthird\n"
    assert read_text(text_path) == "first\nsecond\nthird\n"
