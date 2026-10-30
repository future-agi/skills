"""Tiny assertion helper so tests run without pytest and report every failure at once."""

import inspect
import sys

_failures: list[str] = []
_passes = 0


def check(label: str, ok, detail=None) -> None:
    global _passes
    if ok:
        _passes += 1
    else:
        _failures.append(f"{label}" + (f": {detail}" if detail is not None else ""))


def params(fn) -> set[str]:
    return set(inspect.signature(fn).parameters)


def done() -> None:
    script = sys.argv[0]
    for failure in _failures:
        print(f"FAIL {failure}")
    print(f"{script}: {_passes} passed, {len(_failures)} failed")
    sys.exit(1 if _failures else 0)
