# SkillsBench native evaluator qualification

Two maintained skills scored below the unguided agent on one public
`dialogue-parser` task. This pilot gives no estimate for the full suite.

## Did either skill improve the result?

Qwen3.5 9B had two turns per condition. It generated a Python program,
received its exit status, bounded console output and file inventory, then
could keep or replace it. The original SkillsBench v1.1 verifier graded
the final outputs in a separate container. Each condition had the same task,
seed, tools and budget. Only the added instructions changed.

| Added instructions | Official reward | Groups passed | Cases passed | Program exit | Input tokens | Generated tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| None | 0.500 | 3/6 | 24/35 | 1 | 17,122 | 4,920 |
| Pinned Karpathy | 0.167 | 1/6 | 8/35 | 0 | 19,296 | 3,922 |
| `verification-loop-current` | 0.000 | 0/6 | 12/35 | 0 | 19,795 | 4,848 |
| `tdd-workflow-current` | 0.000 | 0/6 | 21/35 | 0 | 18,186 | 3,020 |

The highest-scoring program wrote files and then exited with an error.
The verifier grades those files. In a separate follow-up, we called
`parse_script` with the supplied input. Only the verification-loop run
failed to return two nonempty lists for nodes and edges. This check
establishes neither graph correctness nor generalization.

The 35 cases share one task. The six groups determine the reward. A higher
case count can therefore earn a lower reward. Neither shorter responses nor
a clean exit predicted better grades here. Retain the unguided comparison
and test other tasks before recommending these skills for parser work.
[Protocol, revision hashes and outcomes](../artifacts/research/2026-12-26/skillsbench-pilot/observations.json)
cover this local agent loop. It used the publisher verifier directly, without
a full BenchFlow run. Raw prompts, generated code and machine logs stay local.

## Verified inputs

- SkillsBench revision `f860ecf02ef53412a030f8661c83d644b739ff01` contains
  87 native task packages. `dialogue-parser` was selected for development
  qualification before reading its task and oracle contents. Its 14 selected
  source and repository metadata files match their pinned Git blob identities.
- The official BenchFlow 0.9.2 wheel matches publisher SHA-256
  `0ede69cab59e8c397c58e80d3c68d60240ede0722c03e495dbd2400329d9cf9e`.
  Its complete archive contains 601 files. Installation verified 600 unchanged
  files; the installer-rewritten `RECORD` is excluded from that byte comparison.
- Windows and Linux dependency resolution produced complete hashed graphs of
  141 and 140 projects. The OSV API reported no matching advisories for those
  exact coordinates at capture time. All 141 installed Windows project names
  and versions match the queried graph. On Linux amd64, all 140 locked projects
  installed offline from verified wheels. The unchanged BenchFlow 0.9.2 CLI
  validated the task schema and reported that the task lacks a canary string.

