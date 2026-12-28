"""Separate development requests that share a publisher family or a lexical ranking input."""

from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Iterable, Set
from dataclasses import dataclass

from _package_ranking import _tokens


@dataclass(frozen=True)
class Request:
    id: str
    original_id: str
    query: str


@dataclass(frozen=True)
class Cohort:
    exposed: frozenset[str]
    representatives: frozenset[str]


def cohort(requests: Iterable[Request], prior: Set[str]) -> Cohort:
    """Resolve earlier SHA-256 IDs and choose one usable request per connected component.

    Older rosters record only the first 16 hex digits. Resolve those against
    the whole split before filtering. Keep unsearchable siblings in the graph
    so an input limit cannot turn a previous family into a new one.
    """
    links: dict[str, set[str]] = {}
    anchors: dict[tuple[str, ...], str] = {}
    resolved: dict[str, str] = {}
    usable: set[str] = set()
    for row in requests:
        if not all(isinstance(field, str) and field.strip() for field in (row.id, row.original_id, row.query)):
            raise ValueError("Missing request ID, family or text")
        key = hashlib.sha256(row.id.encode()).hexdigest()
        if key in links:
            raise ValueError("Duplicate request ID")
        links[key] = set()
        for identity in (key, key[:16]):
            if identity in prior and identity in resolved:
                raise ValueError("Ambiguous historical ID")
            if identity in prior:
                resolved[identity] = key
        terms = _tokens(row.query)
        if terms and len(row.query) <= 4096:
            usable.add(key)
        # One edge to the first occurrence suffices even for very large families.
        # Do not merge every stop-word-only request into a single component.
        text = (
            ("terms", *terms)
            if terms
            else ("text", " ".join(unicodedata.normalize("NFKC", row.query).casefold().split()))
        )
        for entity in (("family", row.original_id), text):
            first = anchors.setdefault(entity, key)
            if first != key:
                links[key].add(first)
                links[first].add(key)

    if resolved.keys() != prior:
        raise ValueError("Historical request missing from split")
    known = set(resolved.values())
    exposed: set[str] = set()
    selected: set[str] = set()
    while links:
        seed, pending = links.popitem()
        members = {seed}
        while pending:
            key = pending.pop()
            if key not in members:
                members.add(key)
                pending.update(links.pop(key) - members)
        if not members.isdisjoint(known):
            exposed.update(members)
        elif candidates := members & usable:
            selected.add(min(candidates))
    return Cohort(frozenset(exposed), frozenset(selected))
