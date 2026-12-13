# Reproduce the TestGenEval native controls

The fixture exercises the original full test-generation evaluator on an
independent Sphinx heading-depth contract. It runs with the digest-pinned
publisher Sphinx 3.5 testbed and the collection's Windows x64 Docker lease.

1. Choose a new ignored directory beneath the collection's `.venv` and create
   a `prepared` subdirectory. Copy `task-instance.json`, `specification.json`,
   `independent-control-results.json`, `publisher-sources.json` and
   `input-seal.json` into `prepared`. Obtain the files listed in
   `publisher-sources.json` from the exact publisher Git revision and put their
   raw bytes at the listed paths beneath `prepared/publisher`.
2. Copy the two recorded Python scripts into the ignored directory and remove
   their final `.txt` extensions. Create `docker-runtime.json` with
   `schema_version` set to `1`. Record the resolved `docker_cli` path and
   its `docker_cli_sha256`, the local Windows named pipe as `endpoint`, and the
   selected Docker server's `engine_id`. Set `image_reference` to the digest
   in [the controls](controls.json) and `image_manifest` to the absolute path of
   [the retained image manifest](testbed-manifest.json).
3. From the collection root, invoke the qualified Python interpreter on
   `run-native-control.py` with the ignored directory and a fresh output name.
   The runtime verifies image identity and can acquire the declared image if
   absent. Allow up to 943 MB of compressed image data plus expanded storage.
   The grader runs in a read-only container with bounded writable workspaces
   and no network connection. Repeat with a different output name for a new
   container and checkout.

Compare the five result rows against `specification.json` and retain native
timing separately. The successful control uses Sphinx's original coverage
settings with serial data output so the evaluator can read the expected file.
The incomplete run retains the original parallel setting and the resulting
coverage error. Keep `-1` as a missing-measurement marker when computing
separate observed-rows summaries.

The captured logs record synthetic infrastructure calibration. Official
development tasks, the signed-in coding-agent comparison, and the untouched
evaluation frame require their own admission.
