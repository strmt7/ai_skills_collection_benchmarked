---
name: gitlab-pipeline-events
description: Review GitLab CI pipeline sources, workflow and job rules, duplicate pipelines, and missing needs dependencies in .gitlab-ci.yml. Use when a job runs twice, disappears, or blocks pipeline creation.
license: Apache-2.0
---

# Trace a GitLab pipeline

Start with the project's GitLab version and merged configuration, including
local and remote includes. Identify the events the project intends to support.
Keep deployment and approval requirements intact.

1. **Which pipelines exist?** Make a row for each relevant event. Include
   branch pushes with and without an open merge request, merge-request
   events, tags, schedules and the project's trigger sources. Apply
   [workflow rules](https://docs.gitlab.com/ci/yaml/workflow/) first.
   To keep only the merge-request pipeline for an open branch, reject the
   branch `push` before the general push rule. Scope the rejection to `push`
   so a schedule or trigger on that branch can still run.
2. **Which jobs exist?** For each admitted event, record the first matching
   [job rule](https://docs.gitlab.com/ci/jobs/job_rules/), its action and
   the jobs omitted. Check default behavior for jobs with no rules.
   [Event example](pipeline-sources.yml) runs verification for every
   admitted source and excludes unlisted sources.
3. **Can each job run?** Trace each consumer back to its producers in that
   event. A matching `rules:needs` replaces the job's entire needs list.
   Keep every required build, test and approval in the effective graph.
   If a required producer is missing, align the job rules or exclude the
   consumer on that event. Use [optional needs](https://docs.gitlab.com/ci/yaml/#needsoptional)
   only when the consumer works without that producer. If all dependencies
   are optional and absent, the consumer can start immediately.
4. **Where do the inputs come from?** A job with `needs` fetches artifacts
   only from listed producers with artifact transfer enabled. Distinguish
   ordering from data transfer. Verify that every required file is still
   produced and available on each path.

In the separate [dependency example](pipeline-needs.yml), `report` requires
`build_package` and `verify` on both events. It reads `dist/` from the build
and waits for `extended` only on schedules. The examples assume matching
Make targets. Adapt them separately to the project's actual commands.

Check the merged YAML in the project's authorized CI Lint. For each event,
compare expected jobs, dependencies and outputs with actual pipeline results.
Identify simulations and any unverified event paths in the handoff.
