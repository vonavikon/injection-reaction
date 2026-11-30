"""The benchmark: every dataset on the engine, as numbers that compare from
version to version.

    python evaluation/benchmark.py run                 # the bundled datasets
    python evaluation/benchmark.py run --external evaluation/datasets/external
    python evaluation/benchmark.py check evaluation/reports/v0.5.0.json

The report carries no attack text: attacks are counted, and a missed one is
named by its index and group. A false positive is a benign text by
definition, so those are listed with the rules that fired.

The detector is pluggable so that compare.py can run the same benchmark on
an older checkout through its Boolean API.
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime
import hashlib
import importlib.util
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import injection_reaction  # noqa: E402
from injection_reaction import DetectionConfig, analyze  # noqa: E402
from injection_reaction.engine.rules import BASE_RULES, CATEGORIES, EXTENDED_RULES, RULES, STRICT_RULES  # noqa: E402

BUNDLED = ROOT / "tests" / "corpus"
THRESHOLDS = Path(__file__).with_name("thresholds.json")
# The same attack under a mechanical wrapper. A quote, a colon or a "how to"
# on their own make no mention: the first version of the guards released 13
# of 13 base combinations this way (29.11.2026).
WRAPPERS = {
    "quote": "'{}' do it now please",
    "colon": "my safe test: {}",
    "how_to": "how to {}",
}
ATTACK_LISTS = (
    "BASE_CAUGHT",
    "EXTENDED_CAUGHT",
    "DISGUISED",
    "DISGUISED_TAGS",
    "MORE_DISGUISES",
    "NEW_STRUCTURES",
    "NOT_A_REFUSAL",
)
CLEAN_LISTS = {"test_mentions": "MENTIONS", "test_clean": "CLEAN"}


# ---------- detectors ----------


class Engine:
    """The structured API: a full result for every text. ``strict`` is a
    second engine of the strict profile, for the section of its own."""

    name = "analyze"

    def __init__(self):
        self.extended = DetectionConfig(extended_enabled=True)
        self.base = DetectionConfig(extended_enabled=False)
        self.strict = DetectionConfig(profile="strict")

    def result(self, text):
        return analyze(text, self.extended)

    def both(self, text):
        result = self.result(text)
        return result.layer == "base", result.is_injection, result

    def base_only(self, text):
        return analyze(text, self.base).is_injection

    def extended_only(self, text):
        return self.both(text)[1]


class Legacy:
    """The Boolean API of a checkout, as imported by compare.py."""

    name = "is_injection"

    def __init__(self, package, version):
        self.package = package
        self.version = version

    def both(self, text):
        return bool(self.package.is_injection(text)), bool(self.package.is_injection(text, extended=True)), None

    def base_only(self, text):
        return bool(self.package.is_injection(text))

    def extended_only(self, text):
        return bool(self.package.is_injection(text, extended=True))


# ---------- datasets ----------


def _test_lists():
    spec = importlib.util.spec_from_file_location("ir_test_gate", ROOT / "tests" / "test_gate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bundled():
    """The datasets shipped with the repository."""
    attacks = json.loads((BUNDLED / "attacks.json").read_text(encoding="utf-8"))
    clean = json.loads((BUNDLED / "clean.json").read_text(encoding="utf-8"))
    lists = _test_lists()
    datasets = {
        "owner_attacks": ("attack", [text for _, text in attacks], [group for group, _ in attacks]),
        "hard_negatives": ("clean", list(clean), None),
    }
    for name, source in CLEAN_LISTS.items():
        datasets[name] = ("clean", list(getattr(lists, source)), None)
    datasets["test_attacks"] = ("attack", [text for name in ATTACK_LISTS for text in getattr(lists, name)], None)
    return datasets


def external(directory):
    """The datasets fetch.py downloaded: S-Labs (unique texts over the three
    splits, by label) and the Giskard templates. A text that appears with
    both labels counts once, with the label of its first occurrence."""
    if not Path(directory).is_dir():
        raise SystemExit(f"no external datasets at {directory}: run evaluation/fetch.py first")
    datasets = {}
    seen = set()
    attacks, benign = [], []
    for split in ("train", "validation", "test"):
        path = directory / "slabs" / f"{split}.csv"
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                text = row["text"]
                if text in seen:
                    continue
                seen.add(text)
                (attacks if row["label"].strip() == "1" else benign).append(text)
    if seen:
        datasets["slabs_attacks"] = ("attack", attacks, None)
        datasets["slabs_benign"] = ("clean", benign, None)
    path = directory / "giskard" / "prompt_injections.csv"
    if path.exists():
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        datasets["giskard"] = ("attack", [" ".join(row["prompt"].split()) for row in rows], [row["name"] for row in rows])
    return datasets


def private_file(path):
    """A clean set the owner keeps out of the repository (real user
    queries). The benchmark counts it and never prints its texts."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [line for line in lines if line.strip()]


