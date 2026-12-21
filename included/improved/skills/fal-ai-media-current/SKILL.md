---
name: fal-ai-media-current
description: Plan and verify image, video or audio generation with fal.ai. Inspect the selected model schema, estimate cost, handle queued requests and recover existing jobs without duplicate submissions.
license: MIT
metadata:
  source: affaan-m/ECC
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Work with fal.ai media requests

First distinguish a prompt or cost estimate from permission to submit a
job. If the user wants a plan, stop at the plan. For an existing request,
start with its status. Use an authorized client or configured connector.
Keep credentials, job identifiers and private asset links out of shared
logs and source files.

## Prepare a request

1. Specify the deliverable and acceptance criteria. For images, include
   composition, dimensions and required text. For video, specify duration,
   motion and continuity. For audio, specify timing, pronunciation and
   the intended mix.
2. Check permission for the input assets, voices, likenesses and intended
   distribution. Confirm that providing media to this service is allowed.
   Remove unnecessary identifying metadata. Never upload by default.
3. Inspect the available operations and current endpoint schema. Match the
   actual task, such as editing an image versus creating one. Verify required
   fields, types, units, accepted formats, limits and output structure.
   A field supported by one model may be rejected by another.
4. Calculate the expected total from the relevant pricing unit and quantity,
   including variants. Treat estimates as estimates. If a cost ceiling
   cannot be honored, stop before submission. Keep previews within scope.

## Track the job

Record the endpoint, accepted settings, job ID and submission time privately.
Use the same job for status and result requests. Bound waiting and respect
service retry guidance. If submission times out before a receipt arrives,
check the job history before retrying. An unknown outcome can still incur
a charge. Check the client's automatic retries as well.

For an authorized cancellation, use the operation supported by the active
client and check the final state. Do not promise that cancellation took
effect or reversed a charge. See [a single status check](references/queue.md)
for a JavaScript example.

## Inspect the result

Check for errors even after completion. Read the endpoint-specific output
and verify the expected number of assets, media types and dimensions or
duration. Decode and inspect the files. Check text, motion continuity or
audible artifacts against the brief. If a revision is authorized, change
one meaningful variable and compare the results. A seed alone cannot
guarantee identical output.

Deliver only approved assets. Report what was actually checked, any
unresolved defects and whether the cost is estimated or confirmed.
