"""Verify the grouped calculation against explicit allocations of chronological outcomes."""

from itertools import product
from typing import Any
from unittest import TestCase

from _paired_randomization import balanced_test


class BalancedTest(TestCase):
    def test_exhaustive_small_experiments(self) -> None:
        possible = ((False, False), (False, True), (True, False), (True, True))
        for n in (2, 4):
            orders = [list(order) for order in product((False, True), repeat=n) if sum(order) == n // 2]
            for outcomes in product(possible, repeat=n):
                nets = []
                for order in orders:
                    guided = sum(pair[0 if lead else 1] for pair, lead in zip(outcomes, order, strict=True))
                    default = sum(pair[1 if lead else 0] for pair, lead in zip(outcomes, order, strict=True))
                    nets.append(guided - default)
                for order, observed in zip(orders, nets, strict=True):
                    count = sum(abs(net) >= abs(observed) for net in nets)
                    self.assertEqual(
                        balanced_test(list(outcomes), order),
                        {
                            "observed_net": observed,
                            "as_extreme": count,
                            "assignments": len(orders),
                            "p_two_sided": count / len(orders),
                        },
                    )

    def test_thirty_pairs(self) -> None:
        order = [True] * 15 + [False] * 15
        outcomes = [(False, True)] * 15 + [(True, False)] * 15
        self.assertEqual(
            balanced_test(outcomes, order),
            {"observed_net": -30, "as_extreme": 2, "assignments": 155117520, "p_two_sided": 2 / 155117520},
        )
        self.assertEqual(balanced_test([(True, True), (False, False)] * 15, order)["as_extreme"], 155117520)

    def test_invalid_inputs(self) -> None:
        pair = (True, False)
        order = [True, False]
        cases: list[tuple[Any, Any]] = [
            ([], []),
            ([pair], [False]),
            ([pair, pair], [True]),
            ([pair, pair], [False, False]),
            ([pair, pair], [1, False]),
            ([pair, (True, 0)], order),
            ([pair, (False,)], order),
            ([pair, [True, False]], order),
            ((pair, pair), order),
            ([pair, pair], tuple(order)),
        ]
        for outcomes, assignments in cases:
            with self.subTest(outcomes=outcomes, assignments=assignments), self.assertRaises(ValueError):
                balanced_test(outcomes, assignments)
