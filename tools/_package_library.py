"""Generate the portable library's single discovery skill and bounded directory pages."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from enum import Enum
from pathlib import PurePosixPath
from typing import Any

ROUTER = ".agents/skills/skill-library/SKILL.md"
PAGE_SIZE = 16
ROUTING = """Use [skill-library](.agents/skills/skill-library/SKILL.md) to find installed
skills on demand. You can also browse the [category index](library/index.md).
Individual skills live under `library/skills/` and are opened by path.
"""
# Older archives must still reconstruct their original router and page index.
_ORIGINAL_INSTRUCTIONS = """---
name: skill-library
description: Find and apply a task-specific skill from this installation. Use when asked for an installed skill by name or when choosing guidance for a focused task.
---

Apply the [mandatory agent tools](../../../docs/agent-tools.md).

1. If you know the installed name, open `../../../library/skills/<name>/SKILL.md`
   relative to this file. For a catalog ID, look up its exact entrypoint in
   [the manifest](../../../package-manifest.json) without loading the entire file into context.
2. Otherwise, choose the relevant [category](../../../library/index.md) and
   inspect its most promising page. Use descriptions only to select a match.
3. Check the selected ID in the [benchmark report](../../../docs/benchmark-results.md)
   for limitations. Read its wrapper and follow its linked instructions.
   Resolve each reference from the file containing it. Load only needed resources.
4. If no skill fits, say so and proceed with the task under the workspace rules.
   Verify the result against the user's requirements.
