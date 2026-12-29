---
name: webapp-testing-current
description: Verify a specific local web application with smoke tests, browser actions, screenshots or console diagnosis. Use the project's test runner and a verified application instance.
license: Apache-2.0
metadata:
  source: anthropics/skills
  revision-status: experimental-unbenchmarked
---

# Verify a local web application

## Review a supplied plan (`review-instance-plan`)

Identify the intended application, origin, instance and first write.
If the health check runs in a separate test, ask what happens when
only the writing test is selected. Identify any action that can precede
the check. With a plan alone, report the gap or proposed check and
leave live readiness unknown.

## Trace startup (`trace-startup`)

Inspect the configured server, base URL, hooks and fixtures. Follow the
first write through each setup layer. An automatic per-test fixture can
protect a later `beforeEach` but cannot undo a write made by a worker
fixture or `beforeAll`. Report where identity must be checked and which
processes the runner owns. Leave execution to an authorized run.

## Guard the first write (`write-instance-check`)

Prefer the project's managed server. Verify the app and instance before
the first action, including writes in setup hooks. A separate smoke test can
be filtered out or run after a write. In Playwright Test, use a
[per-test fixture](references/playwright-managed-server.md) for journeys
that need this check. Use disposable data. Write a negative control that
selects one journey alone against a mismatched instance and records whether
any write reaches it. Keep the health probe's cookies separate from the
browser. Report an unrun control as a proposal until exercised.

## Exercise a local journey (`run-local-journey`)

Use the project's runner, lockfile, isolated setup and matching browser.
Verify explicitly supplied servers and leave their lifecycle under the
owner's control. Use disposable data for every authorized write. On a
controlled mismatched fixture, confirm the expected identity failure and
zero writes. On a matching one, confirm the action actually ran. A test
that never reached setup proves neither. Recheck after a change of origin
or server instance.

For a newly started server, retain process ownership, bound startup and
capture diagnostics without blocking the child. Confirm a meaningful
application response, then verify that the owned process tree and listeners
close on success, failure and cancellation.

### Verify the user outcome

Wait for the relevant rendered condition with a retrying locator assertion.
Prefer accessible roles and names or a stable test ID from the application's
contract. Use the target control or result as the readiness signal when
background traffic continues.

Register a response, download or popup wait before the action. Identify the
expected event independently of success, then assert its status and the
resulting UI. Check that the old state could not already satisfy the
assertion and that the result is visible. Check the application state before retrying an action with an
uncertain outcome. Evaluate expected error states against the same product
contract as successful ones.

Use a fresh context and the requested viewport matrix. Capture console and
page errors before navigation when they matter. Store traces and screenshots
in a run-owned directory and review them as evidence alongside assertions.
Close acquired contexts and browsers even when the check fails. Report
observed outcomes, skips and cleanup failures with useful artifact paths.

The [controls and limits](references/controls.md) record the verified server
behavior and the platform and evaluation scope.
