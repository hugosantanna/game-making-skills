"""Verify a local Mota reference manifest and a manually authored design."""
import hashlib
import json
import math
from pathlib import Path
import re

COLORS = "skin hair temple eyes lips coat trim brass scarf pants boots sole".split()


def read_pack(folder, design_path):
    folder = Path(folder).resolve()
    raw = (folder / "manifest.json").read_bytes()
    doc = json.loads(raw)
    if doc["schema"] != 1 or doc["status"] != "complete" or doc["missing"]:
        raise ValueError("Use a completed schema 1 character pack")
    views = {}
    hashes = set()
    for view in doc["views"]:
        key = view["shot"]["id"]
        p = (folder / view["file"]).resolve()
        if not p.is_relative_to(folder) or not p.is_file():
            raise ValueError(f"Invalid image path for {key}")
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest != view["sha256"] or key in views or digest in hashes:
            raise ValueError(f"Changed or duplicate reference {key}")
        hashes.add(digest)
        views[key] = view
    for key, view in views.items():
        expected = {k: views[k]["sha256"] for k in view["shot"]["references"]}
        if view["inputs"] != expected:
            raise ValueError(f"Stale reference chain for {key}")
    required = {"body-front", "body-profile-right", "body-back", "head-front", "head-profile-right"}
    if required - views.keys():
        raise ValueError(f"Missing anchors {sorted(required - views.keys())}")
    design = json.loads(Path(design_path).read_text(encoding="utf-8-sig"))
    if design["name"] != doc["brief"]["name"]:
        raise ValueError("Character and design names differ")
    for key, low, high in [("height_m", 1.2, 2.3), ("shoulders_m", .23, .55), ("hips_m", .14, .31)]:
        v = design[key]
        if type(v) not in (float, int) or not math.isfinite(v) or not low <= v <= high:
            raise ValueError(f"Outside the adult study rig range for {key}")
    if not design["height_basis"].strip() or not design["design"].strip():
        raise ValueError("Document scale and design choices")
    height = doc["brief"].get("height_cm")
    if height is not None and abs(height / 100 - design["height_m"]) > .001:
        raise ValueError("Height differs from the reference pack")
    for key in COLORS:
        if not re.fullmatch("[0-9a-fA-F]{6}", design["palette"][key]):
            raise ValueError(f"Expected six hex digits for {key}")
    return design, dict(name=design["name"], manifest_sha256=hashlib.sha256(raw).hexdigest(),
                        views=len(views), anchors=sorted(required), design=design)
