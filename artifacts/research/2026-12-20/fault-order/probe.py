"""Exercise all paired schedules of three tests in independent pytest processes."""

import itertools
import json
from pathlib import Path
import runpy
import sys
import tempfile


def main():
    sys.path.insert(0, str(Path("tools").resolve()))
    helpers = runpy.run_path("tests/test_pytest_feedback.py")
    observe = helpers["_observe"]
    detect = helpers["intact"].fault_detections
    witness = helpers["_node"]("test_difference")
    draft = """from arithmetic import difference
cache = []

def test_read():
    assert not cache

def test_write():
    cache.append(1)

def test_difference():
    assert difference(7, 2) == 5
"""
    runs = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for order in itertools.permutations(range(3)):
            for operation in ("-", "+"):
                (root / "arithmetic.py").write_text(f"def difference(a, b): return a {operation} b\n", encoding="utf-8")
                (root / "conftest.py").write_text(
                    f"def pytest_collection_modifyitems(items):\n    items[:] = [items[i] for i in {order}]\n",
                    encoding="utf-8",
                )
                report = observe(root, draft, track=True)
                failures = int(order.index(1) < order.index(0)) + int(operation == "+")
                assert report["events"].get("call.failed", 0) == failures
                runs[order, operation] = report
    rejected = valid = confounded = 0
    for (left, op), reference in runs.items():
        if op != "-":
            continue
        for (right, mutation), altered in runs.items():
            if left == right:
                assert detect(reference, altered) == ([witness] if mutation == "+" else [])
                valid += 1
                continue
            if mutation == "-" and reference["outcome"] == "clean" and altered["outcome"] == "failed":
                confounded += 1
            try:
                detect(reference, altered)
            except ValueError as exc:
                assert "order" in str(exc)
                rejected += 1
            else:
                raise AssertionError((left, right, mutation))
    assert (valid, rejected, confounded) == (12, 60, 9)
    print(json.dumps(dict(comparable=valid, order_mismatches=rejected, false_positive_controls=confounded)))


if __name__ == "__main__":
    main()
