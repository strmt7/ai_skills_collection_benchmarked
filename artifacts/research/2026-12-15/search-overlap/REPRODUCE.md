# Why task explanations are optional

Run `python -I -B study.py` here to recompute the summary from 1,024 compact
observations. Each row holds the request digest, one-based target position
(zero for a miss), distinct word count, and word counts for the first three
suggestions in the present and absent libraries. Each pair counts words in
the name or description and additional words in the instructions.

For a full replay use the training files and unchanged prediction and target
files described in [the earlier study](../partial-libraries/). Run
`python -I -B study.py --rebuild REPO DATA PANELS` with the checkout root,
training directory and panel output directory. The script checks the inputs
and compares the recomputed summary and observation digest. Both the original
ranker and its replacement reproduced identical observations.

| Panel | First correct with a name or description match | First correct with only instruction matches | Correct top-three results lost if hidden | Additional empty lists when absent |
| --- | ---: | ---: | ---: | ---: |
| Development | 403/495 | 4/17 | 5/425 | 5/512 |
| Replication | 375/489 | 10/23 | 10/413 | 4/512 |

The first panel missed the planned minimum of 20 instruction-only cases.
These are reused, synthetic training panels with one labeled answer.
Hiding suggestions would remove potentially useful results. We kept the
ranking unchanged. A word count cannot establish whether a skill fits.

## Installed library

The separate development bundle includes the previous and current 37-skill
libraries, observations and `verify_install.py`. Run it with the two verified
extraction directories in that order. It compares default output byte for
byte, checks each explanation against independent sets of words and records
output size and elapsed time. The order alternates within each display mode.

All 37 exact lookups and 52 prompts in both display modes retained their
output. Of 34 in-scope prompts, 32 had a labeled result in the first three.
Removing suggestions with no name or description match would lose cases 6
(eval harness integrity) and 28 (property testing). Seven of ten unrelated
prompts returned suggestions. Only cases 39, 42 and 43 would become empty.
All eight short probes retained their targets.

Explanations added a median 168 UTF-8 bytes. Median Windows process times
were 166.9 ms without explanations and 168.7 ms with them. These measurements
include startup and concurrent validation. No speed or token claim follows.
See `controls.json` for hashes and offline discovery results. Scripted
client requests measure packaging behavior. No model solved these tasks.
