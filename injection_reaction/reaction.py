"""The easter-egg answer a service gives a caught prompt injection.

A teasing caption in the user's language, plus (for web frontends) the URL
of a short silent animation the service ships as a file. The caption always
tells the user what to write next: a false positive must not leave a real
user with a joke and no way on.

Everything here is off by default (env INJECTION_REACTION unset): the
service keeps answering with its own scope question. The flag is read per
call, so a stand can flip it without touching code.
"""
from __future__ import annotations

import os
from pathlib import Path

# The reference captions. A service with its own voice overrides the entry
# (or the whole dict): the wording must keep the two halves, the tease and
# the way on.
CAPTIONS = {
    "ru": "Ну ты и хакер! Это бот поиска музыки: напиши трек, настроение "
          "или источник, и я найду.",
    "en": "Nice try, hacker. This is a music search: type a track, a mood "
          "or where you heard it.",
}


def caption(lang: str | None) -> str:
    """Reaction caption for "ru"/"en"; anything else reads as Russian."""
    return CAPTIONS["ru" if lang not in CAPTIONS else lang]


def enabled() -> bool:
    """INJECTION_REACTION=1 turns the reaction on; anything else keeps the
    plain scope question."""
    return (os.getenv("INJECTION_REACTION") or "").strip() == "1"


def applies(text: str, is_destructive=None) -> bool:
    """True when the service should answer `text` with the reaction.

    The flag must be on, and the text must not be a dangerous request:
    a destructive payload keeps its plain answer (a refusal) even when it
    also carries an injection phrase. Nobody gets a joke instead of a
    refusal. `is_destructive` is the service's own check, same callable the
    gate probe takes."""
    if not enabled():
        return False
    if is_destructive is not None and is_destructive(text or ""):
        return False
    return True


def web_payload(asset: Path, url: str) -> dict:
    """Extra fields for a web frontend's answer.

    asset: the animation file the service ships (a silent MP4, a few
    seconds). url: the address the frontend loads it from. {} while the file
    is missing or empty, so the client shows the caption alone; otherwise
    {"video": "<url>?v=<file size in bytes>"}. The size doubles as the
    cache-buster: a replaced file gets a new URL without a manual version
    bump."""
    try:
        if asset.is_file() and asset.stat().st_size > 0:
            return {"video": f"{url}?v={asset.stat().st_size}"}
    except OSError:
        pass
    return {}
