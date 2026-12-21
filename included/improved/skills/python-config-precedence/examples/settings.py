"""Example contract for a job runner. No file or environment reads on import."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Mapping, Sequence
from configparser import ConfigParser
from configparser import Error as IniError
from dataclasses import dataclass
from itertools import chain
from pathlib import Path
from typing import NoReturn


@dataclass(frozen=True)
class Settings:
    enabled: bool
    retries: int


def load_settings(
    path: Path | None,
    env: Mapping[str, str],
    *,
    enabled: bool | None = None,
    retries: str | None = None,
) -> Settings:
    """Resolve explicit options, environment, job section, INI defaults and application defaults."""
    config = ConfigParser(interpolation=None)
    if path is not None:
        with path.open(encoding="utf-8") as stream:
            try:
                # Decode strictly before removing one optional signature, even for a truncated first line.
                first = stream.readline().removeprefix("\ufeff")
                config.read_file(chain((first,), stream))
            except UnicodeDecodeError:
                raise ValueError("Invalid INI encoding, expected UTF-8") from None
            except IniError as error:
                # Parser messages can include the entire offending line.
                line = getattr(error, "lineno", None)
                location = f" at line {line}" if line else ""
                raise ValueError(f"Invalid INI syntax{location} ({type(error).__name__})") from None
    section = "job" if config.has_section("job") else config.default_section
    missing = object()

    def option(key: str, fallback: str) -> tuple[str, str]:
        variable = "JOB_" + key.upper()
        value = env.get(variable, missing)
        if value is missing:
            return f"INI option {key}", config.get(section, key, fallback=fallback).strip()
        if not isinstance(value, str):
            raise TypeError(f"{variable} must be text")
        return variable, value.strip()

    if enabled is None:
        flag_name, flag = option("enabled", "true")
        enabled = ConfigParser.BOOLEAN_STATES.get(flag.lower())
        if enabled is None:
            raise ValueError(f"{flag_name} must be a boolean")
    elif type(enabled) is not bool:
        raise TypeError("enabled must be a boolean")
    if retries is None:
        count_name, count = option("retries", "2")
    elif isinstance(retries, str):
        count_name, count = "--retries", retries.strip()
    else:
        raise TypeError("--retries must be text")
    if not count.isascii() or not count.isdecimal() or len(count) > 2 or int(count) > 10:
        raise ValueError(f"{count_name} must be one or two decimal digits in the range 0 to 10")
    return Settings(enabled, int(count))


class JobParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse may include an entire unexpected argument in its diagnostic.
        super().error("invalid job arguments. Use --help for the accepted options.")


def parse_settings(argv: Sequence[str], env: Mapping[str, str]) -> Settings:
    """Keep absent flags unset so each option inherits from its own next source."""
    parser = JobParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--config", type=Path)
    toggle = parser.add_mutually_exclusive_group()
    toggle.add_argument("--enable", dest="enabled", action="store_true", default=None)
    toggle.add_argument("--disable", dest="enabled", action="store_false", default=None)
    parser.add_argument("--retries", metavar="COUNT")
    args = parser.parse_args(argv)
    return load_settings(args.config, env, enabled=args.enabled, retries=args.retries)


if __name__ == "__main__":
    try:
        settings = parse_settings(sys.argv[1:], os.environ)
    except OSError as error:
        sys.exit(f"Cannot read configuration ({type(error).__name__})")
    except ValueError as error:
        print(error, file=sys.stderr)
        sys.exit(2)
    print(json.dumps({"enabled": settings.enabled, "retries": settings.retries}))
