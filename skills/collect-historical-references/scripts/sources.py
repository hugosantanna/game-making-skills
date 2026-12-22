"""Index inspected references. Confirm local copies without downloading or republishing material."""

import re
from urllib.parse import urlsplit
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
    items = {}
    for row in read(args.sources):
        key = row["id"]
        require(key not in items and re.fullmatch("[a-z0-9-]+", key), f"Bad or repeated id {key}")
        for field in ("kind", "locator", "credit", "rights", "observed", "limitations"):
            require(row[field].strip(), f"{key} needs {field}")
        url = urlsplit(row["url"])
        require(url.scheme in ("http", "https") and url.hostname and not url.username, "Need a source URL")
        years = row["years"]
        require(
            years is None
            or (len(years) == 2 and all(type(y) is int for y in years) and years[0] <= years[1]),
            f"Invalid date range {key}",
        )
        if "file" in row:
            require(
                "sha256" in row
                and row["file"] == Path(row["file"]).name
                and row["file"] not in ("", ".", "..")
                and not any(c in row["file"] for c in "/\\:"),
                "Use a plain filename and a fingerprint",
            )
        if "sha256" in row:
            require(re.fullmatch("[a-f0-9]{64}", row["sha256"]), f"Bad fingerprint {key}")
        if "size_px" in row:
            require(
                len(row["size_px"]) == 2 and all(type(v) is int and v > 0 for v in row["size_px"]),
                "Invalid image dimensions",
            )
        row["verified_local"] = False
        if args.local and "file" in row:
            base = args.local.resolve()
            path = (base / row["file"]).resolve()
            require(base in path.parents and path.is_file(), f"Missing or external file {key}")
            require(digest(path) == row["sha256"], f"Changed bytes for {key}")
            if "size_px" in row:
                from PIL import Image

                with Image.open(path) as image:
                    require(list(image.size) == row["size_px"], f"Check image dimensions for {key}")
                    image.verify()
            row["verified_local"] = True
        items[key] = row
    require(items, "Empty index")
    save(args.output, items)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--local", type=Path, help="Verify files in this private directory")
    run(parser.parse_args())
