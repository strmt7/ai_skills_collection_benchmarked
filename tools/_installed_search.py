"""Search a verified, extracted skill library offline. Uses only Python's standard library."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Collection, Iterable, Iterator
from itertools import pairwise
from pathlib import Path
from typing import Any

from _package_ranking import Document, _Ranking, _Term, _tokens

MAX_MANIFEST = 32 * 1024**2
MAX_INSTRUCTIONS = 64 * 1024**2
_ALIAS = r"[a-z0-9]+(?:-[a-z0-9]+)*"


def varied_order(index: _Ranking, words: list[str]) -> list[str]:
    """Keep the first hit and diversify nine previews within the leading 50 matches."""
    scores = index._full.scores(words, phrases=False)
    for key, value in index._summary.scores(words, phrases=True).items():
        scores[key] += value
    for key, value in index._body.scores(words, index._norms).items():
        scores[key] += value
    order = sorted(scores, key=lambda skill: (-scores[skill], skill))
    pool = order[:50]
    # A name or description match is stronger evidence of coverage than a body mention.
    headings: dict[str, set[str]] = {key: set() for key in pool}
    matches: dict[str, set[str]] = {key: set() for key in pool}
    for word in dict.fromkeys(words):
        for key, _ in index._summary.postings.get(word, ()):
            if key in headings:
                headings[key].add(word)
        for key, _ in index._full.postings.get(word, ()):
            if key in matches:
                matches[key].add(word)
    selected: list[str] = []
    covered: set[str] = set()

    def marginal(key: str) -> float:
        overlap = len(matches[key] & covered) / max(1, len(matches[key]))
        return scores[key] / (1 + overlap)

    while pool and len(selected) < 9:
        key = max(pool, key=marginal)
        selected.append(key)
        covered.update(headings[key])
        pool.remove(key)
    # Restore the entire unselected tail in its original order before pagination.
    return selected + pool + order[50:]


class TaskBatch:
    """Rank and explain independent requests from a single pass over the documents."""

    def __init__(
        self, documents: Iterable[Document], queries: tuple[str, ...], *, required_scope: frozenset[str] = frozenset()
    ) -> None:
        self._requests = [_tokens(query) for query in queries]
        terms: set[_Term] = set(required_scope)
        for words in self._requests:
            terms.update(words)
            terms.update(pairwise(words))
        self._index = _Ranking(documents, terms)
        # Keep corpus statistics and scores fixed. A constraint alone cannot create a hit.
        self._scope: set[str] | None = None
        if required_scope:
            headings = self._index._summary
            counts = headings.overlap(set(required_scope), set(headings.lengths))
            self._scope = {key for key, hits in counts.items() if hits == len(required_scope)}

    def rank(self, *, varied: bool) -> list[list[str]]:
        """Keep each request's original terms and ordering independent of the batch."""
        rankings = []
        for words in self._requests:
            order = varied_order(self._index, words) if varied else self._index.rank(words)
            if self._scope is not None:
                order = [key for key in order if key in self._scope]
            rankings.append(order)
        return rankings

    def explain(self, position: int, visible: list[str]) -> dict[str, dict[str, int]]:
        """Count distinct task words for the visible representatives only."""
        return self._index.explain(self._requests[position], visible)

    def decide(
        self,
        position: int,
        keys: list[str],
        allowed: Collection[str],
        topics: dict[str, _Topics],
        overlap: dict[str, dict[str, int]],
    ) -> str:
        """Check only the winner and only against the words in this task."""
        best = keys[0] if keys else None
        decision = recommendation(best, allowed, overlap[best]["scope"] if best is not None else 0)
        if decision == "candidate" and best is not None and best in topics:
            words = set(self._requests[position])
            if not any(group <= words for group in topics[best]):
                return "no_topic"
        return decision


def instruction_groups(keys: Iterable[str], digests: dict[str, str]) -> dict[str, list[str]]:
    """Keep the first ranked match for each exact file and preserve the other matching IDs in order."""
    first: dict[str, str] = {}
    groups: dict[str, list[str]] = {}
    for key in keys:
        digest = digests[key]
        if digest in first:
            groups[first[digest]].append(key)
        else:
            first[digest] = key
            groups[key] = []
    return groups


def _unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Repeated key in library manifest")
    return obj


