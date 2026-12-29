# Verify delivery of a publisher draw

Use [muse_publisher_windows.py](../../../../tools/muse_publisher_windows.py)
to turn a [reviewed draw](../publisher-draw/README.md) into exact, private
requests. Freeze, verify and audit work offline. They cannot start a
server, send requests, enroll studies or grade answers. After audit,
use the separate actions for [reasoning](../publisher-reasoning/README.md),
[instruction following](../publisher-ifeval/README.md),
[EvalPlus](../publisher-evalplus/README.md) or
[BigCodeBench](../publisher-bigcodebench/README.md). The coding
benchmarks execute submissions only in isolated containers. Qualify
the BigCodeBench controls before freezing a draw that uses its grader.

## Prepare the private inputs

Use the [development environment](../../../../docs/installation.md) plus
PyArrow. The Linux rehearsal used the hashed development lock, PyArrow
27.0.0 and NumPy 2.5.5 with Python 3.14.11. PyArrow alone omits project
dependencies such as markdown-it-py. Keep inputs and outputs on private
storage outside the checkout. Restrict access to the owner.

Before reviewing the drafts, bind these fields in each manifest.

- `subject_sha256` hashes a JSON object with exactly two strings, `model`
  and `profile_revision`, from the approved deployment. Keep that object
  in `$subject`. Record the same subject for every suite.
- `settings_sha256` hashes the output of
  [options](../../../../tools/_muse_pair.py) for that model. For both
  JSON hashes use the module's `encode` function, which sorts keys and
  emits compact UTF-8.
- `guidance_sha256` hashes the exact UTF-8 intervention bytes, including
  any final newline. Store one reviewed, nonempty guide of at most
  32,768 bytes per suite under `$guides`, named for its benchmark,
  for example `mbpp.md`. This evaluates explicit delivery. Automatic
  discovery needs a separate study.
- `plan_sha256` hashes the independently frozen protocol. Specify the
  draw digest, protocol revision, order, four-pair window limit,
  exclusive earliest start `$after` with UTC offset, interruption rules,
  grading and decision criteria. Keep the resulting draft batch and
  request digests in separate records to avoid a circular dependency.

## Rehearse before collection

Reuse the [draw arguments](../publisher-draw/README.md#3-check-all-drafts-together),
including any additional holds in `$inputs`. Record the returned
`study_sha256` independently as `$study` before collecting a response.
A changed digest requires renewed review.

```powershell
$tool = 'tools/muse_publisher_windows.py'
$common = $inputs + $drafts + @(
    '--plan', $plan, '--check', $draw, '--expect-batch', $approvedDigest,
    '--subject', $subject, '--guides', $guides, '--after', $after,
    '--directory', $requests, '--json'
)
python $tool freeze @common
python $tool verify @common --study-sha256 $study
```

Freeze requires a new directory. Verify checks every request against
the original sources. Process numbered windows in ascending order.
Each contains at most four complete pairs from one suite, in draw order.
The two fresh calls for each task are adjacent. Only the collection
arm adds the guide and two newlines. Both arms share the same response
format instruction for coding or reasoning. IFEval keeps the original
user instruction. Neither arm receives reference answers or prior turns.

## Check the records

Follow the [registration and collection rules](../../../../docs/muse-benchmarks.md#register-the-comparison-before-inference)
before inference. Keep the existing serial collector's readiness control,
attempts, metadata and original responses in matching numbered directories
under `$responses`. Retain every interrupted run. Never replace a failure
with another draw.

```powershell
python $tool audit @common --study-sha256 $study --responses $responses
```

Audit replays the request checks and binds the response records to the
window plans. It rejects missing windows, retries, overlapping intervals,
a changed deployment and repeated run or response IDs within the batch.
It checks recorded peak memory and cache accounting. Retain the returned
`records_sha256` alongside the original evidence. Like the
[Inspect log format](https://inspect.aisi.org.uk/eval-logs.html), separate
sample records make it possible to review the inputs and responses.

An audit cannot establish a server memory reset or rule out reuse across
separate batches. Compare against previous runs independently. Check
actual registration time, exposure, rights and native grading before
counting any result.

## Offline rehearsal

[Request counts](controls.json) cover 3,936 pairs across 986 windows.
The trial used development guides, a historical deployment description
and rehearsal manifests. A separate reader reconstructed every request
from the original publisher files. The Windows and Linux study digests
matched. Only synthetic replies exercised the response audit. No task
was enrolled or scored.