"""


ROUTING_VERSION = 3
# Pin complete pairs. Matching one file never qualifies a different partner.
_PHRASE_RANKER = "7d34baefae19c2e4b4822eafed2ee803d586ed3d9cad41a1b019130caff524f7"
SEARCH_FILES = {
    "tools/_installed_search.py": (
        "library/find/__main__.py",
        "3d71078395f869135eb65f2281dd78f4c6576eca66180bbf1627cf2637745c56",
    ),
    "tools/_package_ranking.py": ("library/find/_package_ranking.py", _PHRASE_RANKER),
}


def _phrase_build(launcher: str) -> dict[str, str]:
    """These historical launchers shipped with exactly the same phrase-aware ranker."""
    return {"library/find/__main__.py": launcher, "library/find/_package_ranking.py": _PHRASE_RANKER}


_REQUIREMENTS_SEARCH = _phrase_build("d5abe9eb0a87814075d46d2d889ed7691ecfbe6bc93bb1c0981e3d6f8e508e40")
_PROMPT_SEARCH = _phrase_build("69e6b26ce367e3d55c5b8f3c02cd91632d9a69e619ca33884e09f8afa8c88dea")
_REASONS_SEARCH = _phrase_build("befae2dcca3d426d600b20aedaf144490ddeaf0200063b877f012d4314045778")
_BATCH_SEARCH = _phrase_build("d315d0b3bf5b6bc600e60ab3b3c56a5e16935591d457ff13d72bf59ed070181d")
_GROUPS_SEARCH = _phrase_build("7e0f299c3411277804b044b8b8d27472d854377e4b1e30ab2ea663aafa701174")
_TOPICS_SEARCH = _phrase_build("baf1abe9391cb5b4ef18d45dea19ba1f5f9659797ad9c7bb99cc73cfcb249676")
_RECOMMEND_SEARCH = _phrase_build("dfc8d8ba003e1921bc501c03e1b2809a3e52251e47f0c3c69f06f0d2901ad50c")
_ACTIONS_SEARCH = _phrase_build("cd0233730e31aa9912a13e5d4263c8b9f1ccdf3b7ced7bff80915a6b36d56272")
_VARIED_SEARCH = _phrase_build("df9d983e40e04bc3089616927282c4007673b1cc5a5d6f4c68383e1ce2db2181")
_PAGED_SEARCH = _phrase_build("068b1e189e0c58f828e8cf9b2aaa1d6552930e51594dcae0a52eaa9f521199b2")
_COMPATIBILITY_SEARCH = _phrase_build("68da72106f2aceb4cbfc9599db857c0c729884ae64e2a0e15d94f24665948d84")
_FOCUSED_SEARCH = _phrase_build("0c932e6facc51e80557adb409cb0f7afe62c976de39586b084bbb343b6b96308")
_OVERLAP_SEARCH = _phrase_build("e55e3df1ff6db8d1538ce417419fa264a1b1ef47e67f1254025a79d44edf9d7d")

_DETAILS_SEARCH = {
    "library/find/__main__.py": "597a7308575f3b5808bb7fd0cca2f5ba39b452952a44bbcf196957c11ce3db05",
    "library/find/_package_ranking.py": "0ff80e42104d95a2c5bd7cd2cc0c78c1410fcee950f07b767d333849c8a10ea8",
}

_PREVIEW_SEARCH = {
    "library/find/__main__.py": "4be12f3b423b27758446079efef92a31429ac587d7875eb68eab4ef9653fcbd2",
    "library/find/_package_ranking.py": "0ff80e42104d95a2c5bd7cd2cc0c78c1410fcee950f07b767d333849c8a10ea8",
}

_SINGLE_REQUEST_SEARCH = {
    "library/find/__main__.py": "4be12f3b423b27758446079efef92a31429ac587d7875eb68eab4ef9653fcbd2",
    "library/find/_package_ranking.py": "599601e1f3ec30ef0cf9ea3518abd0dbeda3dc80d3db551a8bc86e4bc0db79bb",
}

_ORIGINAL_SEARCH = {
    "library/find/__main__.py": "9ac1bbdc94cc72e9e81e6aaa060d9f8521a98533d05661d6cc0c5054fd41f5de",
    "library/find/_package_ranking.py": "09f64ab49c75dca359352c4a1e8ca2ec1acea422641257de3839292f4d0102c1",
}


class SearchVersion(Enum):
    """Select the help and router that match the verified program pair."""

    PREVIEW = "preview"
    DETAILS = "details"
    OVERLAP = "overlap"
    FOCUSED = "focused"
    PAGED = "paged"
    VARIED = "varied"
    ACTIONS = "actions"
    RECOMMEND = "recommend"
    TOPICS = "topics"
    GROUPS = "groups"
    BATCH = "batch"
    REASONS = "reasons"
    PROMPT = "prompt"
    REQUIREMENTS = "requirements"
    SCOPE = "scope"


# Each historical pair reconstructs its own help even after new flags ship.
_PREVIOUS_BUILDS = (
    (_REQUIREMENTS_SEARCH, SearchVersion.REQUIREMENTS),
    (_PROMPT_SEARCH, SearchVersion.PROMPT),
    (_REASONS_SEARCH, SearchVersion.REASONS),
    (_BATCH_SEARCH, SearchVersion.BATCH),
    (_GROUPS_SEARCH, SearchVersion.GROUPS),
    (_TOPICS_SEARCH, SearchVersion.TOPICS),
    (_RECOMMEND_SEARCH, SearchVersion.RECOMMEND),
    (_ACTIONS_SEARCH, SearchVersion.ACTIONS),
    (_VARIED_SEARCH, SearchVersion.VARIED),
    (_COMPATIBILITY_SEARCH, SearchVersion.PAGED),
    (_PAGED_SEARCH, SearchVersion.PAGED),
    (_FOCUSED_SEARCH, SearchVersion.FOCUSED),
    (_OVERLAP_SEARCH, SearchVersion.OVERLAP),
    (_DETAILS_SEARCH, SearchVersion.DETAILS),
    (_PREVIEW_SEARCH, SearchVersion.PREVIEW),
    (_SINGLE_REQUEST_SEARCH, SearchVersion.PREVIEW),
    (_ORIGINAL_SEARCH, SearchVersion.PREVIEW),
)


def verify_search_program(files: dict[str, Any]) -> SearchVersion:
    """Require a known pair before advertising its supported search options."""
    current = dict(SEARCH_FILES.values())
    observed = {}
    for path in current:
        record = files.get(path)
        if not isinstance(record, dict) or not isinstance(record.get("git_blob"), str):
            raise ValueError(f"Package library search program differs: {path}")
        observed[path] = record.get("sha256")
    if observed == current:
        return SearchVersion.SCOPE
    for build, version in _PREVIOUS_BUILDS:
        if observed == build:
            return version
    raise ValueError("Package library search program differs from known builds")


LOOKUP_HELP = """## Search by task or catalog ID

From this verified installation, use Python 3.11–3.14 with no extra packages.

