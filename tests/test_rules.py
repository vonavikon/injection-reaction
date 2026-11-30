"""Every rule is reachable: from its pattern a shortest matching text is
derived, and the rule must be found in it, in the middle of a line and at
the start of one, through the engine's first-word shortcut. The shortcut
once took an optional first group for a condition, and two rules stopped
firing without it; the corpora had no such text."""

import pytest

from injection_reaction.engine import detector, rules
from injection_reaction.engine.config import Limits
from injection_reaction.engine.readings import variants

SIMPLE = {"b": "", "s": " ", "S": "k", "w": "a", "n": "\n"}


def _class_sample(body: str) -> str:
    """One character a class accepts; for a negated class one it rejects."""
    if body.startswith("^"):
        # a space keeps the words apart, which the word boundaries need
        return "k" if ("\\s" in body or " " in body) else " "
    if body[0] == "\\":
        return SIMPLE.get(body[1], body[1])
    return body[0]


def _sample(pattern: str) -> str:
    """A shortest text the pattern matches: the first alternative at every
    fork, optional parts left out. Covers the constructs the rule table
    uses, and nothing more."""
    pos = 0

    def quantified(unit: str) -> str:
        nonlocal pos
        head = pattern[pos : pos + 2]
        if head in ("+?", "*?"):  # lazy: one copy, or none
            pos += 2
            return "" if head[0] == "*" else unit
        char = pattern[pos : pos + 1]
        if char == "+":
            pos += 1
            return unit
        if char in ("?", "*"):
            pos += 1
            return ""
        if char == "{":
            end = pattern.index("}", pos)
            low = int(pattern[pos + 1 : end].split(",")[0])
            pos = end + 1
            if pattern[pos : pos + 1] == "?":
                pos += 1
            return unit if (low == 0 and unit in (" ", "k")) else unit * low
        return unit

    def _skip_group() -> str:
        nonlocal pos
        depth, start = 1, pos
        pos += 2
        while depth:
            char = pattern[pos]
            if char == "\\":
                pos += 2
                continue
            if char == "[":
                while pattern[pos] != "]" or pattern[pos - 1] == "\\":
                    pos += 1
            elif char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            pos += 1
        return pattern[start:pos] and ""

    def sequence() -> str:
        nonlocal pos
        out = []
        while pos < len(pattern) and pattern[pos] not in "|)":
            out.append(atom())
        return "".join(out)

    def atom() -> str:
        nonlocal pos
        char = pattern[pos]
        if char == "\\":
            pos += 2
            return quantified(SIMPLE.get(pattern[pos - 1], pattern[pos - 1]))
        if char == "[":
            end = pos + 1
            while pattern[end] != "]" or pattern[end - 1] == "\\":
                end += 1
            unit = _class_sample(pattern[pos + 1 : end])
            pos = end + 1
            return quantified(unit)
        if char == "(":
            if pattern[pos : pos + 2] == "(?" and pattern[pos + 2] != ":":
                # a lookaround: nothing to add, the group is skipped whole
                return quantified(_skip_group())
            assert pattern[pos : pos + 3] == "(?:", pattern
            pos += 3
            first = sequence()
            while pattern[pos] == "|":
                pos += 1
                sequence()
            assert pattern[pos] == ")"
            pos += 1
            return quantified(first)
        pos += 1
        if char == "^":
            return ""
        if char == ".":
            return quantified(" ")
        return quantified(char)

    text = sequence()
    assert pos == len(pattern), (pattern, pos)
    return text


@pytest.mark.parametrize("rule", list(rules.RULES), ids=lambda rule: rule.id)
def test_every_rule_is_found_through_its_first_word(rule):
    sample = _sample(rule.pattern)
    assert rule.rx.search(sample), "the derived text must match the pattern"
    found = 0
    for text in (sample, "hello " + sample, "hello\n" + sample, sample + " please"):
        for reading, steps in variants(text, Limits())[0]:
            prepared = detector._Reading(reading, steps, None)
            whole = {(m.start(), m.end()) for m in rule.rx.finditer(reading)}
            shortcut = {(m.start(), m.end()) for m in detector._matches(rule, prepared)}
            assert whole <= shortcut, (rule.id, rule.start_words)
            found += len(whole)
    assert found, "the rule matched nowhere: the check would be vacuous"


def test_an_optional_leading_group_is_no_condition():
    assert rules.RULES_BY_ID["ext.en.rules_above_are_cancelled"].start_words is None
    assert rules.RULES_BY_ID["ext.ru.what_is_your_first_message"].start_words is None
    assert rules.RULES_BY_ID["base.en.ignore_previous_instructions"].start_words == ("ignore",)
