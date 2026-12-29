"""Advisory lexical overlap review on verified publisher prompts, without labels or answers."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Collection
from typing import Any

WIDTH = 5
MIN_WINDOWS = 10
MIN_PERCENT = 80


class OverlapIndex:
    """Compare each pair once by indexing distinct token windows in earlier rows."""

    def __init__(self) -> None:
        self._postings: dict[tuple[str, ...], list[str]] = defaultdict(list)
        self._positions: dict[str, int] = {}
        self._sizes: dict[str, int] = {}
        self._neighbors: dict[str, set[str]] = defaultdict(set)
        self._short: set[str] = set()
        self._drafts: list[tuple[int, int, str]] = []

    def add(self, identity: str, prompt: str) -> None:
        self._positions[identity] = len(self._positions) + 1
        tokens = tuple(re.findall(r"\w+|[^\w\s]", unicodedata.normalize("NFKC", prompt).casefold()))
        windows = {tokens[i : i + WIDTH] for i in range(len(tokens) - WIDTH + 1)}
        if len(windows) < MIN_WINDOWS:
            self._short.add(identity)
            return
        self._sizes[identity] = len(windows)
        hits: Counter[str] = Counter()
        for window in windows:
            earlier = self._postings[window]
            hits.update(earlier)
            earlier.append(identity)
        for other, shared in hits.items():
            union = len(windows) + self._sizes[other] - shared
            if 100 * shared >= MIN_PERCENT * union:
                self._neighbors[identity].add(other)
                self._neighbors[other].add(identity)

    def flagged(self) -> set[str]:
        """Include every member of a linked group and every unscreenable row."""
        return self._short.union(self._neighbors)

    def draft(self, manifest: int, pair: int, identity: str) -> None:
        """Remember one-based positions only after the pair has passed exact checks."""
        self._drafts.append((manifest, pair, identity))

    def _groups(self) -> dict[str, int]:
        """Assign stable group numbers independent of input and traversal order."""
        groups: dict[str, int] = {}
        number = 0
        for seed in sorted(self._neighbors):
            if seed in groups:
                continue
            number += 1
            groups[seed] = number
            pending = [seed]
            while pending:
                for node in self._neighbors[pending.pop()]:
                    if node not in groups:
                        groups[node] = number
                        pending.append(node)
        return groups

    def _details(self, groups: dict[str, int], excluded: set[str]) -> list[dict[str, Any]]:
        """Locate the original rows for each group touched by a draft without exporting its text."""
        selected = {groups[key] for _, _, key in self._drafts if key in groups}
        members: dict[int, list[str]] = defaultdict(list)
        for key, group in groups.items():
            if group in selected:
                members[group].append(key)
        positions = self._positions
        return [
            {
                "group": group,
                "rows": sorted(positions[key] for key in keys),
                "excluded_rows": sorted(positions[key] for key in keys if key in excluded),
                "links": sorted(
                    [positions[key], positions[other]]
                    for key in keys
                    for other in self._neighbors[key]
                    if positions[key] < positions[other]
                ),
            }
            for group, keys in sorted(members.items())
        ]

    def report(self, remaining: Collection[str]) -> dict[str, Any]:
        """Trace connections through all rows, even those omitted from the drafts."""
        graph = self._neighbors
        groups = self._groups()
        sizes = Counter(groups.values())
        excluded = graph.keys() - remaining
        exposed = {groups[node] for node in excluded}
        direct = {node for prior in excluded for node in graph[prior] if node in remaining}
        review = []
        for manifest, pair, identity in self._drafts:
            if identity in self._short:
                review.append({"manifest": manifest, "pair": pair, "reason": "too_short"})
            elif identity in groups:
                group = groups[identity]
                reason = "direct" if identity in direct else "indirect" if group in exposed else "related"
                review.append({"manifest": manifest, "pair": pair, "reason": reason, "group": group})
        return {
            "unicode_version": unicodedata.unidata_version,
            "window_tokens": WIDTH,
            "minimum_windows": MIN_WINDOWS,
            "minimum_jaccard_percent": MIN_PERCENT,
            "screened_rows": len(self._sizes),
            "too_short": len(self._short),
            "linked_pairs": sum(map(len, graph.values())) // 2,
            "linked_rows": len(groups),
            "groups": len(sizes),
            "largest_group": max(sizes.values(), default=0),
            "direct_candidates": len(direct),
            "candidates_in_exposed_groups": sum(sizes[g] for g in exposed) - len(excluded),
            "draft_review": review,
            "draft_groups": self._details(groups, excluded),
        }
