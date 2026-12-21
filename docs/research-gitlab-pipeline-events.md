# GitLab pipeline event routing

The pinned GitLab CI Generator describes workflow and job rules. Its workflow
example admits a push to `main` and a matching merge-request event. The
scoped control reproduced both decisions for a `main` branch with an open
merge request. An explicit source list can keep the merge-request pipeline
for that push and still admit selected schedule and trigger events.
[Archived generator reference](../included/skills/by-category/devops-cloud-operations/latest-release-devops/gitlab-ci-generator/references/gitlab-ci-reference.md) · [GitLab workflow rules](https://docs.gitlab.com/ci/yaml/workflow/)

The experimental guide starts from the events the project wants. It keeps
pipeline creation separate from job selection, checks the first matching
rule and limits the open-merge-request exclusion to `push`. In the example,
merge requests, tag pushes, schedules and the two explicitly selected
trigger sources are admitted. A branch push with an open merge request is
rejected. The example uses an existing `make test` project target. An explicit
job rule includes it in every admitted pipeline, including merge requests.
GitLab's default for a job without rules excludes merge requests.
[Event guide](../included/improved/skills/gitlab-pipeline-events/SKILL.md) · [Pipeline example](../included/improved/skills/gitlab-pipeline-events/pipeline-sources.yml) · [GitLab job rules](https://docs.gitlab.com/ci/jobs/job_rules/)

## Evidence and next checks

1. The source inventory covers 11 resource paths. Four match upstream raw
   Git bytes and six match after dropping an added final newline. The
   security-specific resource has a separate byte difference and remains
   under the existing hold. The upstream root license is Apache-2.0.
2. The exact GitLab expression evaluator parsed the sample and checked 12
   event cases using Ruby 3.3.10, the pinned GitLab utility source and three
   locked support gems. The harness applies the first matching rule and
   checks the test job in all 12 cases. Six admitted events run the job.
   CI configuration merge and instance-level CI Lint remain checks for the
   project that adopts the guide.
3. In the 3 December revision, Codex 0.173.0 discovered one guide in a relocated workspace and zero
   entries in the empty control. That guide contained 375 pinned WordPiece
   tokens and the YAML example contains 159. The archived full generator
   entrypoint contains 11,250 tokens and serves a broader authoring scope.
4. Check the adopting project's GitLab version, includes and intended event
   list. Run the merged configuration through authorized CI Lint and confirm
   that the expected jobs appear on each admitted event. Keep the candidate
   experimental until that integration and independent activation evidence
   are recorded.

[Scoped controls](../artifacts/research/2026-12-03/gitlab-pipeline-events/controls.json)

## Check the dependency graph for each event

The [dependency example](../included/improved/skills/gitlab-pipeline-events/pipeline-needs.yml)
runs a build and verification on merge requests and schedules. Scheduled runs
also include extended tests. The report needs the build artifact and must wait
for verification even when extended tests are absent. Only the extended test
dependency is optional. This preserves the required checks and lets a merge
request create a valid graph.

The [GitLab YAML reference](https://docs.gitlab.com/ci/yaml/#needsoptional)
describes the behavior of absent jobs. Check artifact selection independently.
A job using [needs with artifacts](https://docs.gitlab.com/ci/yaml/#needsartifacts)
can only download from its listed producers. A matching
[conditional needs list](https://docs.gitlab.com/ci/yaml/#rulesneeds)
replaces the full job-level list.

The [local replay](../artifacts/research/2026-12-21/gitlab-dependencies/replay.py)
compared the example with a version requiring the extended job on both events.
Only the merge request with the missing required job failed dependency validation.
[Results and versions](../artifacts/research/2026-12-21/gitlab-dependencies/results.json)

To repeat on Linux with Node 26 and Python 3, install `gitlab-ci-local@4.79.1`
in a temporary npm project with lifecycle scripts disabled. Run the replay from
the collection root with the installed command and example as arguments.

```sh
python3 artifacts/research/2026-12-21/gitlab-dependencies/replay.py \
  "$project/node_modules/.bin/gitlab-ci-local" \
  included/improved/skills/gitlab-pipeline-events/pipeline-needs.yml
```

The simulator uses synthetic event variables and fallback Git metadata in
temporary directories. It checks job selection and dependencies without running
jobs or transferring artifacts. It does not confirm workflow creation, approval
semantics, project includes or compatibility with a particular GitLab instance.

Find the experimental package with
`./dev.ps1 python tools/package_skills.py find --maintained gitlab-pipeline-events`.
Validate the configuration on the intended instance before adopting it.
