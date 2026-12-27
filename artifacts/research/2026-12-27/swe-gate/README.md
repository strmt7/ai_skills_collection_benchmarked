# Can we count 303 independent SWE-Gate tasks?

**No.** The [publisher](https://github.com/DeepSoftwareAnalytics/SWE-Gate/tree/5f303b30dd53af3499d05558cfd82eda641be22b)
lists 303 unique instance IDs. We found 299 distinct issue texts and 292
distinct faulty patches. Some instances reuse a defect with a different
constraint. This inventory measures exact byte reuse. It cannot count
independent problems or establish which solutions are correct.

[SWE-Gate](https://arxiv.org/abs/2609.04167) separates functional tests
from tests of review requirements. This distinction matters when a fix
changes the requested output but violates a caller's contract. The
[official evaluator](https://github.com/DeepSoftwareAnalytics/SWE-Gate/blob/5f303b30dd53af3499d05558cfd82eda641be22b/scripts/swe_if_pipeline/eval_swe_if.py)
reports functional, constraint and joint success. It filters changes to
test files by default. Preserve both the submitted and evaluated patch
identities before using it. Treat patch application failure and unavailable
environments separately. Keep every assigned task in the denominator.

## Inventory

| Published material | Verified count |
| --- | ---: |
| Assignments | 303 |
| Repositories and distinct repository revisions | 75 each |
| Base build contexts | 99 |
| Build metadata marked built / recipe exported | 155 / 148 |
| Distinct constraints | 255 |
| Distinct issue and constraint pairs | 299 |
| Distinct combinations of checkout, issue, constraint and faulty patch | 302 |
| Available / missing validation matrices | 255 / 48 |

The [publisher documents the missing matrices](https://github.com/DeepSoftwareAnalytics/SWE-Gate/blob/5f303b30dd53af3499d05558cfd82eda641be22b/docs/validation_coverage.md).
The two counts of 255 measure different things. No build or matrix
count proves that a task runs locally. No issue bytes exactly matched
the [recorded development inputs](../../../../data/muse_development_content.json).
Paraphrases, reused upstream issues and training exposure remain possible.

## Reproduce the inventory

Download the [pinned source ZIP](https://codeload.github.com/DeepSoftwareAnalytics/SWE-Gate/zip/5f303b30dd53af3499d05558cfd82eda641be22b)
outside the checkout. The command checks its SHA-256 against the recorded
archive before reading its members. A regenerated ZIP with different bytes
requires a new review. No publisher program runs during this check.

```sh
python tools/check_swe_gate.py --archive path/to/source.zip --check --json
```

To screen a proposed transfer study, add `--split path/to/split.json`.
Supply a private JSON object with two nonempty arrays of canonical
instance IDs, `development` and `confirmation`. Include all exposed
SWE-Gate cases in development. Use a separate record to track omissions
and the rationale for them.

The screen rejects shared repositories, issue texts, constraints or faulty
patches across groups. Within confirmation, repeated issue texts or faulty
patches also fail. Multiple issues from one project can remain correlated.
Report per-project results and account for clustering. Keep the original
303-instance inventory intact. A selected subset cannot stand in for the
publisher's full suite.

Exit 0 means the requested inventory and overlap checks passed. Exit 1
signals overlap. Exit 2 indicates unverified inputs or malformed selection.
Only aggregate results are emitted. See [the recorded counts](inventory.json).

## Hold for model evaluation

The publisher's separate, unmodified `check_release.py` failed its full
check on Windows. It reported 104 local username matches. We compared
all flagged files byte for byte with the upstream ZIP. All 248 matches
were embedded within larger words. The checker reported no other error.
We preserved the failure and ran no model or publisher image.

Repeat the full check in a clean evaluation environment. Verify usage
rights, reproduced builds, known positive and negative outcomes, patch
filtering and isolation before allocation. Reserve all tasks encountered
during setup. This supplementary suite contributes **zero** confirmed
pairs.
