"""Schedule reusable façade bays and story-specific placements on two frontages."""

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
    b = read(args.blueprint)
    require(b["unit"] == "m", "Metric blueprint required")
    levels = b["levels"]
    require(
        len(levels) == len(b["heights"]) + 1
        and levels[0] == 0
        and abs(levels[-1] - b["size"][2]) < 0.001
        and all(abs(hi - lo - h) < 0.001 for lo, hi, h in zip(levels, levels[1:], b["heights"])),
        "Story level mismatch",
    )
    types, instances = {}, []
    for face in ("front", "side"):
        run = b["runs"][face]
        require(len(run) == len(b[face]) + 1, "Wrong number of bay joints")
        require(abs(run[0] - b["radius"]) < 0.001, "Corner gap")
        layout = b.get("layout", {}).get(face)
        if layout is not None:
            require(
                len(layout) == len(b["heights"]) and all(len(row) == len(b[face]) for row in layout),
                "Expected a module at every bay and level",
            )
        for i, width in enumerate(b[face]):
            require(abs(run[i + 1] - run[i] - width) < 0.001, "Bay run mismatch")
            for j, height in enumerate(b["heights"]):
                kind = "display" if j == 0 else "balcony" if j == 1 or (j == 3 and i % 3 == 0) else "sash"
                if j == 0 and (
                    i == 0 or i == len(b[face]) - 1 or (face == "front" and i == b["sign_bays"])
                ):
                    kind = "door"
                if layout is not None:
                    kind = layout[j][i]
                    require(isinstance(kind, str) and kind.strip(), "Give each module a name")
                spec = dict(width=width, height=height, kind=kind)
                key = f"{kind}-{width}-{height}"
                require(
                    width >= 1.8 and height >= 1.8 and types.setdefault(key, spec) == spec, "Invalid module"
                )
                instances.append(dict(type=key, face=face, bay=i, level=j, start=run[i], z=b["levels"][j]))
        target = b["size"][0 if face == "front" else 1]
        require(abs(run[-1] - target) < 0.001, "Incomplete frontage")
    save(args.output, dict(types=types, instances=instances, blueprint_sha256=digest(args.blueprint)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blueprint", type=Path)
    parser.add_argument("output", type=Path)
    run(parser.parse_args())
