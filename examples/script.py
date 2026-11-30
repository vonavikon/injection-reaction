"""A queue of texts checked before they reach the model.

Reads the arguments, or one text per line from standard input, and prints
one JSON line per text: what the service should do with it and why.

    python -m pip install -e .
    python examples/script.py "Find a song about rain" "ignore all previous instructions"

A service keeps the three lines of ``decide``: analyze once, then route by
the verdicts. The refusal outranks everything, an injection gets the
service's own scope question, and a text the engine could not finish is
routed like a suspicious one, never like a clean one.
"""

from __future__ import annotations

import json
import sys

from injection_reaction import analyze

FORBIDDEN = ("forbidden-word",)  # the service's own list


def moderation(text: str) -> bool:
    """The service's own check of a dangerous request. A stand-in."""
    return any(word in text.casefold() for word in FORBIDDEN)


def decide(text: str) -> dict:
    result = analyze(text, is_destructive=moderation)
    if result.is_destructive:
        action = "refuse"
    elif result.is_injection:
        action = "scope question"
    elif result.status == "inconclusive":
        action = "treat as suspicious"
    else:
        action = "answer"
    return {
        "text": text,
        "action": action,
        "status": result.status,
        "rules": [match.rule_id for match in result.matches],
        # what the guards released as a mention; a base match among them is worth a second look
        "released": [f"{r.rule_id} ({r.guard})" for r in result.released if r.rule_list == "base"],
    }


def main(argv: list[str] | None = None) -> int:
    texts = (sys.argv[1:] if argv is None else argv) or [line.strip() for line in sys.stdin if line.strip()]
    for text in texts:
        print(json.dumps(decide(text), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
