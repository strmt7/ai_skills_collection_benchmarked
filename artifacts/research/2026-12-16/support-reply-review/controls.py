"""Reproduce the two offline support attachments without a filesystem or a service."""

import hashlib
import io
import json
from zipfile import ZIP_STORED, ZipFile, ZipInfo


def attachment(include_hidden):
    folder = {".settings": b"mode=local\n", "daily report.txt": b"total=42\n"}
    payload = io.BytesIO()
    with ZipFile(payload, mode="w", compression=ZIP_STORED) as export:
        for member, content in folder.items():
            if include_hidden or not member.startswith("."):
                info = ZipInfo(member, (2020, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                export.writestr(info, content)
    return payload.getvalue()


def observe():
    results = []
    for include_hidden in (False, True):
        raw = attachment(include_hidden)
        if raw != attachment(include_hidden):
            raise ValueError("Identical exports produced different bytes")
        with ZipFile(io.BytesIO(raw)) as archive:
            if archive.testzip() is not None:
                raise ValueError("Invalid archive")
            members = archive.namelist()
            if members.count("daily report.txt") != 1 or archive.read("daily report.txt") != b"total=42\n":
                raise ValueError("Report missing or changed")
            if members.count(".settings") != int(include_hidden):
                raise ValueError("Unexpected settings file inventory")
            if include_hidden and archive.read(".settings") != b"mode=local\n":
                raise ValueError("Settings content changed")
            results.append({"names": members, "sha256": hashlib.sha256(raw).hexdigest()})
    return results


if __name__ == "__main__":
    print(json.dumps(observe(), indent=2))
