# Screened Python transfer study

**The grader passed its controls. Model performance is unmeasured here.**
The study tests whether the same installed Python guide helps on new
[HumanEval+](https://huggingface.co/datasets/evalplus/humanevalplus) and
[MBPP+](https://huggingface.co/datasets/evalplus/mbppplus) sequence tasks.
Only explicit delivery is tested. The publisher cards identify Apache 2.0.
Keep the pinned archives and all model records private.

## What changed

One of the next twelve HumanEval+ ranks was already a grader control.
We applied the full publisher screen first, kept the existing scope filter
and ranked by identifier. Of 53 eligible HumanEval+ tasks and 157 eligible
MBPP+ tasks, the [protocol](../../../../benchmarks/agent-effectiveness/development/muse-python-screened/README.md)
assigns twelve per dataset. All 24 are excluded from final assessment by
both identity and raw prompt fingerprint.

| Native [EvalPlus](https://github.com/evalplus/evalplus) check | HumanEval+ | MBPP+ |
| --- | ---: | ---: |
| Publisher reference passed both splits | 12/12 | 12/12 |
| Empty module failed both splits | 12/12 | 12/12 |

The [control records](controls.json) follow the allocation order within
each dataset, HumanEval first. Each row represents a separate isolated
worker. The case counts describe the publisher inputs. A failure can
stop evaluation early. Receipt hashes bind the retained private evidence.
No reference, test input or solution is included.

## Reproduce the assignment

Keep this directory and the adjacent repository structure intact. Use a
clean copy of [the pre-allocation revision](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/072f980dc55ee73f9add5d7af3014a2d50690658)
as the working directory. Later revisions exclude these tasks. Use Python
with Unicode 16.0.0, PyArrow and the [pinned publisher inputs](../../2026-12-28/publisher-population/README.md#repeat-the-count).
Point `$verify` to this [verifier](verify.py) in the newer checkout.
Supply the same four input paths as for the original inventory.

```powershell
$inputs = @('--evalplus', $evalplus, '--reasoning', $reasoning,
            '--ifeval', $ifeval, '--bigcodebench', $bigcodebench)
python -I -B $verify @inputs
```

Append `--model-file $modelFile` with the approved private model ID to
rebuild all request hashes. The study digest is
`6494f90376fd96d1681758e16a676712b04ebcb5a563c07e2ee3bf06923608f1`.
The verifier runs offline. It checks the original draw, grader code and
installed guide, without invoking Muse or executing submissions. The
protocol requires the complete six-block audit before scoring. Each
task counts once, regardless of repeats.
