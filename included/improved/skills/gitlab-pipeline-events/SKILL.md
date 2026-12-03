---
name: gitlab-pipeline-events
description: Review which events create GitLab CI pipelines and which jobs each event runs. Use for duplicate push and merge-request pipelines or changes to workflow and job rules.
---

# Review GitLab pipeline events

Apply the [mandatory agent tools](../../../../docs/agent-tools.md) and repository
instructions. Check the project's GitLab version and included CI configuration.
Use the [workflow rules](https://docs.gitlab.com/ci/yaml/workflow/) and
[job rules](https://docs.gitlab.com/ci/jobs/job_rules/) references.

1. List which events should create pipelines. Consider branch pushes with and
   without an open merge request, merge-request events, tags, schedules, and
   any trigger or downstream pipeline the project uses.
2. Use `workflow: rules` to admit those sources. To prefer merge-request
   pipelines when an MR is open, reject that branch's `push` source before
   the general push rule. Condition the rejection on `CI_PIPELINE_SOURCE`
   so an allowed trigger on the same branch can still run.
3. Evaluate each job's rules in order within an admitted pipeline. Check the
   first match, including `when: never`. Inspect included files before treating
   a permissive final job rule as safe. The [example](pipeline-sources.yml)
   explicitly runs its test job for every admitted pipeline.
4. Return the expected pipeline and relevant jobs per event. Verify the merged
   configuration in the project's authorized GitLab CI Lint when available.
   State which event checks used the actual instance.
