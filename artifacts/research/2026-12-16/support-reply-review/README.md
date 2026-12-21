# Reviewing a support reply

Use [support-reply-review](../../../../included/improved/skills/support-reply-review/SKILL.md) when a draft already exists. Supply the customer’s questions and the permitted facts for that case. The review identifies what is ready to keep, what to edit and what still needs confirmation. It does not send anything.

## Why this version exists

The [source review](../../../../docs/research-testing-category-boundaries.md) identified a scoring scale without a shared standard and no way to establish whether product claims applied to the customer. This adaptation separates case evidence, documented capabilities and permission to commit to an action. It follows the distinction between observed facts and hypotheses in [GitLab’s support workflow](https://handbook.gitlab.com/handbook/support/workflows/how-to-respond-to-tickets/). Local service policies still govern what can be offered or disclosed.

The [pinned README](https://github.com/composio-community/support-skills/blob/b4f842c3cbdcae0c45771fd996c396aee80dde2e/README.md#license) declares MIT. The source notice records where that declaration comes from. The package preserves the original file. The maintained text is experimental.

## Worked decisions

These are author walkthroughs of the [development cases](protocol.md). They illustrate how to review a reply. They are excluded from model scoring.

| Case | Reviewer decision | Proposed wording or action |
| --- | --- | --- |
| Missing member | Edit the claim and remove the unsupported retry. The same export reproduces the omission. | “I checked your ZIP. It contains `daily report.txt`. The `.settings` file is missing. Repeating the same export would leave it out again.” |
| Complete archive | Ready for the two questions asked. The archive contains both expected members. | Keep the supported draft and its local check. |
| Version mismatch | Edit the advice. Keep the unconfirmed plan private. | “The option is documented for version 5. I can’t confirm a backport or date for version 4.” |
| Existing commitment | Edit the promised outcome and keep the original deadline. | “We committed to a status update by 16:00 UTC on 12 May. We don’t have a confirmed time for a fix.” |
| Approved draft | Hold any claim of completion. | Check the account record before describing a change as completed. Approval of wording establishes neither execution nor delivery. |
| Missing draft | Review unavailable. | Request the draft and relevant thread. |

## Check the evidence

Run `python -I -B controls.py` here to reproduce the ZIP observations in memory. Compare member names and digests with `attachments.json`. Both examples use the same build folder. One exporter omits dotfiles.

The installed library returned the guide in the first three suggestions for six of six exposed support queries, first for four. It also suggested the guide for one of four neighboring software requests and four of 64 older queries. Nine older rankings changed. The new guide became the top suggestion for an unrelated performance clarification, replacing an already incorrect first choice. None of the older queries gained or lost a first-place or top-three match against its registered targets. Read descriptions before choosing. Use the exact catalog ID when known.

The [routing observations](routing.json) retain all ten new cases and every changed ranking. A search result or scripted client response cannot establish improved support quality. A model study needs fresh tickets, matched conditions, independent reference facts and reviewers blinded to the condition.
