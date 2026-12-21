# Reproducing a skill package

A ZIP can agree with its own inventory while carrying different content
from a published commit. Use [the rebuild check](../../../../docs/installation.md#export-and-verify-a-portable-zip)
to test the second claim. It does not execute the archived scripts.

## Observations on 18 December 2026

Before the fix, supplying a full tree ID to the Python assembly function
produced two repeatable 40-skill archives that recorded a tree as a commit.
The command-line exporter already resolved HEAD. Both entry paths now
require a commit. Neither rejected assembly left an archive.

The [controls](controls.json) record the exact selection and separate two
experiments against commit 513d6f62 using the revised tooling.

- Both original layouts reproduced their manifests for all 40 IDs. The
  direct package contained 326 files and the library contained 339.
- Seven selected IDs had no maintained overlay there. The other 33 lacked
  the original byte digest required by the revised tools. A missing digest
  cannot establish a content mismatch. Repeat after the accompanying
  manifest and overlays are committed together.

The regression suite also checks maintained packages from a separate
fixture with historical source provenance. A replacement README with
updated file size and digest passed standalone verification and failed
the rebuild. The check compares manifest bytes after content verification,
so it does not depend on identical ZIP compression. No model was graded.
