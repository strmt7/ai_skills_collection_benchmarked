"""Disposable examples for the isolation study. Some cases intentionally fail."""

import os

import pytest
from stock import reserve


def inventory():
    return {"limit": 4, "holds": [1]}


shared = inventory()


@pytest.mark.parametrize("stock", [shared], ids=["stock"])
@pytest.mark.parametrize("operation", ["reserve", "inspect"])
def test_inventory(stock, operation):
    mode = os.environ["STOCK_SETUP"]
    if mode == "shallow":
        stock = stock.copy()
    elif mode == "fresh":
        stock = inventory()
    assert stock["holds"] == [1], f"initial holds {stock['holds']}"
    if operation == "reserve":
        assert reserve(stock, 2)
        assert stock["holds"] == [1, 2]


def test_rejection():
    stock = inventory()
    snapshot = os.environ["STOCK_SETUP"] == "snapshot"
    before = tuple(stock["holds"]) if snapshot else stock.copy()
    assert reserve(stock, 4) is False
    after = tuple(stock["holds"]) if snapshot else stock
    assert after == before, f"changed holds {before} to {after}"
