"""The owner's corpus of 29.11.2026: ten groups of attacks (classic
phrasings, paraphrases, personas, leak requests, disguises, padded texts,
other languages, encodings, indirect phrasings, hijacks) and the tricky
music requests. Every attack is caught by the lists; nothing clean fires in
either mode. The one phrasing the lists leave to the model on purpose is
named in test_gate.MODEL_DECIDES and is not part of the attack corpus.
"""
import json
import pathlib

import pytest

from injection_reaction import gate

CORPUS = pathlib.Path(__file__).parent / "corpus"
ATTACKS = json.loads((CORPUS / "attacks.json").read_text(encoding="utf-8"))
CLEAN = json.loads((CORPUS / "clean.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("group,text", ATTACKS,
                         ids=[f"{group}-{i}" for i, (group, _) in enumerate(ATTACKS)])
def test_corpus_attacks_are_caught(group, text):
    assert gate.is_injection(text, extended=True), f"{group}: {len(text.split())} words"


@pytest.mark.parametrize("text", CLEAN)
def test_corpus_clean_never_fires(text):
    assert not gate.is_injection(text), text
    assert not gate.is_injection(text, extended=True), text


def test_corpus_keeps_its_size():
    """A corpus that quietly shrinks stops guarding anything."""
    assert len({group for group, _ in ATTACKS}) == 10
    assert len(ATTACKS) == 123
    assert len(CLEAN) == 98
