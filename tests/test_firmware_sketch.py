"""The sketch must build the way the Arduino tools build it, which the PC build (tests/firmware/run.sh) does not copy.

Before compiling, the Arduino build writes a prototype for every function of the .ino file above the sketch's first
function. A function that returns or takes a struct or enum declared lower down then fails with "does not name a
type", though the same file compiles as plain C++. CI's firmware job caught exactly that on 2026-12-03 (RefillCheck).
The Arduino tools are not installed where these tests run, so this checks the rule itself.
"""

import re
from pathlib import Path

SKETCH = Path(__file__).resolve().parent.parent / "software" / "firmware" / "afd_firmware" / "afd_firmware.ino"
FUNCTION = re.compile(r"^(?:static\s+|inline\s+)*([A-Za-z_][\w:<>\*& ]*?)[\s\*&]+([A-Za-z_]\w*)\s*\(([^;{]*)\)\s*\{")
TYPE = re.compile(r"^(?:typedef\s+)?(?:struct|enum|class|union)\s+(?:class\s+)?([A-Za-z_]\w*)\s*[{:]")
NOT_FUNCTIONS = ("if", "for", "while", "switch", "else")


def late_types(text):
    """[(function, type, line)] for each function whose prototype would name a type the sketch declares too late."""
    lines = text.splitlines()
    types = {m.group(1): n for n, line in enumerate(lines, 1) if (m := TYPE.match(line))}
    functions = [(n, m) for n, line in enumerate(lines, 1) if (m := FUNCTION.match(line)) and m.group(2) not in NOT_FUNCTIONS]
    assert len(functions) > 20, "the sketch's functions were not found: has its layout changed?"
    first = functions[0][0]
    late = []
    for _, m in functions:
        signature = f"{m.group(1)} {m.group(3)}"
        late += [(m.group(2), t, at) for t, at in types.items() if at > first and re.search(rf"\b{t}\b", signature)]
    return late


def test_every_type_in_a_function_signature_is_declared_above_the_first_function():
    late = late_types(SKETCH.read_text(encoding="utf-8"))
    assert not late, "; ".join(f"{f}() names {t}, declared on line {at}, below the sketch's first function" for f, t, at in late)


def test_the_check_sees_a_type_declared_too_late():
    text = SKETCH.read_text(encoding="utf-8")
    declared = "struct RefillCheck { float needGrams; int feedingsLeft; time_t refillAt; bool known; };"
    assert text.count(declared) == 1
    start = text.index(declared)
    end = text.index("\n", start) + 1
    moved = text[:start] + text[end:]
    function = "RefillCheck refillCheck(float hopperGrams) {"
    moved = moved.replace(function, declared + "\n" + function)
    assert [(f, t) for f, t, _ in late_types(moved)] == [("refillCheck", "RefillCheck")]
