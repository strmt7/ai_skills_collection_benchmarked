# What does a strict IFEval pass mean?

Google's [strict evaluator](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval/evaluation_lib.py) checks specific
requirements. It cannot establish that an answer addresses the request.
We tested two fixed replies on all 541 prompts, covering 834 requirements
of 25 types. **No model was involved.**

| Fixed reply | Prompts passing every check | Requirements passing |
|---|---:|---:|
| Empty | 0/541 | 0/834 |
| `12345` | 96/541 (17.74%) | 239/834 (28.66%) |

Some passes are straightforward. A number contains no comma and can be
valid JSON. Others arise when a check cannot decide. For all 31 response
language checks, covering 22 languages, the detector raised an exception.
The [original checker](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval/instructions.py) logs the error and returns
true. In 17 prompts that was the only check.

The numeric reply passed none of the 40 prompts in the two [Muse writing
comparisons](../../../docs/muse-benchmarks.md#ifeval-protocol). Those prompts
exclude language detection. This check cannot estimate a false-positive
rate for Muse. Keep the native grades and report detector errors separately
if expanding the sample. Evaluate usefulness independently before recommending a guide.

## Reproduce the check

Use the [IFEval environment and assets](../../../docs/muse-benchmarks.md#ifeval-protocol).
Add Google's [instruction tests](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval/instructions_test.py) and
[utility tests](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval/instructions_util_test.py) beside `input_data.jsonl`.
From the repository root, run in a fresh process.

```powershell
python tools/check_ifeval_coverage.py --assets $inputs --tokenizers $resources --check --json
```

The command verifies source files, runs 48 publisher tests and checks
the [recorded counts](result.json). Expect 31 detection errors on standard
error for the numeric control. The original code handles each one.

We also ran Google's [command-line grader](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval/evaluation_main.py)
on one JSONL record per original prompt with `"response": "12345"`.
The ordered strict grades matched exactly. To compare, collect
`follow_instruction_list` from each strict output in order. Hash the
UTF-8 bytes of the resulting compact JSON array with no trailing newline
and compare with `numeric_instruction_grades_sha256`.
