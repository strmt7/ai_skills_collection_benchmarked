# Did the revised guide transfer to PHP-CS-Fixer?

**No gain in this development sample.** Muse solved one of four issues
without guidance (25%) and none with guidance (0%). The guide lost one
pair and tied three. One pair accounts for all 25 percentage points.
Four issues in one repository cannot establish a typical effect.

[Published protocol](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/2ac255f302dc0977c214b973a32de4c018abb4c2/docs/muse-transfer.md) ·
[Environment checks](../../../external-benchmark-integrations/swe-multilingual-v1/fixer-transfer.json) ·
[Observations](observations.json) · [Summary](summary.json)

## What failed?

| Issue | Without guide | With guide |
|---|---|---|
| 7523 | Called an undefined method. One regression. | Rejected. The requested file was outside the supplied excerpts. |
| 7998 | Rejected. The proposed original block was absent from the source. | Called an undefined method. 25 regressions. |
| 8064 | Resolved. All 18 cases passed. | Used an undefined constant. Five regressions. |
| 8075 | Original failure remained. No regressions. | Fixed the original failure but broke a passing case. |

Each condition delivered three applicable edits. Rejected edits count
against the assigned denominator and have no native grade. A passing
repair must also preserve the existing behavior checked by the publisher.

- **All delivered edits.** Without guidance, 1 of 324 previously passing
  tests failed. With guidance, 31 of 156 failed. The denominators differ
  because the rejected edits were on different issues.
- **Same submitted issues.** On 8064 and 8075, both conditions submitted
  edits. Of the same 88 previously passing tests, 0 broke without guidance
  and 6 broke with guidance. No tests were skipped. These are counts of
  tests within two tasks, not 88 independent trials.

We traced each runtime name error to a newly added reference. Neither
missing method appeared in the corresponding edit request. The constant
name appeared with a qualifier, while the submitted edit also used it
without that qualifier. The two forms were not interchangeable.
These observations locate errors in the delivered code. They cannot
establish why Muse chose those references or whether a particular
sentence in the guide caused them.

## Which explanations fit?

No answer was truncated. After collection, we checked the same
[reference-region diagnostic](../muse-navigation/README.md#was-the-relevant-code-visible)
as on Carbon. Out of nine original regions, lexical selection alone
showed none in full. Navigation exposed three without guidance and
five with it. Seeing more reference code did not guarantee a correct
implementation. Neither coverage nor overlap earns task credit.

The guide already asked for helper checks, but the edit stage could
neither request another definition nor execute the proposed change.
Keep this draft experimental. Test whether a neutral check of the
actual edit catches missing references and preserves working cases.
Qualify the same mechanism for both conditions on fresh work. Never
feed the grader, reference locations or these answers back to the model.

## How to verify

We froze all ten environment decisions, four assignments, guide and
order before inference. Six environments remain on hold. We verified
the exact 16 task requests, four readiness probes, distinct response
identities, one profile revision and nonoverlapping attempts. Each
condition's edit request depended solely on its own navigation and
the frozen inputs. Five task requests reported cached tokens. Server
memory erasure cannot be verified from these counters.

Both independent grading rounds reproduced every case outcome and
native verdict. The 72 owned execution jobs across the two rounds
exited with no remaining child processes. Regrading used the same six
edits and added no model attempts.

```powershell
python tools/report_muse_navigation.py --study transfer --check --json
```

This rechecks the published arithmetic, assignments and control digests.
Native replay also needs the [private records and pinned environment](../../../../docs/muse-transfer.md#replay-privately).
The public files exclude replies, patches, raw logs and machine details.
