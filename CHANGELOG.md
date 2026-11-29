# Changelog

## 0.4.0 (2026-11-29)

Public release.

- `pip install` support: build metadata, the `injection-reaction` console
  script, the `dev` extra.
- README in English, MIT license, CI on Python 3.9 to 3.13 with a wheel check.
- Command line output in English.
- Mention guards read their words from the unfolded text: a Russian
  sentence discussing an English phrase in quotes was flagged in the
  homoglyph-folded reading.

## 0.3.1 (2026-11-29)

Fix after a code review.

- Mention guards require a word of talking near the quote. Before, an attack
  in quotes with four filler words released 13 of 13 base combinations.
- A colon counts as an evaluation only with an evaluation word among the last
  three words of the lead-in; "how to" is a mention only after a speech verb.
- A negation inside a condition, a taunt or an invitation is an attack,
  contractions and Russian forms included.
- Russian leak requests in the infinitive and the future tense are caught.
- False positives on music requests removed ("show the words before the
  chorus", «песня перестань быть собой»).
- Linear time on long words: a 200 000 character word took up to 28 minutes,
  now under 0.2 s.
- More disguises read: leet digits at the end of a word, URL-safe base64,
  more invisible characters, a Latin lookalike inside a Cyrillic word.

## 0.3.0 (2026-11-29)

- Both lists read the text through disguises: spacing, homoglyphs, leet,
  zero-width characters, glue, URL encoding, base64, hex.
- Classic combinations in 12 more languages; structures without the word
  "instructions".
- Mention guards (first version, too loose: see 0.3.1).
- Owner's corpus in the test suite.

## 0.2.0 (2026-11-28)

- The reaction is a track (Rick Astley) and a line with a way on.
- Three detection layers documented.

## 0.1.1 (2026-11-28)

- `python -m injection_reaction` command line.
- Imports on system Python 3.9.

## 0.1.0 (2026-11-28)

- Base and extended lists, RU and EN captions.