```sh
python -I -B library/find --task "compare test results across builds"
python -I -B library/find --id "<catalog-id>"
```

On Windows x64 without Python, `./dev.ps1 library-find --task "compare test results across builds"` provisions a locked environment.
Initial setup needs network access.

Use a short, non-sensitive description. Local ranking reads the installed
instructions and returns up to three paths and previews. Set `--limit` to
1–5. Narrow the task when `more` is true. Exact ID lookup returns an empty
list for unknown IDs. Check each suggestion against your task before use.
Without a shell, search descriptions in `library/pages/` or browse the index.
"""

DETAILS_HELP = """
Add `--details` to see catalog IDs and full descriptions instead of previews.
Check the requested action, object and constraints. If none fits, continue
without a skill.
"""

OVERLAP_HELP = """
Add `--explain` to a task search to see where its distinct normalized
words occur. Each word counts once. `scope` covers the name and description,
`instructions_only` covers additional words found in the instruction file,
and `missing` counts the rest. The counts do not measure relevance. Check
the requested behavior even when every word appears.
"""

NAME_LIST_BYTES = 2048
_V2_INSTRUCTIONS = """---
name: skill-library
description: Find an installed skill by name, ID or task. Use to select focused guidance.
---

Apply the [mandatory tools](../../../docs/agent-tools.md).

Open `../../../library/skills/<name>/SKILL.md` by name. For an ID, look up
its entrypoint in the [manifest](../../../package-manifest.json).
For a task, use the [index](../../../library/index.md) or search
`../../../library/pages/*.md` for matching descriptions. If no skill
fits, say so and continue under workspace rules.

Check [limitations](../../../docs/benchmark-results.md) by ID. Follow the
wrapper and linked instructions, resolve paths from each file and verify.
"""


_PREVIEW_INSTRUCTIONS = """---
name: skill-library
description: Find an installed skill by name, ID or task. Use to select focused guidance.
---

Apply the [mandatory tools](../../../docs/agent-tools.md).

Open `../../../library/skills/<name>/SKILL.md` by name. Otherwise, from the
verified installation root run `python -I -B library/find --task "short task"`
or use `--id` for an exact catalog ID. For setup see the [README](../../../README.md).
Without a shell, use the
[index](../../../library/index.md) or search `../../../library/pages/`.

Treat matches as suggestions. Check [limitations](../../../docs/benchmark-results.md)
by ID. Follow only a relevant wrapper and its linked instructions, then verify.
If none fits, say so and continue under workspace rules.
"""


_DETAILS_INSTRUCTIONS = """---
name: skill-library
description: Find an installed skill by name, ID or task. Use to select focused guidance.
---

Apply the [mandatory tools](../../../docs/agent-tools.md).

For a known name, open `../../../library/skills/<name>/SKILL.md`. Otherwise
run `python -I -B library/find --task "short task"` from the installation
root. Use `--id` for an exact catalog ID. See [setup](../../../README.md)
or browse the [index](../../../library/index.md) without a shell.

Search can return suggestions even when no skill fits. Compare the requested
action, object and constraints with the description. Use `--details` for
full descriptions and IDs when previews are ambiguous. Check
[limitations](../../../docs/benchmark-results.md) by ID. Follow only a
relevant wrapper and its linked instructions, then verify the result.
If nothing fits, continue under workspace rules without a skill.
"""

_OVERLAP_INSTRUCTIONS = (
    _DETAILS_INSTRUCTIONS
    + """
For an unexpected task match, add `--explain`. Check where words overlap
before opening a skill. A match only in the instructions can still be useful.
"""
)


PREVIOUS_FOCUSED_HELP = """
Use `--focused` with `--task` to trim weak suggestions. At least one word
must match the name or description. More than half of the distinct normalized
task words must occur across the name, description and instructions combined.
This can miss paraphrases. Omit the flag for broader discovery.
"""

PREVIOUS_FOCUSED_INSTRUCTIONS = (
    _OVERLAP_INSTRUCTIONS
    + """
