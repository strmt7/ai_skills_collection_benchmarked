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
        average = sum(self.lengths.values()) / max(count, 1) or 1
        norm = {key: 1.2 * (0.25 + 0.75 * length / average) for key, length in self.lengths.items()}
        for term, matches in self.postings.items():
            rarity = math.log((count + 1) / (len(matches) + 0.5))
            self.postings[term] = [(key, rarity * freq / (freq + norm[key])) for key, freq in matches]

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


class _Ranking:
    """Combine concise intent matches with evidence from the full instructions."""

    def __init__(self, documents: Iterable[Document], selected: set[_Term] | None) -> None:
        self._summary = _Field()
        self._full = _Field()
        for item in documents:
            if item.identifier in self._summary.lengths:
                raise ValueError(f"Duplicate skill ID: {item.identifier}")
            heading = _tokens(f"{item.name} {item.description}")
            self._summary.add(item.identifier, heading, phrases=True, selected=selected)
            self._full.add(item.identifier, heading + _tokens(item.instructions), phrases=False, selected=selected)
        self._summary.normalize()
        self._full.normalize()

    def rank(self, words: list[str]) -> list[str]:
        """Return positive lexical matches, breaking ties by catalog ID."""
        scores = self._full.scores(words, phrases=False)
        for key, score in self._summary.scores(words, phrases=True).items():
            scores[key] += score
        return sorted(scores, key=lambda key: (-scores[key], key))


def rank_task(documents: Iterable[Document], query: str) -> list[str]:
    """Rank one request without retaining postings for unrelated terms."""
    words = _tokens(query)
    return _Ranking(documents, {*words, *pairwise(words)}).rank(words)


class TaskIndex:
    """Build once when many requests will search the same documents."""

    def __init__(self, documents: Iterable[Document]) -> None:
        self._ranking = _Ranking(documents, None)

    def rank(self, query: str) -> list[str]:
        """Return positive lexical matches, breaking ties by catalog ID."""
        return self._ranking.rank(_tokens(query))
