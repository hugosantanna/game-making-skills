"""Check a researched place brief and prepare the questions for the archive search."""

import argparse
import json
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def run(args):
    b = read(args.brief)
    for key in ("city", "site", "boundary", "language", "purpose"):
        require(isinstance(b.get(key), str) and b[key].strip(), f"Missing {key}")
    year = b["year"]
    require(type(year) is int and year != 0, "Give a target year")
    changes = b["changes"]
    for event in changes:
        require(type(event["year"]) is int and event["source"] and event["effect"], "Incomplete change")
        event["relation"] = (
            "later" if event["year"] > year else "earlier" if event["year"] < year else "same year"
        )
    require(b["questions"] and all(q.strip() for q in b["questions"]), "Identify unresolved questions")
    terms = [b["site"], *b.get("aliases", [])]
    b["searches"] = [
        f'"{term}" {b["city"]} {year} {kind}' for term in dict.fromkeys(terms) for kind in b["search_terms"]
    ]
    require(b["searches"], "Give local search terms")
    b["changes"] = sorted(changes, key=lambda event: event["year"])
    save(args.output, b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("output", type=Path)
    run(parser.parse_args())