If many results look unrelated, try `--focused` with `--task`. It can miss
paraphrases. An empty list means no lexical candidate met the filter.
"""
)


FOCUSED_HELP = """
Start with unfiltered `--task` results. For a second view, add `--focused`.
At least one word must match the name or description. More than half of
the distinct normalized task words must occur across the name, description
and instructions combined. Even a nonempty filtered list can omit the
right guide. Check the original list or browse the index before ruling it out.
"""

EXPANDED_INSTRUCTIONS = (
    _OVERLAP_INSTRUCTIONS
    + """
Start with unfiltered `--task` results. Use `--focused` only as a second
view. Even a nonempty filtered list can omit the right guide. Keep the
original shortlist and check the index before concluding no guide fits.
"""
)


FOCUSED_INSTRUCTIONS = """---
name: skill-library
description: Find an installed skill by name, ID or task. Use to select focused guidance.
---

Apply [mandatory tools](../../../docs/agent-tools.md).
Open `../../../library/skills/<name>/SKILL.md` by name or browse the
[index](../../../library/index.md). From the [install root](../../../README.md):

`python -I -B library/find --task "short task"` or replace `--task` with `--id` for a catalog ID.

Start with unfiltered results. Add `--details` for full descriptions and IDs,
`--explain` for word overlap. Try `--focused` second. A nonempty filtered list can omit
the right guide. Recheck the original list and index.

Match action, object and constraints. Check [limits](../../../docs/benchmark-results.md)
by ID. Follow a relevant wrapper and its linked guide, then verify. If none fits,
continue under workspace rules.
"""


PAGING_HELP = """
When `more` is true, repeat the same task and options with `--offset` set
to the number of matches already seen. For the second default page, use
`--offset 3`. Restart at zero if the query, filter or library changes.
"""

PREVIOUS_PAGED_INSTRUCTIONS = """---
name: skill-library
description: Find an installed skill by name, ID or task.
---

Apply [mandatory tools](../../../docs/agent-tools.md).
Open `../../../library/skills/<name>/SKILL.md`, browse the [index](../../../library/index.md)
or run from the [install root](../../../README.md):

`python -I -B library/find --task "short task"` or use `--id` for a catalog ID.

Start with unfiltered results. If `more` is true, skip matches seen (`--offset 3` after three).
Use `--details` for descriptions and IDs, `--explain` for word overlap.
Try `--focused` second. A nonempty filtered list can omit the right guide.
Recheck the original list and index.

Match action, object and constraints. Check [limits](../../../docs/benchmark-results.md)
by ID. Follow a relevant wrapper and linked guide, then verify. If none fits,
continue under workspace rules.
"""


INSTRUCTIONS = """---
name: skill-library
description: Find installed skills by name, ID or task.
---

[Agent tools](../../../docs/agent-tools.md) are optional.
Open `../../../library/skills/<name>/SKILL.md`, browse the [index](../../../library/index.md)
or run from [root](../../../README.md):

`python -I -B library/find --task "task"` or `--id ID`.

Start with unfiltered results. For `more`, offset by matches seen (`--offset 3`).
`--details` shows IDs and descriptions; `--explain` shows overlap.
Try `--focused` second. A nonempty filtered list can omit the right guide.
Recheck the index.

Match task and constraints. Check [limits](../../../docs/benchmark-results.md) by ID.
If the wrapper sets `disable-model-invocation: true`, use it only if the user
explicitly requests that skill. Follow the guide and verify. If none fits,
follow workspace rules.
"""


VARIED_HELP = """
For tasks with several goals, try `--varied` to diversify the first nine
matches. The top match stays fixed. Keep the default results for comparison
because the alternative can miss relevant skills.

Add `--distinct` to group matches with identical instruction files.
Previews count the other matches in each group. Add `--details` to list
their IDs. Resources, limitations and licenses may differ. Ranking comes
first, then `--focused` filtering, grouping and pagination.
"""

VARIED_INSTRUCTIONS = """---
name: skill-library
description: Find installed skills by name, ID or task.
---

[Agent tools](../../../docs/agent-tools.md) are optional.
Open `../../../library/skills/<name>/SKILL.md`, browse the [index](../../../library/index.md)
or run from [root](../../../README.md):

`python -I -B library/find --task "task"` or `--id ID`.

Start with unfiltered results. For `more`, skip matches seen (`--offset 3`).
`--details` shows IDs and descriptions. `--explain` shows overlap.
`--distinct` groups exact copies. Try `--varied` for several goals.
Try `--focused` second. A nonempty filtered list can omit the right guide.

