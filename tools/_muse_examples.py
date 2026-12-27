"""Independent formatter checks projected from public issues. No solution or grader inputs."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass

from _muse_pair import sha256


@dataclass(frozen=True)
class Example:
    source: str
    expected: str
    reported: str | None = None

    def record(self) -> dict[str, str | None]:
        return {
            "input": sha256(self.source.encode()),
            "expected": sha256(self.expected.encode()),
            "reported": sha256(self.reported.encode()) if self.reported is not None else None,
        }


@dataclass(frozen=True)
class Check:
    rule: str
    examples: tuple[Example, ...]


def _statement(line: str) -> str:
    return "<?php\n" + line.rstrip("\n") + "\n"


def _diff(block: str, sign: str) -> str:
    """Project one side of the report's snippet. Only the single attribute rule runs here."""
    text = "".join(
        line[1:] if line.strip() else "\n" for line in block.splitlines(True) if line[:1] in (" ", sign, "\n")
    )
    # The report also shortens imported names. Normalize that spelling to the qualified attribute.
    return text.replace("use PHPUnit\\Framework\\Attributes\\Group;\n", "").replace(
        "#[Group(", "#[\\PHPUnit\\Framework\\Attributes\\Group("
    )


def project(issue: str) -> Check:
    """Extract the stated behavior and add one adjacent control per rule."""
    blocks = re.findall(r"^```[^\n]*\n(.*?)^```", issue.replace("\r", ""), re.S | re.M)
    if issue.startswith("binary_operator_spaces "):
        (diff,) = blocks
        before, wrong = diff.splitlines()
        original = _statement(before.removeprefix("-"))
        case = Example(original, original, _statement(wrong.removeprefix("+")))
        neighbor = Example(_statement("$x = $a&$b;"), _statement("$x = $a & $b;"))
        return Check("binary_operator_spaces", (case, neighbor))
    if issue.startswith("constant_case "):
        _, before, wrong = blocks
        case = Example(_statement(before), _statement(before), _statement(wrong))
        neighbor = Example(_statement("$x = NULL;"), _statement("$x = null;"))
        return Check("constant_case", (case, neighbor))
    if "simple_to_complex_string_variable" in issue.splitlines()[0]:

        def expression(block: str) -> str:
            return _statement("echo " + block.strip() + ";")

        if len(blocks) != 8:
            raise ValueError("Unexpected string examples")
        cases = tuple(Example(*(expression(text) for text in blocks[i : i + 3])) for i in (0, 3))
        neighbor = Example(expression('"Hello ${name}!"'), expression('"Hello {$name}!"'))
        return Check("simple_to_complex_string_variable", (*cases, neighbor))
    if "PhpUnitAttributesFixer" in issue.splitlines()[0]:
        current, desired = blocks
        source = _diff(current, "-")
        if _diff(desired, "-") != source:
            raise ValueError("Inconsistent report inputs")
        case = Example(source, _diff(desired, "+"), _diff(current, "+"))
        # The same class with just one tag must still be converted.
        neighbor = Example(
            source.replace(" * @group database\n", ""),
            case.expected.replace("#[\\PHPUnit\\Framework\\Attributes\\Group('database')]\n", ""),
        )
        return Check("php_unit_attributes", (case, neighbor))
    raise ValueError("Unsupported report")


SCRIPT = r"""set -euo pipefail
test -f php-cs-fixer
measure() {
    local target=/tmp/ExampleTest.php status=0 digest
    printf '%s' "$1" | base64 -d > "$target"
    echo "$2  $target" | sha256sum --status -c -
    timeout -k 2 30 php php-cs-fixer fix --no-ansi --no-interaction --quiet --using-cache=no --rules=@rule@ "$target" >/dev/null 2>&1 || status=$?
    test -f "$target" && test ! -L "$target" || exit 1
    digest=$(sha256sum "$target")
    printf '%s %s %d\n' "$2" "${digest%% *}" "$status"
    unlink "$target"
}
"""


def script(check: Check) -> bytes:
    """Pass examples only as data. Never load a snippet as executable code."""
    if not re.fullmatch("[a-z_]+", check.rule) or not 2 <= len(check.examples) <= 3:
        raise ValueError("Invalid rule or sample count")
    result = SCRIPT.replace("@rule@", check.rule)
    for example in check.examples:
        raw = example.source.encode()
        if not 0 < len(raw) <= 4096 or example.reported == example.expected:
            raise ValueError("Invalid example")
        result += f"measure '{base64.b64encode(raw).decode()}' '{sha256(raw)}'\n"
    return result.encode()


def inspect(raw: bytes, check: Check) -> list[dict[str, str | int]]:
    """An unexpected output is distinct from reproducing the reported failure."""
    results: list[dict[str, str | int]] = []
    for line, case in zip(raw.decode("ascii").splitlines(), check.examples, strict=True):
        match = re.fullmatch(r"([a-f0-9]{64}) ([a-f0-9]{64}) (0|[1-9][0-9]{0,2})", line)
        if not match or match[1] != sha256(case.source.encode()) or int(match[3]) > 255:
            raise ValueError("Invalid formatter observation")
        actual, status = match[2], int(match[3])
        if status:
            outcome = "incomplete"
        elif actual == sha256(case.expected.encode()):
            outcome = "expected"
        elif case.reported is not None and actual == sha256(case.reported.encode()):
            outcome = "reported"
        else:
            outcome = "other"
        results.append({"output": actual, "exit": status, "outcome": outcome})
    return results
