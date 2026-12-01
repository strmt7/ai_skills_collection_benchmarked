# Set up the Linux CPU CocoIndex provider

## Automatic setup and recovery

Use Linux x86_64 with glibc 2.28 or later, a trusted Python 3.11–3.14 launcher,
and the version of uv pinned in the
[bootstrap manifest](../bootstrap/manifest.json). Run these commands from the
collection root.

```sh
python3 tools/setup_cocoindex_linux.py setup
python3 tools/setup_cocoindex_linux.py check --offline
```

`setup` provisions CPython 3.13.18 in the checkout, builds the admitted wheel,
installs the full hash-locked CPU dependency graph, and verifies the local model.
Use `--uv` to select the trusted uv executable explicitly. The initial setup
fetches pinned public artifacts and needs a few GiB of free space.

The JSON receipt gives the admitted profile, its Python executable and the
verification logs. `check` verifies an existing profile without downloading
dependencies. Use `setup --offline` to rebuild from previously populated,
verified checkout caches. `setup` retains rejected profiles and activates a
replacement after full verification. Concurrent callers share the setup lock.

Run `setup` again after moving the checkout. The new path gets a separate
cache because Python virtual environments refer to their original location.
Requirements, installed source bytes and model files are verified again.

## Index and search

Use the `model` directory under the reported profile and bind the selected source with
[`prepare_semantic_corpus.py`](../../tools/prepare_semantic_corpus.py). The
source-verifying [`search_semantic_corpus.py`](../../tools/search_semantic_corpus.py)
accepts `--supervised-daemon` for an already running private daemon. Keep the
daemon under an owned, bounded controller and retain the native search receipt.
The adapter refuses retrieval if the daemon is absent.

Run the end-to-end search control from a Git checkout with the
[locked development environment](../../docs/development.md#set-up-validation-from-a-fresh-clone).
Choose a new, short corpus name for each run. The controller indexes a small
set of setup sources, verifies their returned spans and stops its private daemon.

```sh
python3 tools/setup_cocoindex_linux.py check --offline > .venv/cocoindex-setup.json
python3 artifacts/research/2026-12-01/linux-cocoindex-managed-setup/native-search.py.txt \
  linux-check .venv/cocoindex-setup.json
```

[Windows setup guide](README.md)

## Explicit wheel preparation

For standalone wheel and dependency qualification, use CPython 3.13.18, the
repository's pinned uv and the
[locked development environment](../../docs/development.md#set-up-validation-from-a-fresh-clone).
Keep the build, runtime and model in dedicated directories under `.venv`.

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

Use the pinned [local model](model.json) for retrieval.
