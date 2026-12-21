# Analyze a PBT-Bench comparison

Use this offline tool to check the [problem list](../data/pbtbench_frame.json)
and compare normalized results from three matched agent configurations. It
does not run an agent, launch the publisher's harness or certify a score.

## Check the problem list

From the repository root, run

```sh
python tools/analyze_pbtbench.py --check --json
```

The pinned [PBT-Bench revision](https://github.com/ElliotXinqiWang/PBTbench/tree/30f586d991d87421ea761b04debb2d8260abbc9d)
has 100 problems across 40 libraries. Each problem has one to four injected
faults, for a total of 365. The check verifies the metadata digest and
reconstructs the exact [canonical order](https://github.com/ElliotXinqiWang/PBTbench/blob/30f586d991d87421ea761b04debb2d8260abbc9d/experiments/problem_list_100.txt).
The 900 assignments are planned slots. No results ship with this command.

To check the library and fault counts independently, save the
[recursive Git tree](https://api.github.com/repos/ElliotXinqiWang/PBTbench/git/trees/30f586d991d87421ea761b04debb2d8260abbc9d?recursive=1)
as JSON outside the checkout. Add `--publisher-tree path/to/tree.json`.
This compares the revision and the full inventory of paths, modes and
object IDs. A truncated response cannot pass. It reads no task contents.

## Supply normalized results

Use `--observations path/to/observations.json` only with a separately
reviewed protocol and collection of native receipts. Keep the claim tied
to one model, configuration, skill revision and evaluation environment.
Preserve the complete raw observations, timings, token counts, exclusions
and scores separately. Never give subjects the grading materials.

The JSON object has exactly three fields. Set `protocol_sha256` to the digest
of the frozen protocol and `frame_sha256` to the digest printed by the
check. Supply an `observations` array with one record per problem, run and
arm. Use lowercase SHA-256 hex strings throughout.

| Record field | Required value |
| --- | --- |
| `problem` | Exact canonical ID |
| `run` | Integer 1, 2 or 3, paired across arms |
| `arm` | `ordinary`, `karpathy` or `maintained` |
| `receipt_sha256` | Digest of a unique assignment receipt, including a disposition for an unexecuted slot |
| `status` | `scored`, `setup_error`, `timeout`, `measurement_error` or `not_run` |
| `detected` | For scored runs, the array of distinct one-based fault numbers found. Otherwise `null` |

A scored run with zero detections uses `[]`. Map independently established
model failures according to the frozen protocol. Never relabel a measured
failure as missing. Keep the publisher's original timeout verdict alongside
the incomplete disposition used here. The analyzer checks structure and
arithmetic. It cannot authenticate receipts or determine whether the
experiment met its protocol.

## Interpret the output

Recall is the share of a problem's faults detected in a run. The analysis
gives equal weight to all three runs of each problem and equal weight to
each problem. It reports the maintained arm minus each reference in recall
units. A difference of 0.05 means five percentage points.

Equal recall can hide a regression. If a guide helps detect fault 2 but
misses fault 1 previously caught by the reference, recall stays flat.
Check `paired_fault_counts` for each reference and cohort. The example
adds one to both `maintained_only` and `reference_only`. The remaining
faults count toward `both` or `neither` according to which tests caught them.
If either result is missing, every fault in that pair is `unobserved`.

The five counts sum to 1,095 for each full comparison, one observation per
fault per repeat. Problems with more faults contribute more observations.
Use these counts to investigate tradeoffs. Keep the problem-weighted recall
difference as the primary estimate and account for repeated observations
when assessing uncertainty.

For complete comparisons, the 95% percentile intervals use 10,000 paired
bootstrap samples with seed 260515229. Runs stay together. The problem
interval resamples problems. The library interval resamples entire libraries
and divides each resampled total by the number of problems drawn. Compare
the two to see how much related problems affect uncertainty. These are
descriptive intervals without adjustment for multiple comparisons.

If a run is missing, its possible recall ranges from zero to one. The
affected contrast reports bounds over the full planned sample and omits
the point estimate and intervals. Other complete comparisons remain usable.
The separate 96-problem analysis removes four Marshmallow problems because
[earlier work](../artifacts/research/2026-12-14/testgeneval-marshmallow-qwen35/review.json)
used that library. Other task exposure still needs review.

## Limits and attribution

The [publisher's datasheet](https://github.com/ElliotXinqiWang/PBTbench/blob/30f586d991d87421ea761b04debb2d8260abbc9d/DATASHEET.md)
describes the scope. The three instruction arms here are a proposed
collection experiment. They differ from the publisher's prompt comparison.
The [upstream Codex launcher](https://github.com/ElliotXinqiWang/PBTbench/blob/30f586d991d87421ea761b04debb2d8260abbc9d/eval/run_codex.py)
uses OpenRouter. It cannot serve as this project's official signed-in
comparison. The [subject policy](benchmark-subject-policy.md) applies before
any live experiment.

The metadata adapts [PBT-Bench](https://arxiv.org/abs/2605.15229) by Lucas
Jing, Xinqi Wang, Liao Zhang and Simon S. Du under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
We retained the official ID order, mapped IDs to libraries and counted
numbered fault patches. No endorsement is implied. See the
[publisher's data license](https://github.com/ElliotXinqiWang/PBTbench/blob/30f586d991d87421ea761b04debb2d8260abbc9d/LICENSE-DATA).
