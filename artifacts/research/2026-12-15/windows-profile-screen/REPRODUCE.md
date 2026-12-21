# Windows baseline and explicit activation checks

These checks use a local scripted responder with the official Windows client. They do not run a model. Keep the executable, raw captures and paths private. Use the [controller guide](../../../../docs/native-benchmark-controller.md#check-the-baseline-for-unrelated-skills) to qualify a fresh anonymous context, then verify the context before and after the checks.

## Screen the environment

1. Set `$output` to the verified context directory. Run the discovery check without a profile first. Preserve all three listings through the aggregate report. The temporary client data is removed when discovery finishes.
2. Repeat with `--signin-home` and an absolute directory. Use a disposable empty directory, then separate directories with an empty global instruction file, a top-level rules file or a regular file in the skills directory. Run one check with a nonexistent directory. Do not edit any actual user profile.
3. Compare the anonymous counts across cases and the reported profile observations. The directory check deliberately stops at the first entry. It does not interpret the contents or count the entry as an active skill. A global instruction file blocks the proposed environment independently of the anonymous counts.
4. Repeat with an older qualification whose recorded tool hashes differ. Require exit 1 and `ContextSourcesChanged` when the underlying record is otherwise readable. Recreate the context separately. Do not overwrite or relabel the old evidence.
5. For the request controls omit both `--signin-home` and `--check-discovery`. Inspect the matched requests, distinct sessions and outside counts. A passing request control can coexist with a failed empty-baseline check.

## Check explicit activation

Use both 37-skill packages identified in `activation.json`. For each layout set `$archive` to its absolute ZIP path and run the complete entrypoint comparison.

```powershell
./dev.ps1 python tools/qualify_package_activation.py --qualification $output --archive $archive --json
if ($LASTEXITCODE) { throw "Activation comparison failed." }
```

Check each reported name, size and digest against the exact entrypoint under `.agents/skills` in the archive. The direct archive exposes individual skills. The library comparison covers its router only. Each run includes two startup requests, then two requests per selected entrypoint with opposite activation settings. The enabled request must add precisely the installed wrapper. Session counts apply within a run.

The first direct run failed. The old diagnostic could not distinguish a changed prefix from a missing or incorrect wrapper. Three separate single-name retries passed with disabled requests first. These retries cannot identify the original failing pair or establish that a full run is reliable. The reports in `activation.json` preserve both stages. Use the same selection and order for reproduction, retain every failure and never combine partial runs into a complete result.

The package source is a private development tree. Rebuild both packages on any proposed public revision. Repeat all checks after source or client changes. This study does not demonstrate automatic selection, use of the underlying instructions, login availability, task completion or a clean trial boundary.
