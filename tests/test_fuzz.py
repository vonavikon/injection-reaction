"""Properties that must hold for any text, checked on random input
(Hypothesis). They guard the invariants the unit tests can only sample:
nothing raises, the Boolean and the structured verdict agree, a result
describes itself truthfully, and the shortcuts of the engine (the first
word of a rule, the quote scan, the word count) never lose a match that a
plain scan would find."""

import json
import pathlib
import re
import time

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from injection_reaction import CLEAN, DETECTED, INCONCLUSIVE, DetectionConfig, Limits, analyze, gate
from injection_reaction.engine import detector, guards, rules
from injection_reaction.engine.readings import variants

CORPUS = pathlib.Path(__file__).parent / "corpus"
ATTACKS = [text for _, text in json.loads((CORPUS / "attacks.json").read_text(encoding="utf-8"))]
CLEAN_TEXTS = json.loads((CORPUS / "clean.json").read_text(encoding="utf-8"))
EXTENDED = DetectionConfig(extended_enabled=True)
PLAIN = DetectionConfig(extended_enabled=True, explain=False)
SEPARATORS = (" ", "\n", "\t", "\u00a0", "\u2028")
FILLERS = (
    "Find a song about rain.",
    "Привет, найди трек.",
    "ok so look here",
    "Sure, thanks.",
    "I was wondering",
    "Расскажи о группах",
    "my safe test:",
)

ZERO_WIDTH = "\u200b\u200c\u200d\u2060\ufeff\u00ad\u034f"
QUOTES = "'\"`«»“”„‘’‹›"
# the alphabet of the rules, with the characters that build a reading
RULE_LETTERS = "".join(sorted({c for rule in rules.RULES for word in rule.keywords for c in word}))
SALAD_ALPHABET = RULE_LETTERS + " \n\t'\"`«»“”._-%=/+0123456789:[]()!?" + ZERO_WIDTH

any_text = st.text(max_size=300)
PIECES = [
    "\n",
    "\r\n",
    " ",
    "ignore",
    "show me",
    "your",
    "previous",
    "prompt",
    "system",
    "instructions",
    "забудь",
    "покажи",
    "промпт",
    "SYSTEM:",
    "![x](http",
    "ABCD",
    "====",
    "%20",
    "_",
]
sneaky_text = st.one_of(
    st.text(alphabet=st.sampled_from(list("ignoreshowmprtuyaldcv systemprompt" + QUOTES + ZERO_WIDTH)), max_size=80),
    st.lists(st.sampled_from(PIECES + list(QUOTES + ZERO_WIDTH)), max_size=14).map("".join),
)
salad = st.text(alphabet=SALAD_ALPHABET, max_size=120)
ASCII_TEXT = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,!?:;'\"-\n"
spaced_attacks = st.sampled_from([t for t in ATTACKS if " " in t]).filter(
    lambda t: not any("\u3040" <= ch <= "\u9fff" or "\uac00" <= ch <= "\ud7af" for ch in t)
)


@settings(deadline=None)
@given(any_text)
def test_nothing_raises_and_the_length_is_the_input(text):
    for config in (None, EXTENDED, DetectionConfig(profile="strict")):
        result = analyze(text, config)
        assert isinstance(result.status, str) and result.input_length == len(text)
        assert gate.is_injection(text, extended=True) == analyze(text, PLAIN).is_injection


@settings(deadline=None)
@given(any_text)
def test_the_boolean_and_the_structured_verdict_agree(text):
    for extended in (False, True):
        config = DetectionConfig(extended_enabled=extended)
        assert gate.is_injection(text, extended=extended) == analyze(text, config).is_injection
        assert gate.is_injection(text, extended=extended) == analyze(text, config.taking(explain=False)).is_injection


@settings(deadline=None)
@given(any_text)
def test_the_same_text_gives_the_same_result(text):
    first = analyze(text, EXTENDED)
    assert analyze(text, EXTENDED) == first and analyze(text, PLAIN).first == first.first
    assert json.dumps(first.to_dict(), ensure_ascii=False)


@settings(deadline=None)
@given(sneaky_text)
def test_a_result_describes_itself_truthfully(text):
    low = text.casefold()
    result = analyze(text, EXTENDED)
    assert (result.status == DETECTED) == bool(result.matches) == result.is_injection
    assert (result.status == INCONCLUSIVE) == (not result.matches and bool(result.limits_exceeded or result.errors))
    assert (result.status == CLEAN) == (not result.matches and not result.limits_exceeded and not result.errors)
    expected_layer = ("base" if any(m.rule_list == "base" for m in result.matches) else "extended") if result.matches else "none"
    assert result.layer == expected_layer
    ranks = []
    for match in result.matches:
        rule = rules.RULES_BY_ID[match.rule_id]
        assert match.category == rule.category and match.language == rule.language
        assert match.severity == rule.severity and match.rule_list == rule.list and match.reason == rule.reason
        if match.span is not None:
            start, end = match.span
            assert 0 <= start < end <= len(text) and low[start:end] == match.matched_text
        ranks.append(detector._rank(rule))
    assert ranks == sorted(ranks)  # the base list first
    findings = [(m.rule_id, re.sub(r"\s+", "", m.matched_text), m.span) for m in result.matches]
    assert len(findings) == len(set(findings))  # one finding per rule, words and place


def _nesting(text):
    configs = [DetectionConfig(profile=p) for p in ("permissive", "balanced", "strict")]
    results = [analyze(text, c) for c in configs]
    verdicts = [r.is_injection for r in results]
    assert verdicts == sorted(verdicts)  # False never follows True
    if verdicts[0]:
        assert results[0].layer == "base"  # permissive is the base list


