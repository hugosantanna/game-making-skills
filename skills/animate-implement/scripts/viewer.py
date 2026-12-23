"""Bundle a local GLB with an installed Three.js r187 package. No server or CDN."""
import argparse
import base64
import html
import json
import math
import struct
from pathlib import Path


def data(raw, kind):
    return "data:" + kind + ";base64," + base64.b64encode(raw).decode()


def playback(raw, report=None):
    """Read authored timing and verify the clip names before creating a review."""
    if len(raw) < 20:
        raise ValueError("Incomplete GLB header")
    magic, version, size, length, kind = struct.unpack_from("<4sIII4s", raw)
    if (magic, version, kind) != (b"glTF", 2, b"JSON") or size != len(raw) or length > size-20:
        raise ValueError("Expected a complete glTF 2.0 binary file")
    asset = json.loads(raw[20:20+length])
    if not asset.get("skins") or not asset.get("animations"):
        raise ValueError("Expected a skinned character with animation clips")
    for source in asset.get("buffers", []) + asset.get("images", []):
        if "uri" in source and not source["uri"].startswith("data:"):
            raise ValueError("Pack external resources in the GLB for offline playback")
    if report is None:
        return {"fps": 30, "clips": {}}
    data = json.loads(report.read_text(encoding="utf-8-sig"))

    def number(value, label, minimum=0, maximum=1e6):
        if type(value) not in (float, int) or not math.isfinite(value) or not minimum <= value <= maximum:
            raise ValueError("Invalid " + label)
        return value

    fps = number(data["fps"], "frame rate", 1, 1000)
    clips = data["clips"]
    names = [clip.get("name") for clip in asset["animations"]]
    if len(names) != len(set(names)) or set(names) != set(clips):
        raise ValueError("The clip names in the GLB and motion report differ")
    result = {"fps": fps, "clips": {}}
    for clip in asset["animations"]:
        name = clip["name"]
        meta = clips[name]
        duration = number(meta["duration_s"], "duration", .0001)
        timed = [asset["accessors"][s["input"]] for s in clip["samplers"]]
        if not timed or any("max" not in a or "min" not in a for a in timed):
            raise ValueError("Missing time range for " + name)
        last = max(number(a["max"][0], "duration") for a in timed)
        first = min(number(a["min"][0], "start") for a in timed)
        if first > .0001 or abs(last-duration) > .0001:
            raise ValueError("GLB timing differs from the motion report for " + name)
        loop = meta["loop"]
        if not isinstance(loop, bool):
            raise ValueError("Expected a loop flag for " + name)
        travel = number(meta.get("travel_m", 0), "stride distance")
        result["clips"][name] = {"loop": loop, "duration": duration,
                                "travel": travel if data.get("mode") == "in-place" else 0}
    for key in ("seat_height_m", "seat_center_behind_start_m"):
        if key in data:
            result[key] = number(data[key], key, .04, 10)
    return result


def bundle(three, motion, output, title, reference=None, credit="", report=None, poses=None):
    modules = {
        "three-core": "build/three.core.js",
        "three": "build/three.module.js",
        "geometry": "examples/jsm/utils/BufferGeometryUtils.js",
        "skeleton": "examples/jsm/utils/SkeletonUtils.js",
        "loader": "examples/jsm/loaders/GLTFLoader.js",
        "orbit": "examples/jsm/controls/OrbitControls.js",
    }
    imports = {}
    for key, name in modules.items():
        text = (three / name).read_text(encoding="utf8")
        for dep, label in [("./three.core.js","three-core"),("../utils/BufferGeometryUtils.js","geometry"),
                           ("../utils/SkeletonUtils.js","skeleton")]:
            text = text.replace("from '"+dep+"'", "from '"+label+"'")
        imports[key] = data(text.encode(), "text/javascript")
    raw = motion.read_bytes()
    if report is None and motion.with_name("motion.json").is_file():
        report = motion.with_name("motion.json")
    settings = playback(raw, report)
    page = Path(__file__).with_name("viewer.html").read_text(encoding="utf8")
    page = page.replace("@LICENSE@",html.escape((three/"LICENSE").read_text(encoding="utf8")))
    page = page.replace("@MAP@", json.dumps({"imports":imports})).replace("@GLB@",data(raw,"model/gltf-binary"))
    page = page.replace("@PLAYBACK@", json.dumps(settings).replace("<", "\\u003c"))
    refs = {}
    if reference:
        for key,name in [("front","body-front.png"),("head","head-front.png"),("walk","walk-contact.png")]:
            path=(reference/"images"/name).resolve()
            if not path.is_relative_to(reference.resolve()):
                raise ValueError("Image path outside the reference pack")
            if key=="walk" and not path.exists():
                continue
            refs[key]=data(path.read_bytes(),"image/png")
    if poses:
        if not reference or poses.suffix.lower() != ".png":
            raise ValueError("Provide a reference pack and a PNG for the optional pose sheet")
        refs["poses"]=data(poses.read_bytes(),"image/png")
    page=page.replace("@REFERENCES@",json.dumps(refs))
    with output.open("x", encoding="utf8") as f:
        f.write(page.replace("@TITLE@", html.escape(title)).replace("@CREDIT@",html.escape(credit)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("three",type=Path)
    p.add_argument("motion",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--title",default="Character study")
    p.add_argument("--reference",type=Path,help="Optionally embed body-front.png and head-front.png from a local pack")
    p.add_argument("--credit",default="",help="Verified model revision and engine credits")
    p.add_argument("--report",type=Path,help="Timing report, defaults to motion.json beside the GLB if present")
    p.add_argument("--poses",type=Path,help="Optional 2D sit and wave PNG to use with the reference pack")
    a=p.parse_args()
    bundle(a.three,a.motion,a.output,a.title,a.reference,a.credit,a.report,a.poses)
