"""Console diagnostics for offline trial reporting."""

from __future__ import annotations

import argparse
import zipfile
import zlib
from typing import NoReturn

# All three commands can reach the same retained evidence readers.
REPORT_ERRORS = (
    OSError,
    ValueError,
    LookupError,
    TypeError,
    ImportError,
    RecursionError,
    OverflowError,
    EOFError,
    zipfile.BadZipFile,
    zlib.error,
)


class ReportParser(argparse.ArgumentParser):
    """Keep option values and unknown arguments out of diagnostics."""

    def error(self, message: str) -> NoReturn:
        super().error("Invalid reporting arguments. Use --help for options.")


# Only fixed diagnostics about public command contracts may reach the console.
_PUBLIC_ERRORS = (
    "Token limit must be a positive integer",
    "Attempt subset size must be a positive integer",
    "Omission margin must be an integer from 0 to 10000 basis points",
    "Multi-task plan differs from the expected SHA-256",
    "Multi-task plan changed during verification",
    "Analysis plan changed during verification",
    "Protocol hash differs or occurs more than once",
    "Verified task identity does not match the plan",
    "Plan contains a duplicate declared task prompt and workspace",
    "--check does not write charts or bytecode transports",
    "--check-plots requires --check",
    "published trial report differs from verified recorded attempts",
)


def diagnostic(error: Exception, fallback: str) -> str:
    """Return a fixed message, never interpolating paths or record values."""
    if isinstance(error, (EOFError, zipfile.BadZipFile, zlib.error)):
        return "Cannot decode retained evidence. Verify archive integrity and completeness."
    if isinstance(error, FileNotFoundError):
        return "Required file or directory missing. Check the command paths and referenced files."
    if isinstance(error, PermissionError):
        return "Access denied. Check permissions on the input and output locations."
    if isinstance(error, OSError):
        return "Cannot read or write trial files. Check paths and available storage."
    if isinstance(error, ImportError):
        return "Cannot load a required reporting dependency."
    if isinstance(error, (UnicodeError, RecursionError)):
        return "Check input encoding and nesting depth."
    if type(error) is ValueError and len(error.args) == 1:
        for message in _PUBLIC_ERRORS:
            if message == error.args[0]:
                return message
    return fallback
