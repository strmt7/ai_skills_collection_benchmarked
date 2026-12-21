---
name: support-ticket-summary
description: Use only on explicit request. Summarize one support ticket thread for an internal reader. Reconstruct the timeline, outstanding promises, failed steps and next owner.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Summarize one support thread

Use only on explicit request.

Produce an internal summary for the next person handling the ticket.
Use the supplied thread or an authorized read of the specified ticket.
State the last event covered and identify missing history or attachments.

## Reconstruct the state before shortening the thread

1. Order messages and status changes by event time. Retain the original
   reference for each material event. If order is uncertain, say which
   events conflict. Count a quoted reply once.
2. Track the customer's goal, constraints and open questions. Record
   proposed actions separately from attempts and verified outcomes.
3. Scan the entire available history for commitments, deadlines and
   changes of owner. Keep older promises until an explicit change or
   evidence of completion supersedes them.
4. Compare the latest message with the recorded status. A closed ticket
   followed by a report of recurrence needs review. A failed workaround
   belongs in the summary even if someone proposed it again.

## Make the next action clear

Open with the present impact and next decision in one or two sentences.
Then give the shortest timeline that explains the decision, what was
tried, what remains blocked and who owes the next action by when.
Use absolute times with zones when known. Distinguish a promised update
from a promised fix. If a commitment lacks an owner, flag the gap.

For example, an early promise to update by Friday survives a later
“thanks” unless the customer or team explicitly changed the agreement.
Keep internal links and deliberation out of any customer-facing excerpt.
A summary does not change ticket state or fulfill a promise.
