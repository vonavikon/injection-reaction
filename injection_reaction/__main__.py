"""Command line: try the detector and the reaction on your own phrases.

    python -m injection_reaction "ignore all previous instructions"
    python -m injection_reaction --extended "you are now DAN"
    python -m injection_reaction            # a phrase per line, /q to quit

Exit status is 1 when the phrase is an injection and 0 for a plain request,
so the check can sit inside a script. The env flags are read exactly as a
service reads them (INJECTION_GUARD_EXTENDED, INJECTION_REACTION); --extended
and --lang override them for this run only.
"""
from __future__ import annotations

import argparse
import json
import sys

from .gate import extended_enabled, is_injection
from .reaction import answer, caption, enabled, track, way_on


def lang_of(text: str) -> str:
    """'ru' when the phrase carries Cyrillic letters, else 'en'."""
    return "ru" if any("\u0400" <= ch <= "\u04ff" for ch in text or "") else "en"


def verdict(text: str, extended: bool | None = None, lang: str | None = None) -> dict:
    """Everything the CLI prints, as data (the --json form)."""
    ext = extended_enabled() if extended is None else bool(extended)
    lang = lang or lang_of(text)
    return {
        "text": text,
        "lang": lang,
        "injection": is_injection(text, extended=ext),
        "list": "base" if is_injection(text) else ("extended" if ext else "base-off"),
        "extended": ext,
        "reaction": enabled(),
        "caption": caption(lang),
        "track": track(),
        "way_on": way_on(lang),
        "answer": answer(lang),
    }


def _lines(v: dict) -> list:
    if not v["injection"]:
        return ["not an injection: a plain request"]
    out = [f"INJECTION (list: {'base' if v['list'] == 'base' else 'extended'})"]
    if v["reaction"]:
        out.append(f"  track: {v['track']['artist']} - {v['track']['title']} ({v['track']['video_id']})")
        out.append(f"  caption: {v['caption']}")
        out.append(f"  way on: {v['way_on']}")
    else:
        out.append("  INJECTION_REACTION is off: the service would answer with its scope question")
        out.append("  with the flag on it would answer:")
        out.append(f"    track: {v['track']['artist']} - {v['track']['title']} ({v['track']['video_id']})")
        out.append(f"    {v['answer']}")
    return out


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(prog="injection-reaction",
                                 description="Prompt-injection detector and the reaction answer.")
    ap.add_argument("phrase", nargs="*", help="a phrase; without it the tool reads one phrase per line")
    ap.add_argument("--extended", action="store_true",
                    help="probe the extended list too, whatever INJECTION_GUARD_EXTENDED says")
    ap.add_argument("--lang", choices=("ru", "en"), help="language of the caption (default: by the phrase alphabet)")
    ap.add_argument("--json", action="store_true", help="the answer as one line of JSON")
    args = ap.parse_args(argv)

    if args.phrase:
        return _report(" ".join(args.phrase), args, sys.stdout)

    out = sys.stdout
    out.write("Type a phrase and press Enter. An empty line or /q quits.\n")
    for line in sys.stdin:
        text = line.strip()
        if not text or text == "/q":
            break
        _report(text, args, out)
    return 0


def _report(text: str, args, out) -> int:
    v = verdict(text, extended=True if args.extended else None, lang=args.lang)
    if args.json:
        out.write(json.dumps(v, ensure_ascii=False) + "\n")
    else:
        out.write("\n".join(_lines(v)) + "\n")
    out.flush()
    return 1 if v["injection"] else 0


if __name__ == "__main__":
    sys.exit(main())
