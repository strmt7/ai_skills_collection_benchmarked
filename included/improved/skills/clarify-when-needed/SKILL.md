---
name: clarify-when-needed
description: Resolve consequential missing requirements during an agent task without repeatedly asking about choices that existing evidence or user authorization already settles.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  source-commit: e8cc5baf9329ccb491bfa200e82eacbac83b1ead
  revision-status: experimental-unbenchmarked
---

# Clarify when needed

## Identify the decision (`identify-decision`)

Start with the supplied request and earlier decisions. Apply any
choice the user already settled. For a remaining ambiguity, compare
two plausible outcomes. Ask only if the answer could materially change
the deliverable or its consequences and available evidence cannot
settle the question.

For example, “update the default” could mean new projects only or
all existing projects at their next launch. Check whether the request
already specifies migration. If it does not, identify the affected
users and ask only about that difference when a decision is needed.

With text alone, stop at the supported interpretation, a reversible
assumption or the unanswered question. Separate what the user must
choose from what a project check could establish. Do not claim to
have inspected the project or taken action.

## When additional evidence is available

When permitted, check project instructions and relevant local evidence
before asking. Separate missing facts from missing permission. The user
may have authorized a change without saying which target to update.
Do not infer permission beyond its actual scope.

Ask when a consequential choice remains genuinely unresolved and the available
context does not support a reasonable decision. Explain the missing decision and
why it matters. Ask the smallest useful set of self-contained questions;
offer concise choices only when they help and allow a different answer.
Do not ask for facts that a proportionate read-only inspection can establish.

For ordinary, reversible implementation choices, use the request and project
evidence to choose a reasonable default, then state any material assumption.
Honor explicit user preferences, prior authorizations and any stricter approval
requirements. Avoid repeating a question already answered in the session.

When an answer is required, do not perform work that depends on it until the
answer arrives. Continue authorized independent work where possible. An elapsed
timeout, an unanswered question or a preselected option is not an answer or
approval. If the interaction cannot wait, report the missing decision and the
completed independent work. When clarification is optional, do not turn it into
a gate. Proceed using the stated reasonable assumption.

Report what was done, the decisions or assumptions that matter, and any
remaining uncertainty. Do not claim a decision was made by the user when it was
inferred, or that an action succeeded without checking its result.
