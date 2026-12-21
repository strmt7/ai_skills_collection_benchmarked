"""Reject private paths and captured environment data in tracked evidence without printing matches."""

from __future__ import annotations

import base64
import gzip
import io
import json
import re
import subprocess
import zipfile
import zlib
from pathlib import Path
from urllib.parse import unquote_to_bytes

import pytest

ROOT = Path(__file__).resolve().parents[1]
# Match log delimiters and escaped newlines without treating a URL host as a path.
PATH_START = rb"""(?:^|[\s"'=(\[]|:(?!//)|file://)"""
# Go replaces a drive colon with an underscore outside module mode.
PROFILE = re.compile(
    rb"(?:[a-z][:_]|/mnt/[a-z])/+users/+[^/\s]+|" + PATH_START + rb"/+(?-i:Users)/+[^/\s]+", re.IGNORECASE
)
# Public job workspaces in hosted runner and benchmark transcripts.
# Match the workspace boundary, not just the service account name.
HOME = re.compile(
    PATH_START + rb"/+home/+"
    rb"(?!runner/work/ai_skills_collection_benchmarked/)"
    rb"(?!swe-bench/(?:miniconda3|[\w.-]+__[\w.-]+)(?:/|[^\w.-]|$))"
    rb"""[^/\s"'()\[\]{}<>]+"""
)
# GNU Make labels each imported assignment in its database. Captures can
# contain only a fragment or be escaped as JSON embedded in another report.
MAKE_ENVIRONMENT = re.compile(rb"# environment(?: under -e)?[ \t]*(?:\r?\n|(?:\\+r)?\\+n)[ \t]*[^=\s]+[ \t]+:{0,3}=")
# Match environment records, including shell output embedded in JSON.
# A bare key must start a record. In the middle of a line, hostname and
# username are also common XML attributes and program expressions.
HOST_FIELD = (
    rb"(?:(?-i:USER|LOGNAME|SUDO_USER|HOMEDRIVE|HOMEPATH)|"
    rb"HOSTNAME|USERNAME|COMPUTERNAME|USERDOMAIN(?:_ROAMINGPROFILE)?|LOGONSERVER|CLIENTNAME|"
    rb"SSH_(?:CLIENT|CONNECTION|TTY)|XDG_RUNTIME_DIR|DBUS_SESSION_BUS_ADDRESS|"
    rb"WSL_DISTRO_NAME|PROCESSOR_IDENTIFIER|SESSIONNAME)"
)
ENV_KEY = re.compile(HOST_FIELD + rb"|HOME|USERPROFILE", re.IGNORECASE)
HOST_ASSIGNMENT = re.compile(
    rb"""(?:(?:^|[\r\n\x00]|\\[nrt])[ \t]*(?:(?:set|export)[ \t]+|\$env:)?|[{,][ \t]*(?=\\*["']))"""
    rb"""(?:\\*["'])?""" + HOST_FIELD + rb"""(?:\\*["'][ \t]*:|[ \t]*=|[ \t]+:)[ \t]*(?:\\*["'])?"""
    rb"""(?![a-z_]\w*\()(?=[^\s"'\\,}\]=]|\\{2,}[^\s"'\\])""",
    re.IGNORECASE,
)
# HOME and USERPROFILE also occur as source variables and placeholder keys.
# Require shell assignment syntax or an explicit environment object.
PROFILE_ASSIGNMENT = re.compile(
    rb"""(?:(?:^|[\r\n\x00]|\\[nrt])[ \t]*(?:(?:set|export)[ \t]+|\$env:)?(?:HOME|USERPROFILE)="""
    rb"""|"(?:env|environment)"\s*:\s*\{[^{}]*?"(?:HOME|USERPROFILE)"\s*:\s*)"""
    rb"""(?![a-zA-Z_]\w*\()["']?[^\s"',}\]]"""
)
ESCAPED_ASCII = re.compile(rb"\\u00([0-7][a-f0-9])", re.IGNORECASE)


