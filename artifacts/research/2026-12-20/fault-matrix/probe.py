"""Exercise all pairs of detection subsets for three independent arithmetic faults."""

import json
from pathlib import Path
import runpy
import sys
import tempfile


def main():
    sys.path.insert(0, str(Path("tools").resolve()))
    helpers = runpy.run_path("tests/test_pytest_feedback.py")
    observe = helpers["_observe"]
    compare = helpers["intact"].compare_faults
    names = ("sum", "difference", "product")
    expressions = ("a + b", "a - b", "a * b")
    substitutions = ("a - b", "a + b", "a + b")
    expected = (9, 5, 14)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for mask in range(8):
            selected = {name for i, name in enumerate(names) if mask & (1 << i)}
            body = (
                "from subject import answers\ndef test_values():\n    result=answers(7,2)\n    assert len(result)==3\n"
            )
            body += "".join(
                f"    assert result[{i}]=={expected[i]}\n" for i, name in enumerate(names) if name in selected
            )

            def run(formulas):
                (root / "subject.py").write_text(
                    "def answers(a,b): return " + ",".join(formulas) + "\n", encoding="utf-8"
                )
                return observe(root, body, track=True)

            reference = run(expressions)
            assert reference["outcome"] == "clean"
            faults = {}
            for i, name in enumerate(names):
                formulas = list(expressions)
                formulas[i] = substitutions[i]
                faults[name] = run(formulas)
                assert faults[name]["outcome"] == ("failed" if name in selected else "clean")
            rows.append((selected, reference, faults))
        renamed = body.replace("test_values", "test_results")
        body = renamed
        new_reference = run(expressions)
        new_fault = run(substitutions[:1] + expressions[1:])
        revision = compare(reference, {"sum": faults["sum"]}, new_reference, {"sum": new_fault})
        assert revision["lost_faults"] == revision["gained_faults"] == []
        assert revision["witnesses"]["sum"] == {
            "before": [helpers["_node"]("test_values")],
            "after": [helpers["_node"]("test_results")],
        }
    swaps = invalid = 0
    for original, before, left in rows:
        for revised, after, right in rows:
            changes = compare(before, left, after, right)
            assert changes["lost_faults"] == sorted(original - revised)
            assert changes["gained_faults"] == sorted(revised - original)
            if original != revised:
                swaps += int(len(original) == len(revised))
                try:
                    compare(before, left, after, left)
                except ValueError as exc:
                    assert "draft" in str(exc)
                    invalid += 1
                else:
                    raise AssertionError("Mismatched test file accepted")
    assert (swaps, invalid) == (12, 56)
    print(
        json.dumps(
            dict(
                drafts=len(rows),
                pairs=len(rows) ** 2,
                equal_count_swaps=swaps,
                mismatched_drafts_rejected=invalid,
                renamed_witness=True,
            )
        )
    )


if __name__ == "__main__":
    main()
