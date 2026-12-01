---
name: verify-versioned-documentation
description: Verify an API, flag, configuration setting, migration, or release claim against official documentation for the version in use.
metadata:
  revision-status: experimental-unbenchmarked
---

# Verify versioned documentation

1. Identify the product, operation, and target version. Use the project's
   lockfile, configuration, or runtime report to establish the version in use.
   For a request about the latest release, establish the stable version and
   observation date from the maintainer's release records.
2. Read local configuration, tests, and docs for project-specific behavior. Use
   official versioned docs for the upstream API. When the docs omit a relevant
   version boundary, look up the release notes or documentation source at the
   exact release tag. Follow the workspace's source access and tool policy.
3. Keep requests to external tools focused on the public product, version,
   symbol, and behavior. Keep credentials, private paths, and unnecessary
   conversation details local. A documentation index can locate a useful source.
   Verify the relevant detail against the official versioned material.
4. If the answer affects an implementation decision, run a small authorized
   check on the target runtime when feasible. Use the same input across versions
   when checking a compatibility boundary. Retain the result and explain any
   discrepancy between the docs, local configuration, and observed behavior.
5. Give the answer for the requested version, cite the source section or exact
   release reference, and state which relevant details are still uncertain.

## Version check example

For `pathlib.Path.from_uri`, identify the project's Python version before using
the method. The Python 3.13 documentation records the addition at that version.
A small check can test method availability and round-trip a path containing a
space through `as_uri()` and `from_uri()`. [Python 3.13.5 source documentation](https://github.com/python/cpython/blob/6cb20a219a860eaf687b2d968b41c480c7461909/Doc/library/pathlib.rst)

## Reviewed sources

- [Pinned OMERO documentation overlay](https://github.com/ZMB-UZH/omero-docker-extended/blob/b7c7cfa2a057f08eb872aadae49d89f521480114/.agents/skills/documentation-lookup/SKILL.md)
- [Pinned OMERO vendored baseline](https://github.com/ZMB-UZH/omero-docker-extended/blob/b7c7cfa2a057f08eb872aadae49d89f521480114/third_party/ecc-v1.10.0/skills/documentation-lookup/SKILL.md)
- [Pinned ECC documentation skill](https://github.com/affaan-m/ECC/blob/c05b2d6614f62f6db0047669aa4eefb223d478f9/.agents/skills/documentation-lookup/SKILL.md)
