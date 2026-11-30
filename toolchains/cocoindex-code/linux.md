# Prepare the Linux CPU CocoIndex provider

This procedure prepares and verifies the CPU provider on Linux x86_64 with
glibc 2.28 or later. Use CPython 3.13.18, the repository's pinned uv, and the
[locked development environment](../../docs/development.md#set-up-validation-from-a-fresh-clone).
Keep the build, runtime, model, and corpus in dedicated directories under the
checkout's `.venv`. Use an independent private daemon for retrieval.

Download the pinned source archive from [`source.json`](source.json) and the
Linux CocoIndex core wheel from [`linux.json`](linux.json). Keep their original
filenames. The source preparer and Linux verifier check the pinned bytes.

From the collection root, with `source_archive` and `core_wheel` set to those
files, build the local-only wheel in a new profile.

```sh
cocoindex_profile=.venv/cocoindex-linux
python tools/prepare_cocoindex_source.py --archive "$source_archive" \
  --stage "$cocoindex_profile/source" --json
python3.13 -m venv --copies --without-pip "$cocoindex_profile/build"
uv pip sync --python "$cocoindex_profile/build/bin/python" \
  --require-hashes --only-binary=:all: toolchains/cocoindex-code/requirements-build.txt
cocoindex_epoch=$(python -c 'import json; print(json.load(open("toolchains/cocoindex-code/source.json"))["source_date_epoch"])')
SOURCE_DATE_EPOCH="$cocoindex_epoch" "$cocoindex_profile/build/bin/python" \
  -I -m build --wheel --no-isolation --outdir "$cocoindex_profile/wheel" "$cocoindex_profile/source"
```

The verifier normalizes the ZIP creator-platform field and requires the exact
shared wheel digest. The Linux install lock keeps the shared dependency pins
and selects the CPU-only PyTorch wheel from the pinned Linux manifest.

```sh
cocoindex_wheel="$cocoindex_profile/wheel/cocoindex_code-0.2.44+catalog.local1-py3-none-any.whl"
python tools/verify_cocoindex_linux.py --wheel "$cocoindex_wheel" \
  --core-wheel "$core_wheel" --stage "$cocoindex_profile/admission"
python3.13 -m venv --copies --without-pip "$cocoindex_profile/runtime"
uv pip sync --python "$cocoindex_profile/runtime/bin/python" \
  --require-hashes --only-binary=:all: --find-links "$cocoindex_profile/admission" \
  --find-links "$(dirname "$core_wheel")" \
  "$cocoindex_profile/admission/requirements.txt" toolchains/cocoindex-code/requirements-bootstrap.txt
uv pip check --python "$cocoindex_profile/runtime/bin/python"
"$cocoindex_profile/runtime/bin/python" -B tools/verify_cocoindex_linux.py --installed \
  --wheel "$cocoindex_wheel" --core-wheel "$core_wheel" --stage "$cocoindex_profile/admission"
```

If all exact wheels are cached, add `--offline` to the runtime sync. Use a new
profile after a failed preparation and retain its diagnostic output.

Use the pinned [local model](model.json) and bind the index with
[`prepare_semantic_corpus.py`](../../tools/prepare_semantic_corpus.py). The
source-verifying [`search_semantic_corpus.py`](../../tools/search_semantic_corpus.py)
accepts `--supervised-daemon` for an already running private daemon. That mode
refuses retrieval when the daemon is absent. Keep the daemon under an owned,
bounded controller and retain the native receipt. The qualification covers
explicit profile preparation and supervised search on the reported Linux host.
See the [Windows setup guide](README.md) for the automatic Windows frontend.