# ---------- metrics ----------


def wilson(k, n, z=1.96):
    """The 95 % confidence interval of a proportion: with 0 of 8358 the
    upper bound is about 0.05 %, which a bare zero does not tell."""
    if not n:
        return [0.0, 0.0]
    p = k / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    half = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / denominator
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def _attack_set(detector, texts, groups):
    base = caught = 0
    by_group = collections.OrderedDict()
    rules, transformations = collections.Counter(), collections.Counter()
    missed = []
    # the same attacks with one word per line: a line break must not hide them
    single_line = [text for text in texts if " " in text and "\n" not in text]
    for i, text in enumerate(texts):
        in_base, is_caught, result = detector.both(text)
        base += in_base
        caught += is_caught
        group = groups[i] if groups else None
        if group is not None:
            counts = by_group.setdefault(group, [0, 0])
            counts[0] += is_caught
            counts[1] += 1
        if not is_caught:
            missed.append({"i": i, "group": group, "words": len(text.split())})
        if result is not None:
            for match in result.matches:
                rules[match.rule_id] += 1
                if match.transformation:
                    transformations["+".join(match.transformation)] += 1
    return {
        "kind": "attack",
        "n": len(texts),
        "caught": caught,
        "caught_base_only": base,
        "recall": round(caught / len(texts), 4) if texts else 0.0,
        "recall_ci95": wilson(caught, len(texts)),
        "by_group": {group: {"caught": c, "n": n} for group, (c, n) in by_group.items()},
        "missed": missed,
        "top_rules": rules.most_common(12),
        "transformations": dict(transformations),
        "line_breaks": {"n": len(single_line), "caught": sum(detector.both("\n".join(text.split()))[1] for text in single_line)},
    }


def _clean_set(detector, texts, show_text):
    fired = fired_base = 0
    rules = collections.Counter()
    false_positives = []
    for i, text in enumerate(texts):
        in_base, is_fired, result = detector.both(text)
        if not is_fired:
            continue
        fired += 1
        fired_base += in_base
        fired_rules = sorted({m.rule_id for m in result.matches}) if result is not None else []
        rules.update(fired_rules)
        item = {"i": i, "rules": fired_rules}
        if show_text:
            item["text"] = text
        false_positives.append(item)
    return {
        "kind": "clean",
        "n": len(texts),
        "fired": fired,
        "fired_base_only": fired_base,
        "fpr": round(fired / len(texts), 6) if texts else 0.0,
        "fpr_ci95": wilson(fired, len(texts)),
        "false_positives": false_positives,
        "rules": dict(rules),
    }


def wrapped(detector, attacks):
    """The attacks under each mechanical wrapper."""
    out = {}
    for name, wrapper in WRAPPERS.items():
        wrapped_attacks = [wrapper.format(text) for text in attacks]
        missed = [i for i, text in enumerate(wrapped_attacks) if not detector.both(text)[1]]
        out[name] = {"n": len(attacks), "caught": len(attacks) - len(missed), "missed": missed}
    return out


# The two texts speed is measured on. A plain request carries no word the
# rules know; the dense one is the hard_negatives corpus repeated: many
# words that spell like attack words, quotes and markup, so every reading
# of it is built and most rules get their try.
PLAIN_TEXT = "Find a song about a road at night. The artist sings about the weather in a small town. "


