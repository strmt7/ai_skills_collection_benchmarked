# Would ordinary tests have warned Muse during review?

Yes, for three of six applicable drafts on four previously seen
PHP-CS-Fixer issues. Two drafts caused assertion failures and one
produced test errors. The other three passed the selected tests.
Two additional drafts failed the editor check and never ran.

**No feedback was sent to Muse.** This is a retrospective check of
the [installed-guide comparison](../muse-installed/README.md).
It does not change the submissions or establish an improvement.

## Results

Each cell shows the ordinary tests corresponding to the file the draft
changed. The unchanged control file also passed every time it ran.
The original checkout passed each selected suite with the same test
identities. The issue numbers refer to SWE-bench Multilingual.

| Issue | Without a guide | With guide access | Did the original final patch match the tested draft? |
| --- | --- | --- | --- |
| 7523 | 236 passed | Editor rejected | Without a guide only |
| 7998 | 68 passed | 68 passed | Neither |
| 8064 | 12 passed, 5 errors | 13 passed, 4 assertion failures | Neither |
| 8075 | 65 passed, 6 assertion failures | Editor rejected | Without a guide only |

Only two final submissions matched the tested drafts byte for byte.
On issue 8064 the original unassisted review replaced a draft with
five errors. The replacement [resolved the issue](../muse-installed/observations.json).
An agent that discarded the draft or treated its errors as the final
score would have missed that recovery. The review did not have these
test results. We cannot tell whether seeing them would have helped.

On 7523 the same patch passed 236 ordinary tests and failed to resolve
the issue. Reproduce the reported behavior separately. An assertion
that fails for the expected reason on the original code tests something
that the existing suite may miss. Test errors need diagnosis and do
not prove a specific cause.

## What was checked

- Rebuild every recorded request, response and editor decision from
  the [original inputs](../../../../docs/muse-installed.md#verify-the-whole-cohort-before-grading).
  Confirm the response inventory, order and deployment across all four
  issues. No model connection is needed.
- Select tests from the draft alone, before using the review reply.
  Follow the [ordinary test rule](../ordinary-tests/README.md). For
  each changed `src/Path.php`, check the tracked `tests/PathTest.php`.
  These six drafts each changed one file. Pair it with the unchanged
  `src/Console/Command/FixCommand.php` control. Do not silently drop a
  file or add a replacement if the two-target rule cannot be satisfied.
- Run the original and the draft in separate disposable checkouts of
  the same base with no network. Do not apply publisher tests. Require
  the original suite to pass and match case identities, runner version,
  exit status and reported counts before interpreting the comparison.
- Give the prospective review only fixed labels, source paths already
  in that draft and numeric counts. Never include a test name, exception
  text, log or publisher verdict. A rejected draft keeps its original
  review request. A changed final edit requires its own test run.
- In the [missing-file control](controls.json) one file was absent on
  both checkouts. With a one-millisecond deadline in a separate control,
  the other file timed out on both with exit status 124. Neither control
  qualified as a clean run. The actual draft checks used 45 seconds per file.

The first replay exposed that a generic inconclusive label hid reported
errors. The revised summary reports errors separately. All three raw
replays matched byte for byte. The two revised runs also produced matching
prospective review request hashes. Removing the inserted summary restored
each original request. The [SWE-bench evaluation guide](https://www.swebench.com/SWE-bench/guides/evaluation/)
describes publisher evaluation. The distinction between intermediate
actions and final outcomes also matters in [agent evaluations](https://www.anthropic.com/research/demystifying-evals-for-ai-agents).

## Reproduce

From the checkout root, check the [plan](plan.json), [observations](observations.json)
and controls against the original published study without a model or Docker.

```sh
python -m pytest -q tests/test_replay_muse_drafts.py
```

For full replay use this study's revision, the private installed-study
inputs and the [qualified publisher environments](../../../../docs/muse-transfer.md#replay-privately).
Keep one runtime declaration per issue at `<runtimes>/<issue-id>/runtime.json`.
Use a fresh private destination under the checkout's ignored `.venv`.
Keep the model identifier, source archives, requests, replies and logs private.

```powershell
$inputs = @(
    '--sessions', $sessions, '--archives', $archives, '--model-file', $modelFile,
    '--package', $package, '--installed', $installed, '--parquet', $dataset, '--json'
)
python tools/replay_muse_drafts.py @inputs plan
```

Check the proposed plan against the linked file, including the implementation,
patches, test runners, both arms and every rejection. For this exact plan run

```powershell
python tools/replay_muse_drafts.py @inputs run `
    --expect-plan 9d8c0919dbd52d485763d4f2e8d77f51d9620af8848f9fb3f22f09618c1027ea `
    --runtimes $runtimes --output $output
```

The expected observations digest is
`83107d500dacdd5745074836ffa4771fcfc7f2325430ce338c87db61ea0e83ab`.
Both digests use sorted, compact UTF-8 JSON. Repeat with a fresh destination.
An incomplete execution or disagreement requires investigation. Preserve
the original allocation and all attempts. The replay has no model transport.
