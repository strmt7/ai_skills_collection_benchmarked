"""Exercise the configuration example against independently specified precedence tables."""

import json
import runpy
import sys
import tempfile
from itertools import product
from pathlib import Path

parse = runpy.run_path("included/improved/skills/python-config-precedence/examples/settings.py")["parse_settings"]
tables = {
    "enabled": (True, {"on": True, "off": False, "bad": None}),
    "retries": (2, {"0": 0, "07": 7, "10": 10, "11": None}),
}
with tempfile.TemporaryDirectory() as name:
    path = Path(name) / "settings.ini"
    for field, (fallback, table) in tables.items():
        choices = [None, *table]
        flags = [None, "on", "off"] if field == "enabled" else choices
        counts = {"valid": 0, "rejected": 0}
        for default, section in product(choices, repeat=2):

            def line(value):
                return "" if value is None else f"{field}={value}\n"

            path.write_text("[DEFAULT]\n" + line(default) + "[job]\n" + line(section), encoding="utf-8-sig")
            for override, command in product(choices, flags):
                env = {} if override is None else {"JOB_" + field.upper(): override}
                args = ["--config", str(path)]
                if command is not None:
                    args += (
                        ["--retries", command]
                        if field == "retries"
                        else ["--enable" if command == "on" else "--disable"]
                    )
                expected = fallback
                for source in (default, section, override, command):
                    if source is not None:
                        expected = table[source]
                try:
                    settings = parse(args, env)
                except ValueError:
                    assert expected is None
                    counts["rejected"] += 1
                else:
                    actual = getattr(settings, field)
                    assert type(actual) is type(expected) and actual == expected
                    counts["valid"] += 1
        print(json.dumps({field: counts}), file=sys.stderr)
