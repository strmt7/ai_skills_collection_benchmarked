# Show HN readiness and author-written submissions

The current Hacker News guidelines ask authors to write their own posts and
prohibit generated or AI-edited text in comments. Show HN requires something
the submitter made that other people can try. The official page identifies
exceptions for hardware and books and excludes landing pages, sign-up pages,
and fundraisers. It also asks submitters to avoid soliciting votes or comments.
[HN guidelines](https://news.ycombinator.com/newsguidelines.html) · [Show HN rules](https://news.ycombinator.com/showhn.html)

## Pinned source

The collection mirrors OpenDirectory at
`bc01f7c1c31f0af54c2924c1ec1abbb472ab1df4`. The review covered all six
resources. The guide and its evaluation expectations prescribe generated
titles and body text. The guide offers a secondary review using a Gemini
model Google shut down on 1 June 2026. Its submission procedure is outside
the scope of this review. [Pinned source](https://github.com/Varnan-Tech/opendirectory/tree/bc01f7c1c31f0af54c2924c1ec1abbb472ab1df4/packages/cli/skills/show-hn-writer) · [Google model lifecycle](research-retired-gemini-model.md)

The README advertises the same drafting workflow. The title reference and
rules add length, punctuation, timing and reposting advice. The official
pages reviewed here establish the required prefix, eligibility, authorship,
and community behavior. They give no evidence for the cited hours or a
universal en-dash rule. The package's five included evaluations check
skill-specific outputs. They supply no independent agent results.

The observed upstream default branch commit
`caac7cda5621e289591e4e74b400e66ac72ad25b` removed the retired model reference
from its entrypoint. That entrypoint still calls for a generated draft.
The current comparison covers that single file. [Current upstream entrypoint](https://github.com/Varnan-Tech/opendirectory/blob/caac7cda5621e289591e4e74b400e66ac72ad25b/skills/show-hn-writer/SKILL.md)

## Experimental readiness guide

The [readiness guide](../included/improved/skills/show-hn-readiness/SKILL.md)
helps builders verify who made the project, what visitors can try, and what
prevents them from trying it. It returns private factual notes for the author.
The author writes their own submission and comments. The official pages
returned HTTP 200 through managed Crawl4AI. Source identities, capture hashes
and the verification results are in the [research receipt](../artifacts/research/2026-12-03/show-hn-readiness/controls.json).

The pinned README declares MIT. The inspected directory listings contain
no conventional license file at the source repository, CLI package, skills
directory, or skill root. The experimental guide uses the published HN
guidelines and original wording. Record the issue in the distribution review.