def decoded_text(data: bytes, *, preserve_records: bool = False) -> bytes:
    if not preserve_records:
        data = data.replace(b"\0", b"")
    for _ in range(2):
        before = data
        if b"%" in data:
            data = unquote_to_bytes(data)
        if b"\\u" in data or b"\\U" in data:
            data = ESCAPED_ASCII.sub(lambda match: bytes([int(match[1], 16)]), data)
        if data == before:
            break
        if not preserve_records:
            data = data.replace(b"\0", b"")
    return data


def profile_in_text(data: bytes) -> bool:
    home = b"home/" in data or b"home\\" in data
    users = b"users" in data.lower()
    if not (home or users):
        return False
    if b"\\" in data:
        data = data.replace(b"\\/", b"/")
        data = re.sub(rb"\\[nrt](?=/)", b" ", data).replace(b"\\", b"/")
    return (home and HOME.search(data) is not None) or (users and PROFILE.search(data) is not None)


def contains_profile(data: bytes) -> bool:
    return profile_in_text(decoded_text(data))


def private_records(text: bytes) -> bool:
    return (
        profile_in_text(text)
        or (b"# environment" in text and MAKE_ENVIRONMENT.search(text) is not None)
        or HOST_ASSIGNMENT.search(text) is not None
        or PROFILE_ASSIGNMENT.search(text) is not None
    )


class JsonFields(list[tuple[str, object]]):
    """Keep duplicate keys and distinguish objects from environment arrays."""


def captured_environment(value: object) -> bool:
    def sensitive(key: str) -> bool:
        return ENV_KEY.fullmatch(key.upper().encode("utf-8", "surrogatepass")) is not None

    if isinstance(value, JsonFields):
        return any(sensitive(key) and item is not None and item != "" for key, item in value)
    if isinstance(value, list):
        for entry in value:
            if isinstance(entry, str):
                key, _, content = entry.partition("=")
                if content and sensitive(key):
                    return True
            elif (
                isinstance(entry, JsonFields)
                and any(k == "name" and isinstance(v, str) and sensitive(v) for k, v in entry)
                and any(k == "value" and v is not None and v != "" for k, v in entry)
            ):
                return True
    return False


def structured_capture(raw: bytes) -> bool:
    if not (b'"env' in raw.lower() or b"\\u" in raw):
        return False

    found = False

    def inspect(fields: list[tuple[str, object]]) -> JsonFields:
        nonlocal found
        if any(key.lower() in {"env", "environment"} and captured_environment(value) for key, value in fields):
            found = True
        return JsonFields(fields)

    try:
        json.loads(raw, object_pairs_hook=inspect)
    except ValueError:
        # A capture may be JSON Lines or interleaved with ordinary logs.
        for line in io.BytesIO(raw):
            if found:
                break
            if line != raw and (b'"env' in line.lower() or b"\\u" in line):
                try:
                    json.loads(line, object_pairs_hook=inspect)
                except ValueError:
                    continue
    return found


def contains_private_data(data: bytes) -> bool:
    # Scan delimited records before flattening Unicode padding, which joins
    # adjacent environment entries. Escaped separators count as boundaries too.
    records = decoded_text(data, preserve_records=True).removeprefix(b"\xef\xbb\xbf")
    if private_records(records) or structured_capture(data) or (records != data and structured_capture(records)):
        return True
    if b"\0" not in records:
        return False
    # Retain byte-level inspection of mixed encodings and binary containers.
    if private_records(decoded_text(data)):
        return True
    for width, encoding in ((4, "utf-32"), (2, "utf-16")):
        if len(data) % width or len(data) < width:
            continue
        prefix = data[:width]
        if prefix.startswith((b"\xff\xfe", b"\xfe\xff", b"\0\0\xfe\xff")):
            codec = encoding
        elif prefix[1:] == bytes(width - 1):
            codec = encoding + "-le"
        elif prefix[:-1] == bytes(width - 1):
            codec = encoding + "-be"
        else:
            continue
        try:
            text = data.decode(codec).encode()
        except UnicodeError:
            continue
        if private_records(decoded_text(text, preserve_records=True)) or structured_capture(text):
            return True
    return False


