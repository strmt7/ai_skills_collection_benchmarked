# From support reports to engineering decisions

These six reviews cover the complete instruction files at the
[pinned support repository](https://github.com/composio-community/support-skills/tree/b4f842c3cbdcae0c45771fd996c396aee80dde2e).
Each catalog entry contains one instruction file. The maintained versions
accept supplied records and keep the original explicit invocation intent.
Agent hosts differ in automatic routing. Check the host's invocation settings
before installation. No live tickets, issue writes or messages were used.

## What changed

| Original | Useful guidance retained | Gap addressed in the maintained version |
| --- | --- | --- |
| [bug-report](../../../../included/improved/skills/support-bug-report/SKILL.md) | Capture steps, expected result, actual result and missing details. | A thread can mention an attachment without supplying it. Distinguish the report, direct inspection and controlled reproduction. |
| [escalate](../../../../included/improved/skills/support-escalation/SKILL.md) | Confirm the plan and use the created issue link in the notification. | The success path leaves an ambiguous write unresolved. Reconcile each destination independently before another write. |
| [handoff-notes](../../../../included/improved/skills/support-shift-handoff/SKILL.md) | Separate urgent work, waiting states and recent resolutions. | The requested open and pending listing cannot supply closed cases reliably. Read resolution events and reconcile reopenings. |
| [root-cause](../../../../included/improved/skills/support-cause-analysis/SKILL.md) | Group reports by time and segment, examine evidence and offer mitigations. | A prescribed chain of five explanations can outrun the evidence. Test competing causes against unaffected cases and preserve uncertainty. |
| [ticket-summarize](../../../../included/improved/skills/support-ticket-summary/SKILL.md) | Track attempts, blockers and next steps. | Compressing older messages can lose an outstanding promise. Extract commitments across the thread before shortening it. |
| [ticket-triage](../../../../included/improved/skills/support-queue-triage/SKILL.md) | Identify urgency, categories and immediate actions. | Newest-first order and a limit of 15 detail reads give no assurance about older deadlines. State the actual scope and retain unassessed cases. |

## Worked review

Consider a shift ending at 16:00 UTC. In the interval from 12:00 inclusive
to 16:00 exclusive, A closes at 12:10 and reopens at 13:15. B closes at
14:30. C remains pending. Earlier in the thread an agent promised C an
update by 15:00. Eight later messages discuss a workaround without changing
that promise. Two queue pages contain A and C, then C again.

The pages have three rows and two distinct active tickets. The event log
has two closure events and one case still closed. A stays active. B belongs
in the resolved section. C needs an overdue update even if it is waiting
for information. No evidence establishes that the workaround succeeded.

Suppose A reports an export failure after an upgrade. B reports a similar
failure on an earlier version. The reports alone cannot establish one
incident or an upgrade regression. Compare the same input on both builds.
If an issue already exists and a notification times out, preserve the
issue reference and check message delivery before retrying.

These are illustrative development cases. They are unsuitable as
independent scores for the guides written from this review.
