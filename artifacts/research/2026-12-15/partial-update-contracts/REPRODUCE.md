# Verify partial updates and response contracts

These are local examples and framework controls. They measure neither model performance nor live database behavior. The original source packages stay in the catalog. For [Pydantic](https://pydantic.dev/docs/validation/latest/api/pydantic/base_model/) check the validation and copy APIs. For [FastAPI](https://fastapi.tiangolo.com/tutorial/body-updates/) check how supplied keys are selected.

## Run on Windows x64

Use an isolated environment outside the checkout for each Python patch listed in `controls.json`. From the repository root or the root of either extracted package, use the following PowerShell commands. Set `$study` to the absolute path of this directory and `$python` to the selected environment's Python executable.

```powershell
& $python -I -m pip install --only-binary=:all: --require-hashes -r "$study/requirements.lock"
if ($LASTEXITCODE) { throw "Installation failed" }
& $python -I -m pip check
if ($LASTEXITCODE) { throw "Dependency conflict" }
& $python -I -B "$study/verify.py"
if ($LASTEXITCODE) { throw "Contract verification failed" }
```

The example root defaults to `included/improved/skills` under the current directory. For another installation, point `EXAMPLE_ROOT` at that installation's equivalent directory. No database or running server is required. The dependency lock applies only to this study.

## Interpret the results

The nine test methods were written before the example implementations. They check public values, rejection behavior, persisted state in a test app and the served schema. The tests use author-defined examples and must stay outside the scored task pool.

`verify.py` compares the framework observations with the recorded version, runs all nine tests, applies four individual edits to temporary copies and checks that each triggers its intended assertion. It then repeats the clean run. A different Python patch or different framework behavior requires a fresh review.

`controls.json` records clean installed runs on each layout and the counterexamples tried on temporary copies of the original examples. `delivery.json` records offline discovery and scripted request checks. The scripted client did not select a skill or solve a task. Rebuild and repeat discovery on a published source revision before distribution.