def gzip_metadata_contains_private_data(raw: bytes) -> bool:
    """Check optional names and comments, including concatenated gzip members."""
    for header in re.finditer(rb"\x1f\x8b\x08", raw):
        offset = header.start()
        if offset + 10 > len(raw):
            continue
        flags = raw[offset + 3]
        pos = offset + 10
        if flags & 4:
            pos += 2 + int.from_bytes(raw[pos : pos + 2], "little")
        for flag in (8, 16):
            if flags & flag:
                end = raw.find(b"\0", pos)
                if end < 0:
                    break
                if contains_private_data(raw[pos:end]):
                    return True
                pos = end + 1
    return False


def evidence_contains_private_data(data: bytes, name: str = "", *, limit: int = 64 * 1024 * 1024) -> bool:
    """Inspect one evidence tree, charging every decoded layer to the same budget."""
    remaining = limit

    def inspect(raw: bytes, filename: str, depth: int) -> bool:
        nonlocal remaining
        if depth > 4:
            raise ValueError("Exceeded evidence nesting depth")
        if depth:
            remaining -= len(raw)
            if remaining < 0:
                raise ValueError("Exceeded evidence expansion budget")
        if contains_private_data(filename.encode()) or contains_private_data(raw):
            return True
        if filename.lower().endswith(".b64"):
            compact = raw.translate(None, b" \n\t\r\v\f")
            if len(compact) > 4 * ((remaining + 2) // 3):
                raise ValueError("Exceeded evidence expansion budget")
            decoded = base64.b64decode(compact, validate=True)
            return inspect(decoded, filename[:-4], depth + 1)
        if filename.lower().endswith(".gz") or raw.startswith(b"\x1f\x8b"):
            if gzip_metadata_contains_private_data(raw):
                return True
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                decoded = stream.read(remaining + 1)
            return inspect(decoded, filename[:-3] if filename.lower().endswith(".gz") else filename, depth + 1)
        if filename.lower().endswith(".zip") or (b"PK\x03\x04" in raw and zipfile.is_zipfile(io.BytesIO(raw))):
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if contains_private_data(archive.comment):
                    return True
                for member in archive.infolist():
                    if contains_private_data(member.comment) or contains_private_data(member.extra):
                        return True
                    if member.file_size > remaining:
                        raise ValueError("Exceeded evidence expansion budget")
                    if inspect(archive.read(member), member.filename, depth + 1):
                        return True
        return False

    return inspect(data, name, 0)


@pytest.mark.parametrize(
    "sample",
    [
        b"_/V_/Users/fixture/work",
        rb"V:\\\\Users\\\\fixture\\\\work",
        b"file:///V%3A%2FUsers%2Ffixture%2Fwork",
        r"V:\Users\fixture\work".encode("utf-16-le"),
    ],
)
def test_profile_encodings(sample: bytes) -> None:
    assert contains_profile(sample)
    assert not contains_profile(b"https://example.invalid/users/fixture")


def test_compressed_output_is_inspected() -> None:
    compressed = packed(rb'{"cwd":"V:\\Users\\fixture"}')
    assert not contains_profile(compressed)
    assert evidence_contains_private_data(compressed)


def review_evidence(path: Path, root: Path = ROOT) -> tuple[int, int]:
    """Report only counts, even when decoder errors include private member names."""
    try:
        return int(evidence_contains_private_data((root / path).read_bytes(), path.as_posix())), 0
    except (OSError, EOFError, ValueError, RuntimeError, zipfile.BadZipFile, zlib.error):
        return 0, 1


def test_published_evidence_has_no_private_data() -> None:
    paths = (
        subprocess.check_output(["git", "ls-files", "-z", "--", "artifacts", "benchmarks"], cwd=ROOT, timeout=30)
        .decode("utf-8")
        .split("\0")
    )
    assert any(paths)
    matches = unreadable = 0
    for path in paths:
        if path:
            found, failed = review_evidence(Path(path))
            matches += found
            unreadable += failed
    assert (matches, unreadable) == (0, 0), f"Evidence with private data {matches}, uninspected {unreadable}"


@pytest.mark.parametrize("suffix", [".gz", ".zip", ".b64"])
def test_unreadable_evidence_is_counted(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / ("report" + suffix)
    path.write_bytes(b"invalid!")
    assert review_evidence(Path(path.name), tmp_path) == (0, 1)


@pytest.mark.parametrize(
    "sample",
    [
        b"/Users/fixture/project",
        b"/mnt/c/Users/fixture",
        rb"V:\u005cUsers\u005cfixture",
        b"V%253A%252FUsers%252Ffixture",
    ],
)
def test_other_profile_forms(sample: bytes) -> None:
    assert contains_profile(sample)


def packed(payload: bytes, name: str = "events.json") -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, payload)
    return stream.getvalue()


def test_nested_evidence() -> None:
    path = rb"V:\Users\fixture"
    encoded = base64.b64encode(path)
    assert evidence_contains_private_data(gzip.compress(path))
    assert evidence_contains_private_data(packed(gzip.compress(packed(encoded, "data.b64"))))
    assert evidence_contains_private_data(encoded, "data.b64")
    assert evidence_contains_private_data(packed(b"clean", "V:/Users/fixture/report"))
    assert not evidence_contains_private_data(packed(gzip.compress(b"public data")))
    assert not contains_profile(b"https://example.invalid/Users/fixture")
    assert not contains_profile(b"['GET','/users/fixture']")
    assert not contains_profile(b"/Users/")
    assert evidence_contains_private_data(b"Zml4\ndHVyZQ==", "sample.b64") is False


def test_expansion_limits() -> None:
    with pytest.raises(ValueError, match="budget"):
        evidence_contains_private_data(gzip.compress(b"a" * 65), limit=64)
    with pytest.raises(ValueError, match="budget"):
        evidence_contains_private_data(base64.b64encode(b"a" * 65), "sample.b64", limit=64)
    nested = packed(b"a" * 64)
    with pytest.raises(ValueError, match="budget"):
        evidence_contains_private_data(packed(nested), limit=len(nested) + 63)
    with pytest.raises(ValueError, match="depth"):
        evidence_contains_private_data(packed(packed(packed(packed(packed(b"clean"))))))


@pytest.mark.parametrize(
    "value",
    [
        b"/home/fixture/project",
        b"file:///home/fixture",
        rb"V:\u005c\u0055sers\u005cfixture",
        rb"\u002fhome\u002ffixture\u002fproject",
        b"/home/runner/private",
        b"/home/swe-bench/private",
        b"/home/fixture%2Fproject",
        b"cwd=(/home/fixture/project)",
    ],
)
def test_private_profiles(value: bytes) -> None:
    assert contains_profile(value)


def test_service_paths_are_distinct_from_personal_profiles() -> None:
    assert not contains_profile(b"https://example.invalid/home/fixture")
    assert not contains_profile(b"/home/runner/work/ai_skills_collection_benchmarked/src")
    assert not contains_profile(b"/home/swe-bench/pylint-dev__astroid/src")
    assert contains_profile(b"/home/swe-bench/pylint-dev__astroid/src /home/fixture/private")


def test_gzip_filename_is_inspected() -> None:
    stream = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=stream, mode="wb") as writer:
        writer.write(b"clean")
    payload = stream.getvalue()
    named = payload[:3] + b"\x08" + payload[4:10] + b"/home/fixture/data\0" + payload[10:]
    assert gzip.decompress(named) == b"clean"
    assert evidence_contains_private_data(named)


