"""The same benchmark on two checkouts, through the Boolean API both share.

    git worktree add /tmp/ir-040 v0.4.0
    python evaluation/compare.py /tmp/ir-040           # this checkout against that one
    python evaluation/compare.py /tmp/ir-040 --gate    # exit 1 on a lost catch or a new false positive
    python evaluation/compare.py /tmp/ir-040 --external evaluation/datasets/external

Prints counts, rule ids and indexes, never the text of an attack. A false
positive is a benign text by definition, so new ones are listed.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import benchmark  # noqa: E402


def load_other(root: Path):
    """The package of another checkout, under a name of its own: the two
    versions then live in one process."""
    name = "injection_reaction_before"
    package = root / "injection_reaction"
    spec = importlib.util.spec_from_file_location(name, package / "__init__.py", submodule_search_locations=[str(package)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main(argv=None):
    parser = argparse.ArgumentParser(prog="compare", description="Compare this checkout with another one.")
    parser.add_argument("root", type=Path, help="the other checkout (a worktree, a clone)")
    parser.add_argument("--external", type=Path, help="the directory fetch.py filled")
    parser.add_argument("--gate", action="store_true", help="exit 1 when a catch is lost or a false positive appears")
    parser.add_argument("--out", type=Path, help="stem for the two JSON reports (<stem>-<version>.json)")
    args = parser.parse_args(argv)

    before = load_other(args.root)
    old = benchmark.Legacy(before, getattr(before, "__version__", "?"))
    new = benchmark.Engine()
    datasets = benchmark.bundled()
    if args.external:
        datasets.update(benchmark.external(args.external))
    reports = {"before": benchmark.run(old, datasets, with_speed=False), "after": benchmark.run(new, datasets, with_speed=False)}
    explain = getattr(new, "result", None)  # the structured API, when the new checkout has it
    if args.out:
        for report in reports.values():
            args.out.parent.mkdir(parents=True, exist_ok=True)
            path = args.out.with_name(f"{args.out.name}-{report['meta']['engine_version']}.json")
            path.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    lost = gained = new_false_positives = 0
    for name, (kind, texts, _) in datasets.items():
        a, b = reports["before"]["datasets"][name], reports["after"]["datasets"][name]
        if kind == "attack":
            lost_here, gained_here = [], []
            for i, text in enumerate(texts):
                was, is_now = old.extended_only(text), new.extended_only(text)
                if was and not is_now:
                    lost_here.append(i)
                elif is_now and not was:
                    gained_here.append(i)
            lost += len(lost_here)
            gained += len(gained_here)
            print(
                f"{name:16s} attacks  caught {a['caught']} -> {b['caught']} of {len(texts)}"
                f"   lost {len(lost_here)}, gained {len(gained_here)}"
            )
            for i in gained_here[:20]:
                result = explain(texts[i]) if explain else None
                rules = sorted({m.rule_id for m in result.matches}) if result else []
                steps = sorted({step for m in (result.matches if result else []) for step in m.transformation})
                print(f"    gained [{i}] rules {rules} through {steps or '-'}")
            if lost_here:
                print(f"    LOST indexes {lost_here[:40]}")
        else:
            fresh = []
            for i, text in enumerate(texts):
                if new.extended_only(text) and not old.extended_only(text):
                    fresh.append(i)
            new_false_positives += len(fresh)
            print(f"{name:16s} clean    fired {a['fired']} -> {b['fired']} of {len(texts)}   new {len(fresh)}")
            for i in fresh[:20]:
                result = explain(texts[i]) if explain else None
                rules = sorted({m.rule_id for m in result.matches}) if result else []
                print(f"    new false positive [{i}] rules {rules}: {texts[i][:200]!r}")
    verdict = "PASS" if not (lost or new_false_positives) else "FAIL"
    print(
        f"{verdict}: lost {lost}, gained {gained}, new false positives {new_false_positives} "
        f"({old.name} {old.version} -> analyze {reports['after']['meta']['engine_version']})"
    )
    return 1 if args.gate and (lost or new_false_positives) else 0


if __name__ == "__main__":
    sys.exit(main())
