# Checking a benchmark profile

Use the [discovery command](../../../../docs/native-benchmark-controller.md#screen-a-proposed-sign-in-profile)
to screen a proposed profile before a model trial. Check the profile and
the host separately. A clean profile cannot establish an empty host.

## What the Windows client found

Codex 0.179.0 ran three anonymous discovery checks. The proposed profile
was a disposable directory outside the client environment. Only its
directory entries were inspected. No sign-in was attempted.

| Proposed profile | Profile observation | Outside user skills | Exit |
| --- | --- | ---: | ---: |
| Empty skills directory | None | 35 | 3 |
| One synthetic guide | `skills_directory_not_empty` | 35 | 3 |
| Guide removed | None | 35 | 3 |

Each check found three separately installed control guides and returned
to the original inventory after their removal. The [observations](controls.json)
show why every run rejected this worker. The
[client configuration](https://learn.chatgpt.com/docs/config-file/config-reference)
can disable skills by name or path. That setting does not establish that
a profile is empty.

## What the trial runner rejects

Six regression cases used a simulated status check. A guide, a notes
file and an empty subdirectory were each present either before the check
or introduced during it. The prior runner accepted all six cases. The
revised runner rejects all six and accepts an empty skills directory.
A populated directory is a reason to choose another benchmark profile.
It does not prove that the client loaded any particular entry.

The observations cover the check times only. They cannot exclude changes
between observations. These checks do not qualify a signed-in worker or
measure model performance.