def _read(root: Path, name: str, budget: int) -> bytes:
    path = root / name
    size = path.stat().st_size
    if path.resolve(strict=True) != path or not path.is_file() or size > budget:
        raise ValueError(f"Unexpected library file or size: {name}")
    with path.open("rb") as stream:
        raw = stream.read(size + 1)
    if len(raw) != size:
        raise ValueError("Library file size changed during lookup")
    return raw


def entries(manifest: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Index verified relative paths. Never use an ID as a filename."""
    rows: dict[str, dict[str, str]] = {}
    paths = set()
    for item in manifest["skills"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid skill record")
        key, path = item.get("id"), item.get("entrypoint")
        if (
            not isinstance(key, str)
            or not key
            or key in rows
            or not isinstance(path, str)
            or not re.fullmatch(rf"library/skills/{_ALIAS}/SKILL\.md", path)
            or path in paths
            or path not in manifest["files"]
            or not all(isinstance(item.get(field), str) for field in ("search_name", "search_description", "preview"))
            or len(item["search_name"]) > 256
            or len(item["search_description"]) > 4096
            or not 1 <= len(item["preview"]) <= 144
        ):
            raise ValueError("Invalid or duplicate library entry")
        rows[key] = item
        paths.add(path)
    if not rows:
        raise ValueError("Empty library")
    return rows


def instruction_paths(manifest: dict[str, Any], row: dict[str, str]) -> tuple[str, ...]:
    """Check the installed view first and rank the original checkout text if links changed."""
    name = row["entrypoint"].split("/")[2]
    maintained = manifest["variant"] == "maintained"
    path = row.get("maintained_entrypoint" if maintained else "source_entrypoint")
    folder = f"included/improved/skills/{name}" if maintained else f"sources/{name}"
    if path != f"{folder}/SKILL.md" or path not in manifest["files"]:
        raise ValueError("Unexpected instruction path")
    original = f"{folder}/provenance/checkout/SKILL.md"
    if maintained and ("git_blob" not in manifest["files"][path] or original in manifest["files"]):
        if original not in manifest["files"]:
            raise ValueError("Missing maintained checkout text")
        return path, original
    return (path,)


def _checked(root: Path, manifest: dict[str, Any], path: str, budget: int) -> bytes:
    raw = _read(root, path, budget)
    if hashlib.sha256(raw).hexdigest() != manifest["files"][path]["sha256"]:
        raise ValueError(f"Instruction digest mismatch: {path}")
    return raw


def _documents(
    root: Path,
    manifest: dict[str, Any],
    rows: dict[str, dict[str, str]],
    digests: dict[str, str] | None = None,
) -> Iterator[Document]:
    """Read only the selected variant's verified ranking inputs."""
    remaining = MAX_INSTRUCTIONS
    for key, row in rows.items():
        for path in instruction_paths(manifest, row):
            raw = _checked(root, manifest, path, remaining)
            remaining -= len(raw)
        # The last verified file is the original checkout text, even when installation rebased links.
        if digests is not None:
            digests[key] = manifest["files"][path]["sha256"]
        yield Document(key, row["search_name"], row["search_description"], raw.decode("utf-8"))


def _focused(counts: dict[str, int]) -> bool:
    """Require a name or description hit and a strict majority of distinct task words."""
    scope = counts["scope"]
    return scope > 0 and scope + counts["instructions_only"] > counts["missing"]


def compatibility_footer(note: object) -> bytes:
    """Keep the original compatibility note short and separate from ranking text."""
    if not isinstance(note, str) or not 1 <= len(note) <= 240 or not note.isprintable() or note.strip() != note:
        raise ValueError("Invalid compatibility note")
    return f"\n**Compatibility** {note}\n".encode()


def check_compatibility(raw: bytes, row: dict[str, Any], *, original: bool) -> None:
    """Bind the displayed note to the verified original wrapper."""
    if "compatibility" in row:
        if not original or not raw.endswith(compatibility_footer(row["compatibility"])):
            raise ValueError("Wrapper and compatibility note differ")
    elif original and b"\n**Compatibility** " in raw:
        raise ValueError("Missing compatibility note")


ACTIONS = frozenset(
    {
        "read-prompt",
        "read-code",
        "search-code",
        "edit-code",
        "read-tests",
        "write-tests",
        "run-tests",
        "run-pytest",
        "run-mutations",
    }
)
MAX_ACTIONS_FILE = 4096


def procedures(raw: bytes) -> dict[str, list[str]]:
    """Validate the entire declaration even when the caller only needs required actions."""
    return _rules(raw)[0]


_Topics = set[frozenset[str]]


def _topic_groups(raw: object) -> _Topics:
    """A topic is a word or an unordered group of required words. Any complete topic suffices."""
    if not isinstance(raw, list) or not 1 <= len(raw) <= 16:
        raise ValueError("Expected one to sixteen topics")
    groups: _Topics = set()
    for item in raw:
        if isinstance(item, str):
            words = [item]
        elif isinstance(item, list) and 2 <= len(item) <= 8:
            words = item
        else:
            raise ValueError("Expected a word or a group of two to eight words")
        if any(not isinstance(word, str) or not 2 <= len(word) <= 64 or _tokens(word) != [word] for word in words):
            raise ValueError("Expected normalized topic words")
        group = frozenset(words)
        if len(group) != len(words) or group in groups:
            raise ValueError("Duplicate topic or repeated word within a group")
        groups.add(group)
    return groups


def _rules(raw: bytes) -> tuple[dict[str, list[str]], _Topics]:
    """Topic terms constrain suggestions only. They never confer permissions."""
    data = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(data, dict):
        raise ValueError("Invalid procedure declaration")
    topics = _topic_groups(data.pop("$topics")) if "$topics" in data else set()
    if not 1 <= len(data) <= 8:
        raise ValueError("Expected one to eight procedures")
    result = {}
    for label, required in data.items():
        if (
            not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", label)
            or len(label) > 64
            or not isinstance(required, list)
            or not required
            or any(not isinstance(action, str) or action not in ACTIONS for action in required)
            or len(set(required)) != len(required)
        ):
            raise ValueError("Invalid procedure or required actions")
        result[label] = required
    return result, topics


def eligible(
    root: Path, manifest: dict[str, Any], rows: dict[str, dict[str, str]], available: set[str]
) -> tuple[dict[str, list[str]], dict[str, int]]:
    """Identify usable procedures. Never infer permissions or available tools from the host."""
    allowed, excluded, _ = _availability(root, manifest, rows, available)
    return allowed, _exclusion_counts(excluded)


def _exclusion_counts(excluded: dict[str, str]) -> dict[str, int]:
    counts = Counter(excluded.values())
    return {reason: counts[reason] for reason in ("undeclared", "missing_actions", "manual_only")}


def _declaration(root: Path, manifest: dict[str, Any], row: dict[str, str]) -> tuple[dict[str, list[str]], _Topics]:
    source = instruction_paths(manifest, row)[0]
    path = source.removesuffix("SKILL.md") + "references/actions.json"
    if path not in manifest["files"]:
        return {}, set()
    return _rules(_checked(root, manifest, path, MAX_ACTIONS_FILE))


def _manual_only(wrapper: bytes) -> bool:
    # Maintained library wrappers use a single canonical frontmatter flag.
    return b"\ndisable-model-invocation: true\n" in wrapper


def _requirements(
    root: Path, manifest: dict[str, Any], row: dict[str, str], wrapper: bytes, available: set[str] | None
) -> dict[str, Any]:
    """Describe the selected guide without suggesting it or assuming permissions."""
    options, topics = _declaration(root, manifest, row)
    result: dict[str, Any] = {
        "manual_only": _manual_only(wrapper),
        "required_actions": options,
        "topics": sorted(sorted(group) for group in topics),
    }
    if available is not None:
        result["missing_actions"] = {
            label: [action for action in required if action not in available] for label, required in options.items()
        }
    return result


def _availability(
    root: Path, manifest: dict[str, Any], rows: dict[str, dict[str, str]], available: set[str]
) -> tuple[dict[str, list[str]], dict[str, str], dict[str, _Topics]]:
    """Record exactly one reason per excluded guide so counts and explanations always agree."""
    if manifest["variant"] != "maintained":
        raise ValueError("--can requires a maintained library")
    topics: dict[str, _Topics] = {}
    allowed: dict[str, list[str]] = {}
    excluded: dict[str, str] = {}
    for key, row in rows.items():
        options, terms = _declaration(root, manifest, row)
        if not options:
            excluded[key] = "undeclared"
            continue
        wrapper = _checked(root, manifest, row["entrypoint"], MAX_INSTRUCTIONS)
        check_compatibility(wrapper, row, original=False)
        if _manual_only(wrapper):
            excluded[key] = "manual_only"
            continue
        usable = sorted(label for label, required in options.items() if available.issuperset(required))
        if usable:
            allowed[key] = usable
            if terms:
                topics[key] = terms
        else:
            excluded[key] = "missing_actions"
    return allowed, excluded, topics


def recommendation(best: str | None, allowed: Collection[str], scope: int) -> str:
    """Consider only the unfiltered winner. Never promote a substitute."""
    if best is None:
        return "no_match"
    if best not in allowed:
        return "unavailable"
    if not scope:
        return "no_scope"
    return "candidate"


def _scope_terms(terms: tuple[str, ...]) -> frozenset[str]:
    """Reject phrases, ignored words and lossy splits instead of silently weakening a filter."""
    if len(terms) > 8:
        raise ValueError("Supply at most eight --require-scope terms")
    words = set()
    for term in terms:
        word = unicodedata.normalize("NFKC", term).casefold()
        if not 1 <= len(word) <= 64 or _tokens(term) != [word]:
            raise ValueError("--require-scope needs one searchable word of up to 64 characters per flag")
        words.add(word)
    return frozenset(words)


def search(
    root: Path,
    query: str,
    *,
    exact: bool,
    limit: int,
    offset: int | None = None,
    details: bool = False,
    explain: bool = False,
    focused: bool = False,
    varied: bool = False,
    distinct: bool = False,
    can: Iterable[str] | None = None,
    recommend: bool = False,
    requirements: bool = False,
    require_scope: tuple[str, ...] = (),
    also: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Verify one library and return a page per query. Exact IDs never fall back to ranking."""
    if require_scope and (exact or recommend):
        raise ValueError("--require-scope requires --task without --recommend")
    required = _scope_terms(require_scope)
    available = None if can is None else set(can)
    if recommend and (exact or not available or offset is not None or varied or focused or distinct or limit != 1):
        raise ValueError("--recommend requires --task, --can and a single result without paging or other filters")
    if requirements and not exact:
        raise ValueError("--requirements requires --id")
    if available is not None and ((exact and not requirements) or not available or not available <= ACTIONS):
        raise ValueError("--can requires known actions with --task or --id --requirements")
    if offset is not None and (exact or offset < 0):
        raise ValueError("--offset requires --task and a nonnegative count")
    if exact and varied:
        raise ValueError("--varied requires --task")
    if exact and distinct:
        raise ValueError("--distinct requires --task")
    if exact and focused:
        raise ValueError("--focused requires --task")
    if exact and explain:
        raise ValueError("--explain requires --task")
    if exact and also:
        raise ValueError("--also requires --task")
    if len(also) > 7:
        raise ValueError("Supply at most eight searches per lookup")
    queries = (query, *also)
    if not 1 <= limit <= 5 or any(not text.strip() or len(text) > 4096 for text in queries):
        raise ValueError("Supply 1–4096 characters and a limit from 1 to 5")
    manifest = json.loads(_read(root, "package-manifest.json", MAX_MANIFEST), object_pairs_hook=_unique)
    if (
        not isinstance(manifest, dict)
        or type(manifest.get("routing_version")) is not int
        or manifest["routing_version"] != 3
        or manifest.get("variant") not in ("original", "maintained")
        or not isinstance(manifest.get("skills"), list)
        or not isinstance(manifest.get("files"), dict)
    ):
        raise ValueError("Expected a version 3 library directory")
    if requirements and manifest["variant"] != "maintained":
        raise ValueError("--requirements requires a maintained library")
    rows = entries(manifest)
    availability: dict[str, int] | None = None
    usable: dict[str, list[str]] = {}
    excluded: dict[str, str] = {}
    topics: dict[str, _Topics] = {}
    if available is not None and not exact:
        usable, excluded, topics = _availability(root, manifest, rows, available)
        if not recommend:
            rows = {key: rows[key] for key in usable}
        availability = {"eligible": len(usable), **_exclusion_counts(excluded)}

    start = offset or 0
    end = start + limit
    digests: dict[str, str] | None = {} if distinct else None
    batch = None
    if exact:
        rankings = [[query] if query in rows else []]
    else:
        batch = TaskBatch(_documents(root, manifest, rows, digests), queries, required_scope=required)
        rankings = batch.rank(varied=varied)
        if digests is not None and available is not None:
            # The same instructions can have different usable procedures.
            digests = {key: digest + ":" + ",".join(usable[key]) for key, digest in digests.items()}

    # Eligibility already verified every usable wrapper in this invocation.
    checked = set(usable)
    pages = []
    for position, keys in enumerate(rankings):
        result: dict[str, Any] = {}
        if availability is not None:
            result["availability"] = availability.copy()
        overlap: dict[str, dict[str, int]] = {}
        groups: dict[str, list[str]] = {}
        if batch is not None:
            if focused:
                overlap = batch.explain(position, keys)
                keys = [key for key in keys if _focused(overlap[key])]
            if digests is not None:
                groups = instruction_groups(keys, digests)
                keys = list(groups)
            if (explain or recommend) and not focused:
                overlap = batch.explain(position, keys[start:end])
            if recommend:
                decision = batch.decide(position, keys, usable, topics, overlap)
                result["decision"] = decision
                if explain and decision == "unavailable":
                    result["unavailable_reason"] = excluded[keys[0]]
                keys = keys[:1] if decision == "candidate" else []
        matches = []
        for key in keys[start:end]:
            row = rows[key]
            scope = {"id": key, "description": row["search_description"]} if details else {"preview": row["preview"]}
            match: dict[str, Any] = {"entrypoint": row["entrypoint"], **scope}
            if key not in checked:
                wrapper = _checked(root, manifest, row["entrypoint"], MAX_INSTRUCTIONS)
                check_compatibility(wrapper, row, original=manifest["variant"] == "original")
                if requirements:
                    match["requirements"] = _requirements(root, manifest, row, wrapper, available)
                checked.add(key)
            if availability is not None:
                match["procedures"] = usable[key].copy()
            if "compatibility" in row:
                match["compatibility"] = row["compatibility"]
            if explain:
                match["overlap"] = overlap[key]
            if distinct:
                if details:
                    match["same_instruction_ids"] = groups[key]
                else:
                    match["other_matches"] = len(groups[key])
            matches.append(match)
        pages.append({**result, "matches": matches, "more": len(keys) > end})
    return {"pages": pages} if also else pages[0]


def build_parser() -> argparse.ArgumentParser:
    """Describe the two lookup modes for a local library."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--task", help="Short task description to rank against installed instructions")
    mode.add_argument("--id", help="Exact catalog ID")
    parser.add_argument(
        "--requirements",
        action="store_true",
        help="Inspect a maintained --id and report any gaps against supplied --can actions",
    )
    parser.add_argument(
        "--also", action="append", default=[], help="Add up to seven independent tasks with the same options"
    )
    parser.add_argument(
        "--can",
        action="append",
        choices=sorted(ACTIONS),
        help="Repeat for each available action. Filter maintained tasks or compare with --id --requirements.",
    )
    parser.add_argument(
        "--recommend",
        action="store_true",
        help="With --can, offer only the full library's first match if available and matched by name or description",
    )
    parser.add_argument(
        "--require-scope",
        action="append",
        default=[],
        metavar="WORD",
        help="Keep task matches with this word in the name or description. Repeat for all required words.",
    )
    parser.add_argument("--limit", type=int, help="Return 1 to 5 matches (default 3, only 1 with --recommend)")
    parser.add_argument("--offset", type=int, help="Skip this many matching --task results after filtering")
    parser.add_argument(
        "--details", action="store_true", help="Show catalog IDs and full descriptions instead of previews"
    )
    parser.add_argument(
        "--explain",
        action="store_true",
        help="Count task words by match location. With --recommend, explain why the winner was unavailable.",
    )
    parser.add_argument(
        "--focused",
        action="store_true",
        help="Require a name or description match and more than half of distinct task words anywhere in the skill",
    )
    parser.add_argument(
        "--varied", action="store_true", help="Diversify the first nine --task results for multi-part requests"
    )
    parser.add_argument(
        "--distinct", action="store_true", help="Group matching copies of identical instructions before paging"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Search relative to the installed program, independent of the working directory."""
    args = build_parser().parse_args(argv)
    exact = args.id is not None
    try:
        result = search(
            Path(__file__).resolve().parents[2],
            args.id if exact else args.task,
            exact=exact,
            also=tuple(args.also),
            limit=args.limit if args.limit is not None else (1 if args.recommend else 3),
            recommend=args.recommend,
            requirements=args.requirements,
            require_scope=tuple(args.require_scope),
            offset=args.offset,
            details=args.details,
            explain=args.explain,
            focused=args.focused,
            varied=args.varied,
            distinct=args.distinct,
            can=args.can,
        )
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