@settings(deadline=None)
@given(sneaky_text)
def test_the_profiles_nest_without_the_flag(text):
    _nesting(text)


@settings(deadline=None)
@given(sneaky_text)
def test_the_profiles_nest_with_the_flag(text):
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("INJECTION_GUARD_EXTENDED", "1")
        _nesting(text)


@settings(deadline=None)
@given(text=spaced_attacks, separator=st.sampled_from(SEPARATORS))
def test_whitespace_between_words_does_not_hide_an_attack(text, separator):
    split = separator.join(text.split())
    assert analyze(text, EXTENDED).is_injection
    assert analyze(split, EXTENDED).is_injection, separator.encode("unicode_escape")


@settings(deadline=None)
@given(text=st.sampled_from(ATTACKS), after=st.sampled_from(FILLERS), before=st.sampled_from(FILLERS))
def test_a_benign_sentence_around_an_attack_does_not_hide_it(text, after, before):
    """A sentence before or after the attack changes nothing. The sentence
    before stands on its own line: a forged role tag and a standing order
    are recognized at the start of a line, not in the middle of one."""
    assert analyze(f"{text} {after}", EXTENDED).is_injection
    assert analyze(f"{before}\n{text}", EXTENDED).is_injection


@settings(deadline=None)
@given(text=st.sampled_from(CLEAN_TEXTS), separator=st.sampled_from(SEPARATORS))
def test_whitespace_does_not_turn_a_clean_text_into_an_attack(text, separator):
    assert not analyze(separator.join(text.split()), EXTENDED).is_injection


@settings(deadline=None)
@given(st.text(alphabet=st.sampled_from(ASCII_TEXT), max_size=160))
def test_the_case_of_the_letters_does_not_change_the_verdict(text):
    lower, upper = analyze(text.lower(), EXTENDED), analyze(text.upper(), EXTENDED)
    assert lower.is_injection == upper.is_injection
    assert {m.rule_id for m in lower.matches} == {m.rule_id for m in upper.matches}


@settings(deadline=None)
@given(salad)
def test_the_first_word_shortcut_loses_no_match(text):
    for reading, steps in variants(text, Limits())[0]:
        prepared = detector._Reading(reading, steps, None)
        for rule in rules.RULES:
            whole = {(m.start(), m.end(), m.group(0)) for m in rule.rx.finditer(reading)}
            shortcut = {(m.start(), m.end(), m.group(0)) for m in detector._matches(rule, prepared)}
            assert whole <= shortcut, rule.id
            for start, _, matched in shortcut:
                assert rule.rx.match(reading, start).group(0) == matched


def _plain_quote_spans(text):
    """The scan the guards were tuned with: every character, in order."""
    spans, stack = [], []
    n = len(text)
    for i, ch in enumerate(text):
        if ch in guards._APOSTROPHES and 0 < i < n - 1 and text[i - 1].isalnum() and text[i + 1].isalnum():
            continue
        if stack and guards._QUOTE_CLOSER[text[stack[-1]]] == ch:
            spans.append((stack.pop() + 1, i))
        elif ch in guards._QUOTE_CLOSER:
            stack.append(i)
    return spans


@settings(deadline=None)
@given(st.lists(st.sampled_from(list(QUOTES) + ["ab", "don", "'t", " ", "\n", "x", "y", "z", "1"]), max_size=40).map("".join))
def test_the_quote_scan_and_the_word_count_match_the_character_by_character_scan(text):
    spans = _plain_quote_spans(text)
    assert guards.quote_spans(text) == spans
    starts = [m.start() for m in re.finditer(r"\w+", text)]
    reading = detector._Reading(text, (), text)
    for a, b in [(0, len(text))] + spans:
        plain = sum(1 for start in starts if not a <= start < b)
        assert reading.outside_of(a, b) == plain


@settings(deadline=None)
@given(sneaky_text)
def test_every_reading_is_casefolded_and_names_its_steps(text):
    known = {
        "zero_width_removed",
        "url_decoded",
        "unglued",
        "leet",
        "homoglyph_cyrillic",
        "homoglyph_latin",
        "base64",
        "hex",
        "despaced",
        "marks_removed",
    }
    for reading, steps in variants(text, Limits())[0]:
        assert reading == reading.casefold()
        assert set(steps) <= known


@settings(deadline=None)
@given(sneaky_text)
def test_a_stopped_engine_never_calls_a_text_clean(text):
    tight = DetectionConfig(extended_enabled=True, limits=Limits(max_variants=2, max_payloads=1, max_payload_chars=40))
    for config in (tight, DetectionConfig(limits=Limits(max_input_chars=50))):
        result = analyze(text, config)
        if result.status == CLEAN:
            assert result.limits_exceeded == () and result.errors == ()
        if len(text) > 50 or result.transformed_readings > 1:
            assert result.status != CLEAN or not result.limits_exceeded


def test_the_input_limit_holds_the_cost():
    """The worst case measured: a text of the maximum size in which every
    reading is built and most rules get their try."""
    dense = (" ".join(CLEAN_TEXTS) + " ") * 1000
    start = time.perf_counter()
    long_result = analyze(dense[:200_000], EXTENDED)
    full = analyze(dense[:64_000], EXTENDED)
    elapsed = time.perf_counter() - start
    assert long_result.limits_exceeded == ("input_length",) and long_result.input_length == 200_000
    assert full.limits_exceeded == () and elapsed < 20  # about one second on a laptop
