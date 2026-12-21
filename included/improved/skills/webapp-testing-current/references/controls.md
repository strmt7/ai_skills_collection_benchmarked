# Controls and limits

## Original package

Linux controls of the locked `with_server.py` reproduced an unrelated port
being accepted after the intended process exited, a noisy child blocking on
undrained output, and a child surviving termination of its shell. The helper
preserved a failing test command's exit status. The independent fixture
removed the processes it started. [Original control results](../../../../../artifacts/research/2026-10-02/webapp-server-runtime-controls-v2.json)

The older browser controls reproduced late response subscriptions, stale
immediate counts and a network-idle timeout while the intended UI was ready.
The primary references explain current locator actionability and retrying
assertions. [Locator actionability](https://playwright.dev/docs/actionability) · [Retrying assertions](https://playwright.dev/docs/test-assertions)

## Selected journeys

A [Windows selection check](../../../../../artifacts/research/2026-12-15/webapp-selected-journeys/review.json)
ran a local API journey by file and by title. A standalone health test
was present but unselected. The unguarded setup wrote to a different
instance. With the automatic fixture, the intended instance accepted the
write, and replacement between tests prevented the second write. These
checks cover the test runner and local HTTP requests. Browser rendering,
server startup and model behavior have separate evidence requirements.

## Maintained example

The exact supplied configuration and instance test are exercised by a
separate native HTTP fixture. Its independent expected outcomes cover normal
startup, noisy startup, delayed readiness, an occupied endpoint, a wrong
instance, a failed child, a startup timeout and interruption. The recorded
runs use Playwright Test 1.65.1 and verify the outcome and owned cleanup after
each case. [Source-bound service controls](../../../../../artifacts/research/2026-11-25/webapp-managed-service/review.json)

The service controls exercised the Linux lifecycle in an isolated container.
Native Windows teardown and agent effectiveness remain open.

For an independent replay, use an owned Linux environment and stage the two
example files. Save the [contract](../../../../../benchmarks/dependency-regressions/webapp_managed_service_contract.json)
as `service-lifecycle-contract.json` and the observations' `npm_admission`
object as `admission.json`. Verify and stage the three npm archives named in
that record. Run the [fixture](../../../../../benchmarks/dependency-regressions/webapp_managed_service_fixture.py)
with the staging directory, the verified Node executable, and `forward` or
`reverse` as its arguments.

## Replay the selection check

Use a fresh staging directory with an owned process deadline. Extract the
three verified Playwright packages from the selection review's `npm_admission`
into `node_modules` by package name, including the `@playwright/test` scope.
The existing lifecycle fixture's `extract_dependencies` accepts this admission
as `admission.json` with the listed archives. Copy the
[selection fixture](../../../../../benchmarks/dependency-regressions/preview_selection_fixture.py),
[health spec](../assets/preview-health.spec.cjs) and
[automatic fixture](../assets/preview-test.cjs) beside `node_modules`.

From that directory, run the following with a verified Node executable.
Keep the original output and exit status for each command.

```text
python -I -B preview_selection_fixture.py <node-path> prior file
python -I -B preview_selection_fixture.py <node-path> guarded file
python -I -B preview_selection_fixture.py <node-path> guarded title
python -I -B preview_selection_fixture.py <node-path> prior title
```

Each run emits ten JSON records. The prior runs should exit 1 because
the independent health test was filtered out. Both guarded runs should
exit 0. Check the event sequences and runner exits in the records.
A blocked write requires a failed journey, even when the fixture itself
succeeds. The replay starts a disposable loopback HTTP service for each
case and needs no installed browser.
