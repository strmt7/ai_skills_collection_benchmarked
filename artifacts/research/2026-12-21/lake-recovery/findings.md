# Data Lake recovery after an uncertain flush

The source example flushes two six-byte chunks at offset 12. It assumes
an empty file and a known flush outcome. For an existing file, recording
only the final length cannot distinguish the intended tail from another
payload of equal length.

The offline test starts with five committed bytes and stages two UTF-8 bytes
followed by seven binary bytes. The SDK sees a timeout after one flush.
The transport models four outcomes. Only a complete, matching tail permits
advancing to 14. Staged data, a different final byte and a version change
on the second range all prevent advancement. The test checks the lease on
every request, each range condition and the absence of further writes.

Run `python -B -m pytest -n 0 -q tests/skill_sdk_replay.py -k lake` with
Python 3.14 and uv. The isolated SDK tests use local responses.

In a separate loopback check, the Data Lake client read a leased object
backed by Azurite's Blob service. A same-length mismatch failed. Replacing
the object with identical bytes during verification produced HTTP 412 on
the next range. The emulator checked the read path only. It did not provide
hierarchical namespace append or flush semantics. Live service behavior,
durable checkpoint storage and model performance remain unverified.
