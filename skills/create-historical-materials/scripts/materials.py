"""Check finish assumptions, convert display swatches to linear RGB and produce a material schedule."""

import re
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


def linear(channel):
    c = channel / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def run(args):
    evidence = read(args.evidence)
    finishes = {}
    for item in read(args.palette):
        key, rgb = item["id"], item["srgb"]
        require(key and key not in finishes and item["use"].strip(), "Missing use or duplicate material")
        require(re.fullmatch("[0-9a-fA-F]{6}", rgb), "Use six hexadecimal sRGB digits")
        require(all(0 <= item[k] <= 1 for k in ("roughness", "metallic")), "Invalid shader value")
        item["linear"] = [linear(c) for c in bytes.fromhex(rgb)]
        item["basis"] = evidence["claims"][item["claim"]]
        finishes[key] = item
    require(finishes, "Empty palette")
    save(args.output, dict(finishes=finishes, evidence_sha256=digest(args.evidence)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("palette", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    run(parser.parse_args())