Check [limits](../../../docs/benchmark-results.md) by ID.
If the wrapper sets `disable-model-invocation: true`, use it only if the
user explicitly requests that skill. Follow a relevant guide and verify.
If none fits, follow workspace rules.
"""


ACTIONS_HELP = """
### Match the actions available for this task

For maintained libraries, repeat `--can` for each action the agent can
actually take. For example, before the first source lookup run

```sh
python -I -B library/find --task "trace a caller before adding a helper" --can read-code --can search-code
```

Use `--help` for the action names. Each flag is independent. The command
does not probe the host, run the actions or grant permission. It ranks
only skills with a declared procedure whose actions are all available.
Read the returned `procedures` before choosing. Check the guide's specific
requirements and use it while the relevant decisions are still open.

`availability` counts all library entries before task matching. Guides
without declarations, with missing actions or requiring explicit invocation
are excluded. Coverage is partial. Omit `--can` to browse the full library.
"""

ACTIONS_INSTRUCTIONS = """---
name: skill-library
description: Find installed skills by task, name or ID.
---

[Agent tools](../../../docs/agent-tools.md) are optional.
Open `../../../library/skills/<name>/SKILL.md`, browse the [index](../../../library/index.md)
or run from [root](../../../README.md):

`python -I -B library/find --task "task"` or `--id ID`.

Start with unfiltered results. In maintained libraries, repeat `--can` for
available actions to narrow to declared procedures. Coverage is partial.
Use `--offset 3` for more, `--details` for IDs, `--explain` for overlap,
`--distinct` for copies or `--varied` for several goals. A nonempty filtered list can omit
the right guide with `--focused`.

Check [limits](../../../docs/benchmark-results.md). Honor
`disable-model-invocation: true` unless the user explicitly requests that skill.
Open a relevant guide before acting. Verify results. Skip it if none fits.
"""

RECOMMEND_HELP = """
### When you would rather skip a suggestion

Add `--recommend` to a maintained task search with `--can`. This checks
the whole library first. It offers at most one candidate and never
substitutes a lower match. It can miss useful alternatives.

- `candidate` means the first result has an available procedure and a
  normalized task word in its name or description. Read it to check fit.
- `no_match` means the search found no matching words.
- `unavailable` means the first result has no eligible procedure.
- `no_scope` means the first result matched only in its instructions.

Only `candidate` returns a guide. Use `--details` or `--explain` for more
context. For a list, paging or other filters, omit `--recommend`.
"""

PROMPT_HELP = """
Use `--can read-prompt` when the supplied text contains the task contract.
For example, try `--task "Python sequence with duplicate values" --can read-prompt --recommend`.
This action covers reasoning from the request alone. It implies no project
access, file changes or execution. Inspect the suggested procedure before use.
"""

SCOPE_HELP = """
For a required language or tool, try `--task "review a parser" --require-scope Rust`.
This keeps only results whose name or description contains the word.
Repeat for up to eight words. All must match after case folding and
normalization. A word like `C++` stays distinct from `C`. Split phrases
into words. Ignored words such as `the` are rejected. The same filters
apply to every task in a batch. They cannot create matches, add points
or select a substitute with `--recommend`. Use them only when browsing.
Remove the filters to check for omitted synonyms and body-only matches.
"""

REQUIREMENTS_HELP = """
For a known maintained guide, run `--id ID --requirements`. Inspect
`required_actions` per procedure. An empty object means no declaration.
Each group in `topics` lists words needed together for automatic selection.
If groups exist, one must match. Repeat `--can` to see `missing_actions` per
procedure. An empty list means the supplied actions cover that procedure.
This is inspection only. Check fit and permissions separately. A guide
marked `manual_only` still requires an explicit user request.
"""

REASONS_HELP = """
With `--recommend --explain`, an unavailable result includes
`unavailable_reason` for the top guide. It has no procedure declaration
(`undeclared`), requires explicit selection (`manual_only`), or needs
actions outside the supplied set (`missing_actions`). Keep permissions
unchanged. The library never substitutes another guide in this mode.
"""

BATCH_HELP = """
To look up independent tasks together, add `--also "another task"` to
`--task` up to seven times. Read `pages` with the main task first, then the
extra tasks in order, including empty results. All tasks use the same options.
Run separate searches if permissions differ. An invalid request fails the
entire batch. Nothing is cached on disk.
"""

GROUP_HELP = """
Some guides need a technology name or a combination of words such as a
product and its programming language. For `no_topic`, provide the missing
context if known or omit `--recommend` to browse. A match can still be
negated or refer to a different part of the task. Confirm the intended use.
"""

TOPIC_HELP = """
Some guides also require an explicit technology name for recommendations.
`no_topic` means the task lacks every declared term. Include the relevant
framework or language if known. Ordinary lists remain available without it.
"""

BATCH_INSTRUCTIONS = """---
name: skill-library
description: Find installed skills by task, name or ID.
---

