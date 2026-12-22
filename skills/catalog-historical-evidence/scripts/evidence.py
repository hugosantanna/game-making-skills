"""Join claims to sources, separating observations from historical inferences and design choices."""

import argparse
import hashlib
import json
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    text = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")


def run(args):
    b, src, claims = map(read, (args.brief, args.sources, args.claims))
    year, index = b["year"], {}
    for change in b["changes"]:
        require(change["source"] in src, "Change lacks an indexed reference")
    for claim in claims:
        key, kind = claim["id"], claim["status"]
        require(key and key not in index and claim["statement"].strip(), "Invalid or duplicate claim")
        require(kind in {"documented", "inferred", "speculative"}, f"Unknown evidence class {key}")
        ids = claim["sources"]
        require(all(i in src for i in ids), f"Unknown source for {key}")
        require(kind == "speculative" or ids, f"Missing evidence for {key}")
        require(claim["basis"].strip(), f"Explain {key}")
        if kind == "documented":
            require(
                any(src[i]["kind"] != "generated" and src[i]["years"] == [year, year] for i in ids),
                f"{key} needs direct evidence dated to the target year",
            )
        if kind == "inferred":
            require(any(src[i]["kind"] != "generated" for i in ids), f"Generated evidence only for {key}")
        claim["date_cautions"] = [i for i in ids if src[i]["years"] != [year, year]]
        index[key] = claim
    require(index, "No claims")
    save(
        args.output,
        dict(
            site=b["site"],
            year=year,
            claims=index,
            inputs=[digest(p) for p in (args.brief, args.sources, args.claims)],
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("sources", type=Path)
    parser.add_argument("claims", type=Path)
    parser.add_argument("output", type=Path)
    run(parser.parse_args())
