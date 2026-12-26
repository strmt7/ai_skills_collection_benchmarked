"""Rank offline package lookup results and paginate the complete ordering."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from itertools import pairwise
from typing import Any

from _package_ranking import Document, _Ranking, _Term, _tokens


def _words(text: str) -> set[str]:
    """Keep language suffixes such as C++ and C# while splitting slug separators."""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return set(re.findall(r"[^\W_]+(?:\+{1,2}|#)?", normalized))


def check_window(limit: int, offset: int) -> None:
    """Reject invalid pages before reading package contents."""
    if not 1 <= limit <= 25 or offset < 0:
        raise ValueError("Use a limit of 1 to 25 and a nonnegative offset")


def window(items: list[dict[str, Any]], limit: int, offset: int) -> dict[str, Any]:
    """Build the same paged response for metadata and task discovery."""
    end = offset + limit
    return {
        "total": len(items),
        "next_offset": end if end < len(items) else None,
        "matches": items[offset:end],
    }


def page(entries: Iterable[dict[str, Any]], query: str, *, maintained: bool, limit: int, offset: int) -> dict[str, Any]:
    """Match all query words and paginate in stable order, independent of input order."""
    terms = _words(query)
    if query and not terms:
        raise ValueError("Enter at least one word or omit the query to browse")
    check_window(limit, offset)
    exact = query.strip().casefold()
    hits = []
    for item in entries:
        overlay = item["maintained"]
        if maintained and overlay is None:
            continue
        aliases = [item["install_name"]]
        if overlay:
            aliases.append(overlay["install_name"])
        names = _words(" ".join([*aliases, item["name"]]))
        if exact == item["id"].casefold():
            rank = 0
        elif exact in (alias.casefold() for alias in aliases):
            rank = 1
        elif exact == item["name"].casefold():
            rank = 2
        elif terms <= names:
            rank = 3
        else:
            metadata = [item["description"], item["category"], item["source_repo"]]
            if maintained:
                metadata.append(overlay["description"])
            if not terms <= names | _words(" ".join(metadata)):
                continue
            rank = 4
        hits.append((rank, item["id"], item))
    hits.sort(key=lambda hit: (hit[0], hit[1]))
    return window([item for _, _, item in hits], limit, offset)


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

    def __init__(self, documents: Iterable[Document], queries: tuple[str, ...]) -> None:
        self._requests = [_tokens(query) for query in queries]
        terms: set[_Term] = set()
        for words in self._requests:
            terms.update(words)
            terms.update(pairwise(words))
        self._index = _Ranking(documents, terms)

    def rank(self, *, varied: bool) -> list[list[str]]:
        """Keep each request's original terms and ordering independent of the batch."""
        return [varied_order(self._index, words) if varied else self._index.rank(words) for words in self._requests]

    def explain(self, position: int, visible: list[str]) -> dict[str, dict[str, int]]:
        """Count distinct task words for the visible representatives only."""
        return self._index.explain(self._requests[position], visible)


def rank_queries(documents: Iterable[Document], queries: tuple[str, ...], *, varied: bool) -> list[list[str]]:
    """Return all rankings without retaining the shared index."""
    return TaskBatch(documents, queries).rank(varied=varied)


def rank_varied(documents: Iterable[Document], query: str) -> list[str]:
    """Diversify one request using the same index as batched task search."""
    return rank_queries(documents, (query,), varied=True)[0]
