"""Download the external datasets of datasets/manifest.json into
datasets/external/ and verify every file against the pinned SHA-256.

    python evaluation/fetch.py             # download what is missing
    python evaluation/fetch.py --check     # verify the files that are there

The external corpora are not shipped: they are MIT, but 15 000 attack texts
do not belong in a package. Every file is pinned by revision and by hash,
so two machines benchmark the same texts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "datasets" / "manifest.json"
TARGET = HERE / "datasets" / "external"


def _url(entry, name):
    path = name.split("/", 1)[1]
    if "huggingface.co" in entry["source"]:
        return f"{entry['source']}/resolve/{entry['revision']}/data/{path}"
    return f"{entry['source'].replace('github.com', 'raw.githubusercontent.com')}/{entry['revision']}/{path}"


def planned():
    """(name, path, sha256, url) for every external file."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for entry in manifest["external"]:
        for item in entry["files"]:
            yield item["path"], item["sha256"], _url(entry, item["path"])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="fetch", description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="verify the files that are there, download nothing")
    args = parser.parse_args(argv)
    TARGET.mkdir(parents=True, exist_ok=True)
    failures = 0
    for name, expected, url in planned():
        path = TARGET / name
        if path.exists():
            actual = digest(path)
            if actual == expected:
                print(f"ok       {name}")
                continue
            failures += 1
            print(f"MISMATCH {name}: {actual} is not the pinned {expected}; delete the file and run again")
            continue
        if args.check:
            failures += 1
            print(f"MISSING  {name}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(url, headers={"User-Agent": "injection-reaction-evaluation"})
        with urllib.request.urlopen(request, timeout=120) as response:
            data = response.read()
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            failures += 1
            print(f"MISMATCH {name}: downloaded {actual}, pinned {expected}; not written")
            continue
        path.write_bytes(data)
        print(f"fetched  {name} ({len(data)} bytes)")
    print("PASS" if not failures else f"FAIL: {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