def test_archive_comments_are_inspected() -> None:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("events.json", "clean")
        archive.comment = b"/home/fixture/project"
    assert evidence_contains_private_data(stream.getvalue())
    raw = gzip.compress(b"clean")
    annotated = raw[:3] + b"\x14" + raw[4:10] + b"\x02\x00ab/home/fixture/comment\0" + raw[10:]
    assert gzip.decompress(annotated) == b"clean"
    assert evidence_contains_private_data(raw + annotated)


@pytest.mark.parametrize(
    "value",
    [
        b"trace:/home/fixture/project",
        b"paths=[/home/fixture/project]",
        b"/home/first+last/project",
        "/home/δοκιμή/project".encode(),
        b"/home/fixture@example.invalid/project",
        rb'{"cwd":"\/home\/fixture\/project"}',
        rb'{"log":"begin\n/home/fixture/project"}',
        b"build:/Users/fixture/project",
        b"build:\x00/home/fixture/project",
    ],
)
def test_profile_boundaries(value: bytes) -> None:
    assert contains_profile(value)


@pytest.mark.parametrize(
    "route",
    [
        b"https://example.invalid/home/fixture",
        b"https://home/fixture",
        b"https://example.invalid/r/home/fixture",
        b"/home/",
    ],
)
def test_routes_are_not_local_profiles(route: bytes) -> None:
    assert not contains_profile(route)