[Agent tools](../../../docs/agent-tools.md) are optional.
Open `../../../library/skills/<name>/SKILL.md`, browse the [index](../../../library/index.md)
or run from [root](../../../README.md):

`python -I -B library/find --task "task"` or `--id ID`.
Repeat `--also "task"` up to 7 times with the same permissions.

Start with unfiltered results. Use `--offset 3` for more, `--details` for IDs, `--explain` for overlap,
`--distinct` for copies or `--varied` for several goals. A nonempty filtered list can omit
the right guide with `--focused`.
If maintained, repeat `--can` per action. Add `--recommend` to skip substitutes.

Check [limits](../../../docs/benchmark-results.md). Honor
`disable-model-invocation: true` unless the user explicitly requests that skill.
Skip unrelated guides. Verify results.
"""

SCOPE_INSTRUCTIONS = """---
name: skill-library
description: Find skills by task, name or ID.
---

[Tools](../../../docs/agent-tools.md) are optional.
Open `../../../library/skills/<name>/SKILL.md`, browse the [index](../../../library/index.md)
or run from [root](../../../README.md):

`python -I -B library/find --task "task"` or `--id ID`.
Use `--also` for more tasks, `--details` for IDs, `--offset 3` for more,
`--explain` for overlap, `--distinct` for copies or `--varied` for mixed goals.
Start with unfiltered results. With `--focused` or `--require-scope WORD`
a nonempty filtered list can omit useful guides.

If maintained, repeat `--can` per action. Use `--recommend` to skip substitutes
or `--id ID --requirements` to check gaps.

Check [limits](../../../docs/benchmark-results.md). Honor
`disable-model-invocation: true` unless the user explicitly requests that skill.
Check fit and verify results.
"""

REQUIREMENTS_INSTRUCTIONS = """---
name: skill-library
description: Find skills by task, name or ID.
---

[Agent tools](../../../docs/agent-tools.md) are optional.
Open `../../../library/skills/<name>/SKILL.md`, browse the [index](../../../library/index.md)
or run from [root](../../../README.md):

`python -I -B library/find --task "task"` or `--id ID`.
Use `--also` up to 7 times with the same access.
Use `--details` for IDs, `--offset 3` for more, `--explain` for overlap,
`--distinct` for copies or `--varied` for mixed goals.
Start with unfiltered results. With `--focused`, a nonempty filtered list can omit matches.

If maintained, repeat `--can` per action. Use `--recommend` to skip substitutes
or `--id ID --requirements` to check gaps.

Check [limits](../../../docs/benchmark-results.md). Honor
`disable-model-invocation: true` unless the user explicitly requests that skill.
Skip unrelated guides. Verify results.
"""

RECOMMEND_INSTRUCTIONS = """---
name: skill-library
description: Find installed skills by task, name or ID.
---

[Agent tools](../../../docs/agent-tools.md) are optional.
Open `../../../library/skills/<name>/SKILL.md`, browse the [index](../../../library/index.md)
or run from [root](../../../README.md):

`python -I -B library/find --task "task"` or `--id ID`.

Start with unfiltered results. Use `--offset 3` for more, `--details` for IDs, `--explain` for overlap,
`--distinct` for copies or `--varied` for several goals. A nonempty filtered list can omit
the right guide with `--focused`.
In maintained libraries repeat `--can` for available actions. Coverage is partial.
Add `--recommend` to skip substitutes.

