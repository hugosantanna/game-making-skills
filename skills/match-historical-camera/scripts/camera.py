"""Fit a perspective camera from a starting pose and labeled 3D to pixel correspondences."""

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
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
    a, model, sources = map(read, (args.camera, args.blueprint, args.sources))
    photo = sources[a["source"]]
    require(
        photo["kind"] == "photograph" and len(photo["sha256"]) == 64, "Choose a fingerprinted photograph"
    )
    width, height = photo["size_px"]
    require(model["unit"] == "m", "Use metre coordinates")
    fit, checks = a["fit"], a["check"]
    require(
        len(fit) >= 6 and len(checks) >= 2 and set(fit).isdisjoint(checks),
        "Use six or more controls and two or more separate checks",
    )
    rows = {**fit, **checks}
    xyz = np.array([model["anchors"][name] for name in rows], dtype=float)
    uv = np.array(list(rows.values()), dtype=float)
    require(xyz.shape == (len(rows), 3) and uv.shape == (len(rows), 2), "Use XYZ and UV")
    for arr in (xyz, uv):
        require(
            np.isfinite(arr).all() and len(np.unique(arr, axis=0)) == len(rows),
            "Reused or non-finite point",
        )
    require(((uv >= 0) & (uv < [width, height])).all(), "Point outside uncropped image")
    data = xyz[: len(fit)]
    rank = np.linalg.matrix_rank(data - data.mean(axis=0))
    require(
        rank >= 2 and (rank == 3 or not a["solve_focal"]), "Spread controls in depth or fix focal length"
    )
    center = np.array(a["principal_px"], float)
    require(center.shape == (2,) and np.isfinite(center).all(), "Invalid principal point")
    lo, hi = a["range_px"]
    require(0 < lo <= a["focal_px"] <= hi and lo < hi, "Check focal range")
    require(
        len(a["eye_m"]) == len(a["yaw_pitch_roll_deg"]) == 3 and type(a["solve_focal"]) is bool,
        "Check pose and focal mode",
    )
    start = [*a["eye_m"], *np.radians(a["yaw_pitch_roll_deg"])]
    bounds = ([-np.inf] * 6, [np.inf] * 6)
    if a["solve_focal"]:
        start.append(a["focal_px"])
        bounds[0].append(lo)
        bounds[1].append(hi)

    def camera(v):
        yaw, pitch, roll = v[3:6]
        basis = Rotation.from_euler("ZXZ", [-yaw, np.pi / 2 + pitch, roll]).as_matrix()
        return basis, float(v[6] if len(v) == 7 else a["focal_px"])

    def error(v):
        basis, focal = camera(v)
        coords = (data - v[:3]) @ basis
        depth = np.maximum(-coords[:, 2:3], 0.001)
        return (center + coords[:, :2] * [focal, -focal] / depth - uv[: len(fit)]).ravel()

    result = least_squares(error, start, bounds=bounds, x_scale="jac", max_nfev=3000)
    basis, focal = camera(result.x)
    require(
        result.success and np.linalg.matrix_rank(result.jac) == len(start), "Camera fit did not converge"
    )
    require(not np.any(result.active_mask), "Focal estimate hit a bound. Revisit the assumptions")
    require(np.all(((xyz - result.x[:3]) @ basis)[:, 2] < 0), "Landmark behind camera")
    rms = math.sqrt(float(result.fun @ result.fun) / len(fit))
    require(
        rms <= a["fit_limit_px"] and a["check_limit_px"] > 0, f"Check camera controls, RMS {rms:.2f} px"
    )
    save(
        args.output,
        dict(
            photo=photo,
            eye_m=result.x[:3].tolist(),
            axes=basis.tolist(),
            principal_px=center.tolist(),
            focal_px=focal,
            fit_rms_px=rms,
            fit=fit,
            check=checks,
            check_limit_px=a["check_limit_px"],
            assumptions=a["assumptions"],
            blueprint_sha256=digest(args.blueprint),
        ),
    )
    print(f"Control RMS {rms:.2f} px. Reserved {len(checks)} checks for the reopened Blender scene.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("camera", type=Path)
    parser.add_argument("blueprint", type=Path)
    parser.add_argument("sources", type=Path)
    parser.add_argument("output", type=Path)
    run(parser.parse_args())