@pytest.mark.parametrize("separator", [b"\n", b"\r\n", rb"\n", rb"\\n"])
def test_make_database_environment_is_private(tmp_path: Path, separator: bytes) -> None:
    lines = [b"# Make data base", b"# Variables", b"# environment", b"LANG = C"]
    payload = separator.join(lines)
    report = tmp_path / "report.zip"
    report.write_bytes(packed(gzip.compress(payload)))
    assert review_evidence(Path(report.name), tmp_path) == (1, 0)
    report.write_bytes(packed(separator.join(lines[:2] + [b"# default", b"CC = cc"])))
    assert review_evidence(Path(report.name), tmp_path) == (0, 0)


def test_make_environment_excerpt_is_private(tmp_path: Path) -> None:
    report = tmp_path / "capture.txt"
    report.write_bytes(b"# environment under -e\nLANG = C\n# environment under -e\nTERM := dumb\n")
    assert review_evidence(Path(report.name), tmp_path) == (1, 0)
    assert contains_private_data("# environment\nLANG = C".encode("utf-16-le"))
    assert contains_private_data(rb"\u0023 environment\nLANG = C")
    report.write_bytes(b"# environment\nThe environment is disposable.\n")
    assert review_evidence(Path(report.name), tmp_path) == (0, 0)


@pytest.mark.parametrize(
    "sample",
    [
        b"COMPUTERNAME=fixture-pc",
        b"HOSTNAME=example",
        b"$env:USERNAME = 'fixture'",
        b"LANG=C\0USERNAME=fixture\0",
        rb"LOGONSERVER=\\example",
        b"UserDomain_RoamingProfile : example",
        b"USERDOMAIN=example",
        b"set CLIENTNAME=fixture",
        b"SESSIONNAME=Console",
        b"PROCESSOR_IDENTIFIER=Example processor",
        b"WSL_DISTRO_NAME=Example",
        b"SSH_CONNECTION=192.0.2.1 1234 192.0.2.2 22",
        b"SSH_CLIENT=192.0.2.1 1234 22",
        b"SSH_TTY=/dev/pts/9",
        b"XDG_RUNTIME_DIR=/run/user/1234",
        b"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/example",
        rb'{"env":{"ComputerName":"example"}}',
        rb"{\"env\":{\"ComputerName\":\"example\"}}",
        rb"output\nCOMPUTERNAME\u003dexample",
        b"USERDOMAIN%3Dexample",
        "COMPUTERNAME=example".encode("utf-16-le"),
    ],
)
def test_host_assignments_in_compressed_evidence(sample: bytes) -> None:
    assert evidence_contains_private_data(packed(gzip.compress(sample), "session.log.gz"))