Check [limits](../../../docs/benchmark-results.md). Honor
`disable-model-invocation: true` unless the user explicitly requests that skill.
Read a relevant guide first. Skip if none fits. Verify results.
"""


class LegacyRouter(Enum):
    """Earlier router instructions paired with their original search programs."""

    FIRST = PREVIOUS_FOCUSED_INSTRUCTIONS
    EXPANDED = EXPANDED_INSTRUCTIONS
    PAGED = PREVIOUS_PAGED_INSTRUCTIONS
    PRE_CHOICE = INSTRUCTIONS.replace(
        "[Agent tools](../../../docs/agent-tools.md) are optional.",
        "Apply [mandatory tools](../../../docs/agent-tools.md).",
    )


def search_help(search: SearchVersion, legacy: LegacyRouter | None) -> str:
    """Rebuild the help shipped with each verified launcher."""
    details = LOOKUP_HELP + DETAILS_HELP
    overlap = details + OVERLAP_HELP
    varied = overlap + FOCUSED_HELP + PAGING_HELP + VARIED_HELP
    recommend = varied + ACTIONS_HELP + RECOMMEND_HELP
    groups = recommend + GROUP_HELP
    prompt = groups + BATCH_HELP + REASONS_HELP + PROMPT_HELP
    return {
        SearchVersion.PREVIEW: LOOKUP_HELP,
        SearchVersion.DETAILS: details,
        SearchVersion.OVERLAP: overlap,
        SearchVersion.FOCUSED: overlap + (PREVIOUS_FOCUSED_HELP if legacy is LegacyRouter.FIRST else FOCUSED_HELP),
        SearchVersion.PAGED: overlap + FOCUSED_HELP + PAGING_HELP,
        SearchVersion.VARIED: varied,
        SearchVersion.ACTIONS: varied + ACTIONS_HELP,
        SearchVersion.RECOMMEND: recommend,
        SearchVersion.TOPICS: recommend + TOPIC_HELP,
        SearchVersion.GROUPS: groups,
        SearchVersion.BATCH: groups + BATCH_HELP,
        SearchVersion.REASONS: groups + BATCH_HELP + REASONS_HELP,
        SearchVersion.PROMPT: prompt,
        SearchVersion.REQUIREMENTS: prompt + REQUIREMENTS_HELP,
        SearchVersion.SCOPE: prompt + REQUIREMENTS_HELP + SCOPE_HELP,
    }[search]


def legacy_router(files: dict[str, Any], search: SearchVersion) -> LegacyRouter | None:
    """Select only a known historical text. Verification still compares the generated bytes."""
    router = files.get(ROUTER)
    if isinstance(router, dict):
        variants = {
            SearchVersion.FOCUSED: (LegacyRouter.FIRST, LegacyRouter.EXPANDED),
            SearchVersion.PAGED: (LegacyRouter.PAGED, LegacyRouter.PRE_CHOICE),
        }
        for variant in variants.get(search, ()):
            if router.get("sha256") == hashlib.sha256(variant.value.encode()).hexdigest():
                return variant
    return None


def summary(text: str) -> str:
    """Keep the directory preview on one line inside a Markdown code span."""
    value = " ".join("".join(c if c.isprintable() and c != "`" else " " for c in text).split())
    return value if len(value) <= 144 else value[:143].rstrip() + "…"


def directory(
    skills: list[dict[str, Any]],
    *,
    version: int = ROUTING_VERSION,
    search: SearchVersion = SearchVersion.SCOPE,
    legacy: LegacyRouter | None = None,
) -> dict[str, bytes]:
    """Render a stable index and bounded pages from validated package entrypoints."""
    if type(version) is not int or version not in (1, 2, ROUTING_VERSION):
        raise ValueError("Unsupported library routing version")
    groups: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for skill in skills:
        category, preview = skill.get("category"), skill.get("preview")
        if (
            not isinstance(category, str)
            or not re.fullmatch(r"[\w][\w ,&/-]{0,95}", category)
            or not isinstance(preview, str)
            or not 1 <= len(preview) <= 144
            or summary(preview) != preview
        ):
            raise ValueError("Invalid skill library category or preview")
        name = PurePosixPath(skill["entrypoint"]).parent.name
        if len(name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError("Invalid skill library name")
        groups[category].append((name, preview))

    files: dict[str, bytes] = {}
    pages: dict[str, list[tuple[str, list[str]]]] = defaultdict(list)
    for category, entries in sorted(groups.items()):
        entries.sort()
        for offset in range(0, len(entries), PAGE_SIZE):
            page = entries[offset : offset + PAGE_SIZE]
            path = f"pages/{len(files) + 1:04d}.md"
            pages[category].append((path, [name for name, _ in page]))
            lines = [f"# {category}", "", "[All categories](../index.md)", ""]
            lines.extend(f"- [{name}](../skills/{name}/SKILL.md) `{preview}`" for name, preview in page)
            files["library/" + path] = ("\n".join(lines) + "\n").encode()

    if version == 1:
        files[ROUTER] = _ORIGINAL_INSTRUCTIONS.encode()
        index = ["# Installed skills", "", "Choose a page by category and installed name.", ""]
        for category, rows in pages.items():
            index.extend([f"## {category} ({len(groups[category])})", ""])
            index.extend(f"- [{_span(names)}]({path})" for path, names in rows)
            index.append("")
        files["library/index.md"] = "\n".join(index).encode()
    else:
        instructions = {
            SearchVersion.PREVIEW: _PREVIEW_INSTRUCTIONS,
            SearchVersion.DETAILS: _DETAILS_INSTRUCTIONS,
            SearchVersion.OVERLAP: _OVERLAP_INSTRUCTIONS,
            SearchVersion.FOCUSED: legacy.value if legacy is not None else FOCUSED_INSTRUCTIONS,
            SearchVersion.PAGED: legacy.value
            if legacy in (LegacyRouter.PAGED, LegacyRouter.PRE_CHOICE)
            else INSTRUCTIONS,
            SearchVersion.VARIED: VARIED_INSTRUCTIONS,
            SearchVersion.ACTIONS: ACTIONS_INSTRUCTIONS,
            SearchVersion.RECOMMEND: RECOMMEND_INSTRUCTIONS,
            SearchVersion.TOPICS: RECOMMEND_INSTRUCTIONS,
            SearchVersion.GROUPS: RECOMMEND_INSTRUCTIONS,
            SearchVersion.BATCH: BATCH_INSTRUCTIONS,
            SearchVersion.REASONS: BATCH_INSTRUCTIONS,
            SearchVersion.PROMPT: BATCH_INSTRUCTIONS,
            SearchVersion.REQUIREMENTS: REQUIREMENTS_INSTRUCTIONS,
            SearchVersion.SCOPE: SCOPE_INSTRUCTIONS,
        }[search]
        files[ROUTER] = (_V2_INSTRUCTIONS if version == 2 else instructions).encode()
        files.update(_name_index(pages))
    return files


def _span(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{names[0]} – {names[-1]}"


def _row(label: str, path: str, names: list[str]) -> str:
    return f"- [{label}]({path}) " + " ".join(names) + "\n"


def _name_index(pages: dict[str, list[tuple[str, list[str]]]]) -> dict[str, bytes]:
    """Keep small selections together. Split larger lists at complete preview pages."""
    title = "# Installed skills\n"
    sections = [
        _row(category if len(rows) == 1 else f"{category} ({number}/{len(rows)})", path, names)
        for category, rows in pages.items()
        for number, (path, names) in enumerate(rows, 1)
    ]
    combined = (title + "\n" + "".join(sections)).encode()
    if len(combined) <= NAME_LIST_BYTES:
        return {"library/index.md": combined}

    files: dict[str, bytes] = {}
    index = [title]
    for category, rows in pages.items():
        heading = f"# {category}\n\n[All categories](../index.md)\n\n".encode()
        chunks: list[tuple[bytearray, list[str]]] = []
        for number, (path, names) in enumerate(rows, 1):
            line = _row(f"Page {number}", "../" + path, names).encode()
            if not chunks or len(chunks[-1][0]) + len(line) > NAME_LIST_BYTES:
                chunks.append((bytearray(heading), []))
            data, labels = chunks[-1]
            data.extend(line)
            labels.extend(names)
        for data, labels in chunks:
            path = f"names/{len(files) + 1:04d}.md"
            files["library/" + path] = bytes(data)
            label = category if len(chunks) == 1 else f"{category} ({_span(labels)})"
            index.append(f"- [{label}]({path})")
    files["library/index.md"] = ("\n".join(index) + "\n").encode()
    return files