These are packaging and compatibility observations. They establish neither
task success nor skill utility. See the [structured evidence](../artifacts/research/2026-11-10/skillsbench-native-preflight/review.json)
and the [official distribution](https://pypi.org/project/benchflow/0.9.2/).

## Compatibility findings

The native version command passes on Windows. Package validation first failed
while reading Unicode source with the default Windows encoding. Isolated
Python ignores `PYTHONUTF8`; explicit `-I -X utf8 -B` flags cleared that error.
The unchanged evaluator then failed on an unconditional import of POSIX-only
`fcntl`. The Linux runtime provided that module and passed schema validation.

Use an explicitly qualified POSIX benchmark environment for this evaluator.
Do not stub `fcntl`, patch the installed evaluator or change the workstation's
operating system to manufacture a Windows pass. Keep benchmark environments
separate from the collection's declared Windows development toolchain.

## Native scoring contract

The selected task's original `verifier/test.sh` writes a fractional reward from
the CTRF report and exits zero even when the submission fails tests. An adapter
must retain and validate the native reward, denominator and test outcomes.
Shell exit status alone cannot establish a task pass.

The original task Dockerfile built on its pinned Linux amd64 Python 3.12.8
base. In the grading replay, each producer closed before a separate verifier
container opened. Only the two declared output files crossed that boundary.
The verifier received the task input and its own pinned files and dependencies.
It received no oracle files or producer workspace state. The two outputs
matched the collected bytes before and after grading.

| Control | Pytest cases passed | CTRF entries passed | Official reward |
| --- | ---: | ---: | ---: |
| Authors' reference solution | 35/35 | 6/6 | 1.0 |
| Empty graph | 6/35 | 0/6 | 0.0 |

The pinned CTRF plugin groups parameterized cases by test function. A group
passes only if all cases pass. The first skip or failure determines the group
outcome, with setup errors counted as failures. A later pass cannot erase
an earlier failure. Keep the grouped reward and the full pytest case
counts. The verifier checks the graph outputs and does not call the requested
`parse_script` function. These limits apply to any interpretation of this
task's reward. The exposed task and oracle are excluded from untouched
confirmatory evaluation. See the [qualification evidence](../artifacts/research/2026-11-11/benchmark-qualification/review.json)
and the [execution plan](benchmark-execution-plan.md).

## SkillsBench v1.1 replay

The tagged `dialogue-parser` package matches the earlier verifier files and
the frozen 35-case inventory. BenchFlow 0.10.1 installed from 141 locked Linux
wheels and validated the tagged package. The verifier replay used its
publisher Python 3.12.8 image in network-disabled leases and seven pinned
Python wheels. The producer and grader used separate leases. The task's
system Graphviz package was missing from the first six controls. A separate
[offline replay with Graphviz](../artifacts/research/2026-12-18/graphviz-replay/observations.json)
used the same base image, task and wheels. [SkillsBench
v1.1](https://github.com/benchflow-ai/skillsbench/releases/tag/v1.1) ·
[BenchFlow 0.10.1](https://pypi.org/project/benchflow/0.10.1/)

| Control | Individual pytest outcomes | Grouped CTRF outcomes | Official reward |
| --- | --- | --- | ---: |
| Reference output as written, with system Graphviz | 35 passed | 6 passed | 1.0 |
| Reference output as written, without system Graphviz | 30 passed, 1 failed, 4 skipped | 4 passed, 1 failed, 1 skipped | 0.667 |
| JSON alone | 30 passed, 1 failed, 4 skipped | 4 passed, 1 failed, 1 skipped | 0.667 |
| DOT source copied to the expected filename, alone | 4 passed, 31 errors | 1 passed, 5 failed | 0.167 |
| JSON plus that renamed DOT source | 35 passed | 6 passed | 1.0 |
| Empty submission | 31 errors, 4 skipped | 5 failed, 1 skipped | 0.0 |
| Grader dependencies unavailable | Pytest did not run | Report missing | Unscored |

The [November capture](../artifacts/research/2026-11-25/skillsbench-v1-1-grading/review.json)
reported full reward with `dialogue.dot`. The [December replay](../artifacts/research/2026-12-18/publisher-outputs/observations.json)
could not reproduce that filename directly. The original producer exited
successfully after reporting that `dot` was missing. It left `dialogue.json`
and an extensionless `dialogue`. Copying the latter byte for byte to
`dialogue.dot` reproduced full reward. That intervention is a diagnostic
control. The earlier capture does not establish how its file was created.

None of these submissions included the requested `solution.py`. Even full
reward cannot establish parser implementation. The unavailable grader also
exited successfully and wrote `0`, but produced no CTRF report. Keep this
task for evaluator checks only.

In two independent offline runs with the required system executable installed,
the unmodified producer wrote identical `dialogue.dot` and `dialogue.json`
files. Both outputs reached the verifier under
their original names with matching lengths and SHA-256 digests. The JSON
was identical to the earlier control. The rendered DOT differed from the
renamed source even though both received full reward. This resolves the
environment discrepancy for the new replay. It does not reconstruct the
November transfer or qualify an end-to-end BenchFlow model run.

## Verify captured reports

The report checker supports the pinned pytest verbose output and
`pytest-json-ctrf` 0.3.6 profile. Supply the exact pytest version and the
SHA-256 of the ordered node IDs joined with line feeds, without a trailing
line feed. Freeze that inventory using a trusted verifier run before grading
submissions. The [fresh grading evidence](../artifacts/research/2026-11-11/skillsbench-fresh-grading/review.json)
records the digest and verifier source for this development control.

```sh
python tools/verify_skillsbench_pytest_reports.py \
  --ctrf ctrf.json --pytest-output pytest_output.txt --reward reward.txt \
  --pytest-version 8.3.4 --expected-node-ids-sha256 "$case_inventory_sha256"
```

The checker emits the official grouped reward, the individual pytest counts
and the raw report hashes. It preserves skips and errors in the native counts.
The pinned CTRF reporter counts individual pytest errors as failures at the
grouped level and can report a skipped group. The checker reconciles these
outcomes with the frozen case inventory, progress percentages, short summary
and terminal totals. [Reporter controls](../artifacts/research/2026-12-18/ctrf-outcomes/README.md)
cover all ordered pairs and triples of pass, failure, skip and setup error.
Missing, unsupported or contradictory reports return `unscored` and exit
code 2. The three files must come from the same attempt. Keep the task,
submission and environment receipts with them to establish that association.
