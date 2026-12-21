# Selecting a blob version before publication

The original download opens the final path for writing before fetching data.
Opening it can destroy an existing copy even if the request fails. The
maintained example stages the download beside the target and checks a
caller-supplied digest before replacement.

The previous helper reported nine bytes copied into a rewound stream that
still contained an older suffix. I reproduced this with synthetic range
responses and Azurite 3.38.0. The helper now rejects previously populated
seekable streams and nonzero starting offsets without fetching or truncating.

With azure-storage-blob 12.31.1 the offline checks captured the selected
ETag in all three range requests for both a seekable sink and a pipe.
On loopback, overwriting the blob after the first write caused HTTP 412.
Selecting an already stale ETag also failed, even when the expected digest
matched the newer content. Both failures preserved the previous file and
removed the temporary copy. Selecting the new ETag succeeded, including a
subsequent transfer of an empty blob.

A separate async loopback control uploaded a binary object with metadata,
listed its prefix, read a five-byte slice and streamed the whole object into
an empty buffer. It verified the stored bytes and deletion. It did not
exercise concurrent async writers.

Replay the request and filesystem checks with Python 3.14 and uv using
`python -B -m pytest -n 0 -q tests/skill_sdk_replay.py -k blob`.
These checks do not start an emulator or establish live Azure behavior,
crash durability or model performance.
