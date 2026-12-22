"""Measure reserved photo landmarks in a reopened model and prepare an offline review."""

import base64
import argparse
import hashlib
import json
import math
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
    camera, folder = read(args.camera), args.model
    report = read(folder / "measurement.json")
    require(report["camera_sha256"] == digest(args.camera), "Camera changed since measurement")
    require(report["master_sha256"] == digest(folder / "Corner.blend"), "Master changed since measurement")
    for key in ("matched", "corner"):
        require(report["images"][key] == digest(folder / (key + ".png")), "Render changed: " + key)
    rows = []
    require(camera["fit"] and len(camera["check"]) >= 2, "Need both controls and separate checks")
    require(set(camera["check"]).isdisjoint(camera["fit"]), "Reused control")
    for group in ("fit", "check"):
        for name, target in camera[group].items():
            x, y, depth = report["projected"][name]
            w, h = camera["photo"]["size_px"]
            require(depth > 0 and 0 <= x < w and 0 <= y < h, f"Off-frame or hidden behind camera: {name}")
            rows.append(
                dict(
                    id=name, group=group, expected=target, actual=[x, y], error_px=math.dist(target, [x, y])
                )
            )

    def rms(group):
        errors = [r["error_px"] for r in rows if r["group"] == group]
        return math.sqrt(sum(e * e for e in errors) / len(errors))

    worst = max(r["error_px"] for r in rows if r["group"] == "check")
    passed = worst <= camera["check_limit_px"] and abs(rms("fit") - camera["fit_rms_px"]) < 0.05
    result = dict(
        passed=passed,
        control_rms_px=rms("fit"),
        check_rms_px=rms("check"),
        worst_px=worst,
        limit_px=camera["check_limit_px"],
        rows=rows,
        measurement_sha256=digest(folder / "measurement.json"),
    )
    args.output.mkdir(parents=True, exist_ok=False)
    save(args.output / "residuals.json", result)
    view = dict(result, source=camera["photo"], assumptions=camera["assumptions"])
    for name in ("matched", "corner"):
        view[name] = base64.b64encode((folder / (name + ".png")).read_bytes()).decode("ascii")
    html = (Path(__file__).resolve().parents[1] / "assets" / "review.html").read_text(encoding="utf-8")
    payload = json.dumps(view, ensure_ascii=True, allow_nan=False).replace("<", "\\u003c")
    (args.output / "index.html").write_text(
        html.replace("/*DATA*/null", payload), encoding="utf-8", newline="\n"
    )
    print(f"Check RMS {rms('check'):.2f} px, worst {worst:.2f} px. Inspect the comparison visually.")
    require(passed, "Residual or saved-camera consistency check failed. Review the recorded discrepancies.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("camera", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    run(parser.parse_args())