@pytest.mark.parametrize(
    "sample",
    [
        b"Unset COMPUTERNAME before capture.",
        b"XDG_RUNTIME_DIR=str(paths['tmp'])",
        b"OTHER_COMPUTERNAME=fixture",
        b'<testsuite hostname="example">',
        b"const options = { hostname: 'example' }",
        b'  hostname: "example.invalid",',
        b"COMPUTERNAME==expected",
        b"COMPUTERNAME=\r\nOK",
        b'{"COMPUTERNAME":""}',
    ],
)
def test_host_field_references_are_not_captured_values(sample: bytes) -> None:
    assert not contains_private_data(sample)


@pytest.mark.parametrize("key", ["USER", "LOGNAME", "USERPROFILE", "HOMEPATH", "HOMEDRIVE", "HOME", "SUDO_USER"])
def test_account_environment_is_private(key: str) -> None:
    assert contains_private_data(f"export {key}=fixture".encode())
    assert contains_private_data(f'{{"env":{{"{key}":"fixture"}}}}'.encode())


@pytest.mark.parametrize(
    "encoding", ["utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "utf-32", "utf-32-be", "utf-32-le"]
)
@pytest.mark.parametrize("prefix", ["", "LANG=C\0", "LANG=C%00", r"LANG=C\u0000", "LANG=C%5Cu0000"])
def test_environment_record_boundaries(encoding: str, prefix: str) -> None:
    record = (prefix + "COMPUTERNAME=fixture").encode(encoding)
    assert evidence_contains_private_data(packed(gzip.compress(record), "environment.gz"))


@pytest.mark.parametrize("record", [b"LANG=C%00OTHER_USERNAME=fixture", b"LANG=C\0USERNAME=", b"USER_ID=1"])
def test_partial_environment_names_and_empty_values(record: bytes) -> None:
    assert not contains_private_data(record)


@pytest.mark.parametrize(
    "source",
    [
        b'{"user": 123, "home": "/public"}',
        b"HOME=str(workspace), USERPROFILE=str(workspace)",
        b'home = root / "temp"',
    ],
)
def test_account_fields_outside_environment_records(source: bytes) -> None:
    assert not contains_private_data(source)


@pytest.mark.parametrize(
    "record",
    [
        b'{"Env":["LANG=C","USERPROFILE=fixture"]}',
        b'{"environment":["HOSTNAME=fixture"]}',
        b'{"env":[{"name":"LOGNAME","value":"fixture"}]}',
        b'{"env":[{"value":"fixture","name":"COMPUTERNAME"}]}',
        b'{"env":{"other":{},"HOME":"fixture"}}',
        b'{"env":[{"name":"USER","value":0}]}',
        b'{"env":["USERNAME=fixture"],"env":[]}',
        b'{"env":["USER\\u004eAME=fixture"]}',
        b'{"\\u0065nv":["USER=fixture"]}',
        b'{"env":[]}\n{"env":["SSH_TTY=fixture"]}',
    ],
)
def test_structured_environment_captures(record: bytes) -> None:
    assert evidence_contains_private_data(packed(gzip.compress(record), "records.json.gz"))


@pytest.mark.parametrize(
    "record",
    [
        b'{"labels":["USERNAME=example"]}',
        b'{"env":["OTHER_USERNAME=example","USERNAME="]}',
        b'{"env":[{"name":"USERNAME","value":""}]}',
        b'{"env":[{"name":"USERNAME"},{"value":"fixture"}]}',
        b'{"env":[{"name":"LANG","value":"C"}]}',
    ],
)
def test_structured_environment_boundaries(record: bytes) -> None:
    assert not contains_private_data(record)
