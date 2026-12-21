"""Lexical ranking for skill discovery. Instruction text is data and never returned as a search result."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

# Reduce the influence of English function words without dropping negation.
_STOP = frozenset(
    [
        "a",
        "above",
        "after",
        "again",
        "against",
        "all",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "being",
        "below",
        "between",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "doing",
        "down",
        "during",
        "each",
        "few",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "he",
        "her",
        "here",
        "hers",
        "herself",
        "him",
        "himself",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "itself",
        "just",
        "may",
        "me",
        "more",
        "most",
        "must",
        "my",
        "myself",
        "of",
        "off",
        "on",
        "once",
        "only",
        "or",
        "other",
        "our",
        "ours",
        "ourselves",
        "out",
        "over",
        "own",
        "please",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "theirs",
        "them",
        "themselves",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "until",
        "up",
        "very",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "yours",
        "yourself",
        "yourselves",
    ]
)


@dataclass(frozen=True, slots=True)
class Document:
    """One skill variant, identified by its catalog ID."""

    identifier: str
    name: str
    description: str
    instructions: str


def _tokens(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return [word for word in re.findall(r"[^\W_]+(?:\+{1,2}|#)?", normalized) if word not in _STOP]


_Term = str | tuple[str, str]


def _length_norms(lengths: dict[str, int]) -> dict[str, float]:
    average = sum(lengths.values()) / max(len(lengths), 1) or 1
    return {key: 1.2 * (0.25 + 0.75 * length / average) for key, length in lengths.items()}


class _Field:
    """BM25 postings with independent length normalization per field."""

    def __init__(self) -> None:
        self.lengths: dict[str, int] = {}
        self.postings: dict[_Term, list[tuple[str, float]]] = defaultdict(list)

    def add(self, identifier: str, tokens: list[str], *, phrases: bool, selected: set[_Term] | None) -> None:
        # Keep all positions for length normalization and phrase adjacency.
        self.lengths[identifier] = len(tokens)
        counts = Counter(tokens) if selected is None else Counter(word for word in tokens if word in selected)
        for word, frequency in counts.items():
            self.postings[word].append((identifier, frequency))
        if phrases:
            for pair in set(pairwise(tokens)):
                if selected is None or pair in selected:
                    self.postings[pair].append((identifier, 1))

    def normalize(self) -> None:
        count = len(self.lengths)
        norm = _length_norms(self.lengths)
        for term, matches in self.postings.items():
            rarity = math.log((count + 1) / (len(matches) + 0.5))
            self.postings[term] = [(key, rarity * freq / (freq + norm[key])) for key, freq in matches]

    def overlap(self, terms: set[str], selected: set[str]) -> Counter[str]:
        """Count each matching word once, regardless of frequency or phrase bonuses."""
        return Counter(key for term in terms for key, _ in self.postings.get(term, ()) if key in selected)

    def scores(self, words: list[str], *, phrases: bool) -> dict[str, float]:
        scores: dict[str, float] = defaultdict(float)
        for word, frequency in Counter(words).items():
            weight = 1 + math.log(frequency)
            for key, value in self.postings.get(word, ()):
                scores[key] += value * weight
        if phrases:
            for pair in dict.fromkeys(pairwise(words)):
                for key, value in self.postings.get(pair, ()):
                    scores[key] += value
        return scores


class _BodyPairs:
    """Index adjacency once per document, without storing a float for every match."""

    def __init__(self) -> None:
        self.postings: dict[str, dict[str, str | list[str]]] = defaultdict(dict)
        self.lengths: dict[str, int] = {}

    def add(self, key: str, tokens: list[str], selected: set[_Term] | None) -> None:
        self.lengths[key] = len(tokens)
        for left, right in pairwise(tokens):
            if selected is not None and (left not in selected or (left, right) not in selected):
                continue
            # Most pairs are unique. Allocate a list only for a second document.
            terms = self.postings[left]
            docs = terms.get(right)
            if docs is None:
                terms[right] = key
            elif isinstance(docs, str):
                if docs != key:
                    terms[right] = [docs, key]
            elif docs[-1] != key:
                docs.append(key)

    def scores(self, words: list[str], norms: dict[str, float]) -> dict[str, float]:
        scores: dict[str, float] = defaultdict(float)
        for left, right in dict.fromkeys(pairwise(words)):
            matches = self.postings.get(left, {}).get(right)
            if matches is not None:
                if isinstance(matches, str):
                    matches = [matches]
                rarity = math.log((len(norms) + 1) / (len(matches) + 0.5))
                for key in matches:
                    scores[key] += rarity / (1 + norms[key])
        return scores


class _Ranking:
    """Combine concise intent matches with evidence from the full instructions."""

    def __init__(self, documents: Iterable[Document], selected: set[_Term] | None) -> None:
        self._summary = _Field()
        self._full = _Field()
        self._body = _BodyPairs()
        vocabulary: dict[str, str] = {}
        want_pairs = selected is None or any(isinstance(term, tuple) for term in selected)
        for item in documents:
            if item.identifier in self._summary.lengths:
                raise ValueError(f"Duplicate skill ID: {item.identifier}")
            heading = _tokens(f"{item.name} {item.description}")
            self._summary.add(item.identifier, heading, phrases=True, selected=selected)
            body = _tokens(item.instructions)
            # Share repeated words across the reusable index without global interning.
            if selected is None:
                body = [vocabulary.setdefault(word, word) for word in body]
            self._full.add(item.identifier, heading + body, phrases=False, selected=selected)
            if want_pairs:
                self._body.add(item.identifier, body, selected)
        self._summary.normalize()
        self._full.normalize()
        self._norms = _length_norms(self._body.lengths)

    def rank(self, words: list[str]) -> list[str]:
        """Return positive lexical matches, breaking ties by catalog ID."""
        scores = self._full.scores(words, phrases=False)
        for key, score in self._summary.scores(words, phrases=True).items():
            scores[key] += score
        for key, score in self._body.scores(words, self._norms).items():
            scores[key] += score
        return sorted(scores, key=lambda key: (-scores[key], key))

    def explain(self, words: list[str], shortlist: list[str]) -> dict[str, dict[str, int]]:
        """Partition the normalized query using the same postings that produced the ranking."""
        terms = set(words)
        selected = set(shortlist)
        scope = self._summary.overlap(terms, selected)
        full = self._full.overlap(terms, selected)
        return {
            key: {
                "scope": scope[key],
                "instructions_only": full[key] - scope[key],
                "missing": len(terms) - full[key],
            }
            for key in shortlist
        }


def _request_index(documents: Iterable[Document], words: list[str]) -> _Ranking:
    return _Ranking(documents, {*words, *pairwise(words)})


def rank_task(documents: Iterable[Document], query: str) -> list[str]:
    """Rank one request without retaining postings for unrelated terms."""
    words = _tokens(query)
    return _request_index(documents, words).rank(words)


def rank_with_overlap(
    documents: Iterable[Document], query: str, *, limit: int
) -> tuple[list[str], dict[str, dict[str, int]]]:
    """Keep the entire ordering for pagination and explain only the returned matches."""
    words = _tokens(query)
    index = _request_index(documents, words)
    keys = index.rank(words)
    return keys, index.explain(words, keys[:limit])


class TaskIndex:
    """Build once when many requests will search the same documents."""

    def __init__(self, documents: Iterable[Document]) -> None:
        self._ranking = _Ranking(documents, None)

    def rank(self, query: str) -> list[str]:
        """Return positive lexical matches, breaking ties by catalog ID."""
        return self._ranking.rank(_tokens(query))
