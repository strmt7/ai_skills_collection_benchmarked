---
name: verify-versioned-documentation
description: Verify an API, flag, configuration setting, migration, or release claim against official documentation for the version in use.
license: MIT
metadata:
  source: affaan-m/ECC
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Verify versioned documentation

1. Identify the operation, deployment target and version the user needs.
   Compare the declared constraint, resolved lock and runtime that actually
   executes the operation. Check the project launcher or container when the
   shell reports a different version. Keep client and server versions separate.
   For “latest”, verify the stable release and observation date with the publisher.
2. Check local wrappers, flags and tests for differences from upstream behavior.
   Locate the exact symbol in the official versioned reference. If that page
   tracks a moving release, check the release notes or documentation source at
   the target tag. Look for introduction, changed defaults and removal.
3. Follow the workspace's access rules. Send only public product names,
   versions, symbols and relevant behavior to documentation services.
   Keep private paths, identifiers, logs and conversation details local.
   Verify search results against the original section before citing it.
4. When behavior affects a decision, try the smallest authorized example
   with a known good input and a failing case. For compatibility questions,
   keep inputs fixed across the boundary. Distinguish an unavailable API
   from an invalid argument or a missing prerequisite. If evidence conflicts,
   report the discrepancy and the check that would resolve it.
5. Lead with the answer for the requested target. Cite the section or release
   revision, summarize what ran and identify any untested environments.
   Offer an alternative only if it meets the same requirements.

## Check a version boundary

Can a project supporting Python 3.12 call `pathlib.Path.from_uri` directly?
[Python's versioned pathlib reference](https://github.com/python/cpython/blob/6cb20a219a860eaf687b2d968b41c480c7461909/Doc/library/pathlib.rst)
marks it as added in 3.13. Run `python examples/path_uri.py` from this guide's
directory with each target interpreter. The example checks availability,
round-trips an absolute path with escaped characters and rejects a relative
URI. It reads no files and prints no local paths. A pass on 3.13 alone cannot
establish compatibility with 3.12.
