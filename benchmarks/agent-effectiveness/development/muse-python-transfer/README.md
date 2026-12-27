# Does the installed Python guide help on different tasks?

This development comparison uses the [same EvalPlus selection rule](../../../../docs/evalplus.md)
on the next group of problems. It measures the effect of providing a
specific installed guide. It does not test discovery or count toward
confirmation.

## Fixed before inspecting the new assignments

1. Use the same two [pinned archives](../../../../tools/_evalplus_pilot.py).
   Keep the existing prompt filter and ID order. Take ranks 13 through
   24 from each of HumanEval+ and MBPP+. Check IDs and exact prompt
   bytes against previous development exposures. Stop on overlap.
   Do not substitute other tasks or use model outcomes for selection.
2. Build the single maintained `python-ordered-work` package from
   [1a775a53](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/1a775a53cca98aad1520cf370e5a2e2a6c0d44fd).
   Verify its installed files, rebuilt manifest and linked instructions.
   Provide the entrypoint and linked guide together in the guided
   request. Include neither in the baseline. Both receive the same
   original task and code-only module instruction. Neither gets a
   repository, tools, linked references or feedback.
3. Alternate the two datasets and reverse which condition goes
   first after each pair within a dataset. Start HumanEval+ without
   guidance and MBPP+ with guidance. Use one fresh user message and
   the same Muse deployment, high reasoning setting (`xhigh`) and
   4,096-token output budget. Collect all 48 replies before scoring.
   Retain truncations and interrupted attempts. No answer retries.
4. Qualify the route on a separate control. Check reference and invalid
   submissions for each dataset in the isolated publisher environment.
   Record cache counts, profile stability and response identities. Do not
   infer server-side erasure from distinct requests.
5. The primary metric is one response passing both native splits after
   [publisher extraction](https://github.com/evalplus/evalplus/tree/v0.3.1).
   Report the raw submission and base split separately. Keep every pair
   in its original dataset. Report both rates, wins, losses, ties and
   missing results. An infrastructure failure remains unresolved.
   A failed solution counts against its condition.
6. Advance this delivery method to a larger development study only if
   both datasets are complete, neither has a net loss on the primary
   metric, at least one improves and neither loses raw extended passes
   overall. This screening rule cannot establish a significant gain.
   Keep the guide experimental regardless of the outcome.

The [EvalPlus study](https://arxiv.org/abs/2305.01210) motivates checking
additional cases. [LiveCodeBench](https://arxiv.org/abs/2403.07974)
highlights a separate limitation. Prior training exposure to public
problems is unknown, even when no earlier local trial used their IDs.
