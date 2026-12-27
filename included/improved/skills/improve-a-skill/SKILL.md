---
name: improve-a-skill
description: Revise a reusable agent skill after misrouting, failed work or inconsistent results. Use to identify a recurring mistake, test a small change on fresh work and decide whether to keep it. For a review without edits, stop after diagnosis.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  revision-status: experimental-unbenchmarked
---

# Improve a skill

Start with the user's success condition. Preserve the current version and
any work already in progress. Edit only a writable copy when the source
is locked. Use one session and stay within the user’s permissions.

## Locate the first wrong decision

Compare a failure with a nearby success. Reconstruct what the agent
could see at the time. Identify the earliest choice that would have
changed the outcome. If only one example exists, label the explanation
tentative and look for a counterexample.

| What happened | What to check first |
|---|---|
| The skill never appeared | Load the installed package. Verify its metadata, paths, discovery scope and required files. |
| A different skill won | Compare descriptions against both a matching request and a similar request outside the scope. |
| The right skill lacked a required input | Check the available data, tools and permissions. Fix the handoff or state what is missing. |
| The agent followed the advice and still failed | Find the assumption that broke. Check a working case where that assumption holds. |
| The output looked plausible but failed in use | Check the delivered artifact with its actual consumer. Verify that the check ran on the final version. |

Fix the cause at its source. A broken installer calls for an installer
fix. A rule for interpreting results belongs near the decision that
uses it. Keep examples and long reference material out of the activation
description.

## Change one decision

Write a prediction before editing. Name the behavior that should improve,
a situation where the change could hurt and the observation that would
disprove the diagnosis. Choose the smallest coherent revision. Include
the condition, action and observable check. Remove advice that conflicts
with it.

For example, an export guide might say to compare the number of records
before and after a conversion. That misses a dropped row replaced by a
duplicate. If the format promises stable keys, compare how often each
key occurs on both sides. If the export deliberately groups rows,
check the promised groups instead. Applying either rule everywhere would
reject valid work.

## Decide whether to keep it

1. Load the packaged copy in the intended environment. Check required
   resources and exercise the changed path. Reproduce the original
   failure and repeat the nearby success. These checks guide development.
2. Before claiming broader benefit, freeze the revision and select fresh,
   independently defined tasks. Keep the tasks, expected answers, private
   paths and grader details out of the skill. Reserve related variants
   together. Keep any task used for tuning out of confirmation.
3. Compare the same model with and without the guide under equal conditions
   and fresh contexts. Decide on scoring, order, stopping and exclusions
   before collecting responses. Preserve every attempt and inspect losses
   as closely as wins. Count missing evidence separately.
4. Keep a change only for the behavior the evidence supports. Restore the
   prior version if the change breaks a protected case. If the check is
   unavailable or inconclusive, label the revision experimental. Stop
   when the agreed checks are met, the budget is spent or no new evidence
   would distinguish the remaining explanations.

Report the change, observed results, remaining uncertainty and how to
revert. Keep raw task data and private traces out of shared summaries.
