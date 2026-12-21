# Replaying explicit skill activation on Windows

The [native observations](controls.json) cover anonymous Codex CLI 0.178.0
and two layouts of the same 40-guide package. The client received an
[explicit skill mention](https://learn.chatgpt.com/docs/build-skills).
A local scripted responder recorded requests. No model solved or graded a
task. The client discovered 35 unrelated user skills on this host.

## What failed

- In `qualification`, the full direct run stopped at pair 11. The disabled
  request differed from startup. The run crossed local midnight and the
  context probe contained a calendar date. No retained pair content
  establishes which field changed. The new diagnostic rejects a date-only
  mismatch and distinguishes it from settings or other message changes.
- In `reversed`, the full direct run stopped at pair 14. The enabled and
  disabled requests both had seven messages. The original prefix was
  preserved and there were zero matching wrappers for
  `fastapi-router-contracts`. Its installed entrypoint digest matched the
  recorded expected digest. The library wrapper passed in both orders.
  The two full runs used different checker versions and fresh contexts.
  They cannot isolate the effect of order.

Neither full direct run earned a pass. These failures do not establish a
defect in a guide. The original listing test could accept a different
installed skill with the same enabled count. A synthetic substitution
reproduced that gap. The revised checker requires the requested repository
entrypoint, including root, path, name and scope. The listing is a separate
process and cannot establish what the client ultimately sent.

## Matched entrypoint checks

The final checker used a new installation for each starting order. Both
versions used identical archives, the same checker bytes and the same
entrypoint digest. Each client had its own runtime and context qualification.

| Windows client | Library wrapper | Direct FastAPI wrapper |
| --- | --- | --- |
| 0.178.0 (`identity`) | Present in both orders | Missing in both orders |
| 0.177.4 (`pinned`) | Present in both orders | Present in both orders |

The two focused 0.178.0 omissions preserved all seven original messages
and added no wrapper. Neither order nor the presence of earlier pairs
is necessary for this observation. The clients ran sequentially on one
machine. The separate invocations do not prove identical outside catalogs.
The results support retaining 0.177.4 while testing on a clean worker.
They do not qualify the other 39 direct entrypoints or automatic routing.

## Repeat the controls

Use the [Windows controller instructions](../../../../docs/native-benchmark-controller.md)
to create a fresh anonymous qualification. Record the client and package
digests before comparing runs. The experiment used a disposable client
candidate. The repository pin remains unchanged.

For the `identity` and `pinned` checks, pass `--repeat 2 --order crossover` to
`tools/qualify_package_activation.py` with the library archive. Run the same
command with the direct archive and `--name fastapi-router-contracts`.
Inspect both attempts. Their first pairs must run in opposite orders.
The single-name check omits earlier requests and client state.
For full coverage, omit the name filter and preselect both orders on a
clean worker. Retain all failures and verify input digests before comparison.

Run `python -m pytest -n 0 tests/test_package_activation.py tests/test_skill_inventory.py`
to exercise substitutions, request drift, calendar changes, order and
failure reporting without launching the client.