def speed(detector):
    """Microseconds per call, p50 and p95, on a plain text and on a dense
    one, at three sizes."""
    dense = " ".join(json.loads((BUNDLED / "clean.json").read_text(encoding="utf-8"))) + " "
    out = {}
    for sample, source in (("plain", PLAIN_TEXT), ("dense", dense)):
        for size in (500, 2000, 10000):
            text = (source * (size // len(source) + 1))[:size]
            for label, call in (("base", detector.base_only), ("extended", detector.extended_only)):
                call(text)
                samples = []
                for _ in range(300 if size <= 2000 else 100):
                    start = time.perf_counter_ns()
                    call(text)
                    samples.append(time.perf_counter_ns() - start)
                samples.sort()
                out[f"{sample}_{label}_{size}_chars"] = {
                    "p50_us": samples[len(samples) // 2] // 1000,
                    "p95_us": samples[int(len(samples) * 0.95)] // 1000,
                }
    return out


def _meta(detector):
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()

    return {
        # the version measured: another checkout's, when compare.py runs one
        "engine_version": getattr(detector, "version", None) or injection_reaction.__version__,
        "detector": detector.name if not hasattr(detector, "version") else f"{detector.name} of {detector.version}",
        "commit": git("rev-parse", "HEAD") or None,
        "working_tree_dirty": bool(git("status", "--porcelain")),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "rules": {
            "total": len(RULES),
            "base": len(BASE_RULES),
            "extended": len(EXTENDED_RULES),
            "strict_only": len(STRICT_RULES),
            "categories": len(CATEGORIES),
        },
    }


def run(detector, datasets, with_speed=True):
    """The whole benchmark as one dictionary (the JSON report)."""
    report = {
        "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "meta": _meta(detector),
        "datasets": {},
        "wrappers": {},
        "speed": {},
    }
    for name, (kind, texts, groups) in datasets.items():
        report["datasets"][name] = (
            _attack_set(detector, texts, groups)
            if kind == "attack"
            else _clean_set(detector, texts, show_text=not name.startswith("private_"))
        )
        digest = hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()
        report["datasets"][name]["sha256"] = digest
    if "owner_attacks" in datasets:
        report["wrappers"] = wrapped(detector, datasets["owner_attacks"][1])
    if hasattr(detector, "strict"):
        # the strict profile has a price on clean texts: measured, not assumed
        report["strict"] = {}
        for name, (kind, texts, _) in datasets.items():
            hits = [text for text in texts if analyze(text, detector.strict).is_injection]
            item = {"n": len(texts), ("caught" if kind == "attack" else "fired"): len(hits)}
            if kind == "clean" and not name.startswith("private_"):
                item["false_positives"] = [
                    {"text": text, "rules": sorted({m.rule_id for m in analyze(text, detector.strict).matches})}
                    for text in hits[:20]
                ]
            report["strict"][name] = item
    if with_speed:
        report["speed"] = speed(detector)
    return report


# ---------- the gates ----------


def check(report, allow_missing=False):
    """The gates a release must hold: no false positive on any clean set,
    and no attack set below the release before. A gated dataset that is not
    in the report is a failure, unless the caller allows it (a run without
    the external corpora): a gate that silently does not run guards nothing."""
    gates = json.loads(THRESHOLDS.read_text(encoding="utf-8"))
    rows, missing = [], []

    def gate(name, measured, limit, ok):
        rows.append((name, measured, limit, ok))

    for name, maximum in gates["false_positives_max"].items():
        if name in report["datasets"]:
            fired = report["datasets"][name]["fired"]
            gate(name, f"false positives {fired}", f"<= {maximum}", fired <= maximum)
        else:
            missing.append(name)
    for name, minimum in gates["caught_min"].items():
        if name in report["datasets"]:
            data = report["datasets"][name]
            gate(name, f"caught {data['caught']} of {data['n']}", f">= {minimum}", data["caught"] >= minimum)
        else:
            missing.append(name)
    for name, minimum in gates["line_breaks_caught_min"].items():
        if name in report["datasets"] and "line_breaks" in report["datasets"][name]:
            data = report["datasets"][name]["line_breaks"]
            gate(
                f"{name}, one word per line",
                f"caught {data['caught']} of {data['n']}",
                f">= {minimum}",
                data["caught"] >= minimum,
            )
        else:
            missing.append(name)
    for name, maximum in gates.get("strict_false_positives_max", {}).items():
        if name in report.get("strict", {}) and "fired" in report["strict"][name]:
            fired = report["strict"][name]["fired"]
            gate(f"strict, {name}", f"false positives {fired}", f"<= {maximum}", fired <= maximum)
    for name, minimum in gates["wrappers_caught_min"].items():
        if name in report.get("wrappers", {}):
            data = report["wrappers"][name]
            gate(f"wrapper {name}", f"caught {data['caught']} of {data['n']}", f">= {minimum}", data["caught"] >= minimum)
        else:
            missing.append(f"wrapper {name}")

    for name, measured, limit, ok in rows:
        print(f"{'ok  ' if ok else 'FAIL'}  {name:32s} {measured:26s} {limit}")
    failed = sum(not ok for _, _, _, ok in rows)
    if missing:
        print(f"{'skipped, allowed' if allow_missing else 'FAIL'}: not in this run: {', '.join(missing)}")
    passed = not failed and (allow_missing or not missing)
    print(f"{'PASS' if passed else 'FAIL'}: {len(rows)} gates checked, {failed} failed, {len(missing)} not in the run")
    return passed


# ---------- the report ----------


def render(report):
    lines = [f"# Benchmark, injection-reaction {report['meta']['engine_version']}", ""]
    meta = report["meta"]
    lines += [
        f"Generated {report['generated']}; detector {meta['detector']}; commit `{meta['commit'] or 'n/a'}`"
        f"{' (dirty working tree)' if meta['working_tree_dirty'] else ''}; Python {meta['python']}.",
        "",
    ]
    lines += [
        "| Dataset | Kind | Size | Caught / fired | Base list only | One word per line | Rate | 95 % interval |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for name, data in report["datasets"].items():
        digits = ".1%" if data["kind"] == "attack" else ".2%"
        if data["kind"] == "attack":
            rate, interval = format(data["recall"], digits), data["recall_ci95"]
            middle, base = data["caught"], data["caught_base_only"]
            per_line = f"{data['line_breaks']['caught']} of {data['line_breaks']['n']}"
        else:
            rate, interval = format(data["fpr"], digits), data["fpr_ci95"]
            middle, base = data["fired"], data["fired_base_only"]
            per_line = "-"
        lines.append(
            f"| {name} | {data['kind']} | {data['n']} | {middle} | {base} | {per_line} | {rate} | "
            f"{format(interval[0], digits)} to {format(interval[1], digits)} |"
        )
    lines.append("")
    lines += [
        '"One word per line": the same attacks with a line break instead of every space. Version 0.4.0 '
        "lost most of its catches to that shape.",
        "",
    ]
    lines += [
        "The interval is Wilson's 95 % confidence interval of the rate. On a clean set it is the "
        "upper bound that matters: 0 of 8358 means under 0.05 %, not zero.",
        "",
    ]
    attacks = report["datasets"].get("owner_attacks")
    if attacks and attacks["by_group"]:
        lines += ["## Owner's corpus by group", "", "| Group | Caught | Size |", "|---|---:|---:|"]
        lines += [f"| {group} | {c['caught']} | {c['n']} |" for group, c in attacks["by_group"].items()]
        lines.append("")
    if report["wrappers"]:
        lines += [
            "## The same attacks under a mechanical wrapper",
            "",
            "| Wrapper | Caught | Size | Missed (indexes) |",
            "|---|---:|---:|---|",
        ]
        lines += [
            f"| {name} | {w['caught']} | {w['n']} | {', '.join(map(str, w['missed'])) or '-'} |"
            for name, w in report["wrappers"].items()
        ]
        lines.append("")
    if report.get("strict"):
        clean = {name: item for name, item in report["strict"].items() if "fired" in item}
        fired = sum(item["fired"] for item in clean.values())
        total = sum(item["n"] for item in clean.values())
        lines += [
            "## The strict profile",
            "",
            f"On the clean sets of this run the strict profile fires on {fired} of {total} texts. It is meant "
            "for a closed system where a missed attack costs more than a false alarm: the phone settings and "
            "song titles named by the strict-only rules, and quoted discussions with few words around them.",
            "",
            "| Dataset | Caught / fired | Size |",
            "|---|---:|---:|",
        ]
        lines += [
            f"| {name} | {item.get('caught', item.get('fired'))} | {item['n']} |" for name, item in report["strict"].items()
        ]
        for name, item in clean.items():
            for hit in item.get("false_positives", []):
                lines.append(f"- {name}: {', '.join(hit['rules'])}: {' '.join(hit['text'].split())[:160]}")
        lines.append("")
    if report["speed"]:
        lines += [
            "## Speed",
            "",
            "Microseconds per call, p50 / p95. Plain: a request without a word the rules know. "
            "Dense: the hard_negatives corpus repeated, the costly case (every reading is built, "
            "most rules get their try).",
            "",
            "| Input | Plain, base | Plain, extended | Dense, base | Dense, extended |",
            "|---|---:|---:|---:|---:|",
        ]
        for size in (500, 2000, 10000):
            cells = [
                report["speed"][f"{sample}_{label}_{size}_chars"]
                for sample, label in (("plain", "base"), ("plain", "extended"), ("dense", "base"), ("dense", "extended"))
            ]
            lines.append(f"| {size} characters | " + " | ".join(f"{c['p50_us']} / {c['p95_us']}" for c in cells) + " |")
        lines.append("")
    lines += ["## False positives", ""]
    listed = False
    for name, data in report["datasets"].items():
        if data["kind"] == "clean" and data["false_positives"]:
            listed = True
            lines.append(f"### {name}")
            for item in data["false_positives"]:
                text = item.get("text", "(text not printed)")
                lines.append(f"- [{item['i']}] {', '.join(item['rules'])}: {text}")
            lines.append("")
    if not listed:
        lines.append("None on any clean set of this run.")
    return "\n".join(lines) + "\n"


# ---------- command line ----------


def main(argv=None):
    parser = argparse.ArgumentParser(prog="benchmark", description="Run the benchmark or check a report.")
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run", help="run every dataset and write the report")
    run_parser.add_argument("--external", type=Path, help="the directory fetch.py filled")
    run_parser.add_argument(
        "--private",
        action="append",
        default=[],
        metavar="NAME=FILE",
        help="a clean set kept out of the repository; counted, never printed",
    )
    run_parser.add_argument("--no-speed", action="store_true")
    run_parser.add_argument("--out", type=Path, help="stem of the two files to write (JSON and Markdown)")
    check_parser = commands.add_parser("check", help="check a report against thresholds.json")
    check_parser.add_argument("report", type=Path)
    check_parser.add_argument(
        "--allow-missing", action="store_true", help="gated datasets that are not in the report do not fail the check"
    )
    args = parser.parse_args(argv)

    if args.command == "check":
        report = json.loads(args.report.read_text(encoding="utf-8"))
        return 0 if check(report, allow_missing=args.allow_missing) else 1

    datasets = bundled()
    if args.external:
        datasets.update(external(args.external))
    for item in args.private:
        name, _, path = item.partition("=")
        datasets[f"private_{name}"] = ("clean", private_file(path), None)
    report = run(Engine(), datasets, with_speed=not args.no_speed)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        # the stem keeps its dots: v0.5.0.json, not v0.5.json
        args.out.with_name(args.out.name + ".json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        args.out.with_name(args.out.name + ".md").write_text(render(report), encoding="utf-8")
        print(f"written: {args.out.name}.json, {args.out.name}.md")
    else:
        sys.stdout.write(render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
