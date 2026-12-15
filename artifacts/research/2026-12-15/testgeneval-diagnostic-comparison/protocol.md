# Localizing a reported failure in a submitted draft

## Question

Does showing nearby submitted lines alongside the numeric diagnostic
improve first-failure repair? The prior development study found that edits
often left the function containing the reported line unchanged. An edit
elsewhere may be correct. Location is never a scoring rule.
Does a short diagnostic procedure help beyond either ordinary prompting or
the Karpathy-derived instructions? No new tasks are sampled. The four public
TestGenEval development tasks, their unguided drafts and diagnostics have
already been observed. This is a local study of revision, outside the
publisher's grading protocol. Never use these outcomes as confirmation.

## Assignment

Use all four original unguided drafts from the second generation study.
Reconstruct the original project and task prompt. Replace only its final
output directive with the repair request, the raw complete draft, the bounded
diagnostic record and one exact replacement directive. Avoid solutions, expected patches
and hidden outcomes. Cross three system messages (0 ordinary, K Karpathy,
R experimental) with the numeric report (N) or the same report including
a source excerpt (L). The excerpt adds the first failure line and up to two
lines before and after it, including original indentation. Use only text
from the verified draft, with the original one-based line numbers. Verify
that each N request reproduces its earlier E request byte for byte. Remove
the excerpt from L and require byte parity in all remaining message content.
Rotate order with each project. One cold stateless request per slot. Keep
the model digest, seed, sampling, context, maximum output of 4096 tokens,
240-second request limit and absence of tools fixed within project. Do not
retry. Retain all 24 attempts, input and output tokens, finish reasons and
timings. Collect and verify all predictions before executing any of them.

## Scoring

The response must be a single closed Python fence. An edit must identify exactly one whole-line span in the original
file and supply its replacement. No fuzzy matching or automatic repairs.
Invalid output is a failed attempt. Count provider and measurement failures
as missing and never as a paired win. Run every valid file intact and rerun
the original in the same pinned environment. Compare independent terminal and
phase totals. Collect per-item outcomes under hashed pytest node identities.

The primary measure is a targeted recovery. If the draft ran, the first
reported failing call must pass, the complete set of item identities must
remain, every previously passing item must pass, and no new exclusion or
fixture failure is allowed. If initial collection failed, require collection
and at least one passing item without exclusions or fixture failures. Report
this weaker recovery separately. A clean file requires all selected tests
to pass with no exclusions. Count unmodified outputs, clipped replies and
format failures separately. For each guidance compare L with N. For each
diagnostic compare R with 0 and K. Count wins, losses, ties and missing pairs
by project. Report gross results over four slots and the three executable
drafts separately. No significance claims.

A matching node name and a pass cannot establish the continued strength of
an assertion. Check changed cases for weakened checks and keep independent
defect sensitivity separate. No promotion without independently established
behavioral retention, defect detection and transfer. Task, grader and
observer controls must pass before any measured attempt. Recheck the
execution controls inside each project before scoring its revisions.

## Separate fault check

Preselect one deterministic source change per project from its public code
and a hand-written witness. No mutant or witness is provided to a subject.
Verify that each witness passes before and fails by assertion after injection
and that an unrelated constant control passes both. Use a fresh project for
each file and each version. Record the original source and mutant blob IDs.
Require identical selected identities and no exclusions or fixture failures.
Count only transitions from a passing reference call to a failing call on
that same node. Other failures cannot establish detection. Compare the
transition sets for the starting file and each supplied file. When the
reference fails collection, record detection as unmeasured. This is a
sensitivity probe for these four specific defects, never a mutation score
for the whole project. Report it separately from first-failure recovery.
