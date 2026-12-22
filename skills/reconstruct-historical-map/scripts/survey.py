"""Register page coordinates to a metric grid and establish a local street frame."""

import numpy as np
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
    s, sources = read(args.survey), read(args.sources)
    ref = sources[s["source"]]
    require(
        ref["kind"] == "map" and s["crs"].strip() and s["page_units"].strip(), "Identify the sheet and grid"
    )
    fits, checks = s["control"], s["checks"]
    require(len(fits) >= 3 and checks, "Need three controls and an independent check")
    all_points = fits + checks
    page, grid = (np.array(a, dtype=float) for a in zip(*all_points))
    require(
        page.shape == grid.shape == (len(all_points), 2) and np.isfinite([page, grid]).all(), "Invalid pair"
    )
    for data in (page, grid):
        require(len(np.unique(data, axis=0)) == len(data), "Control or check reused")
    design = np.column_stack((page, np.ones(len(page))))
    matrix, _, rank, _ = np.linalg.lstsq(design[: len(fits)], grid[: len(fits)], rcond=None)
    require(rank == 3 and np.linalg.matrix_rank(matrix[:2]) == 2, "Degenerate controls")
    residual = np.linalg.norm(design @ matrix - grid, axis=1)
    require(max(residual) <= s["tolerance_m"], "Grid residual exceeds tolerance")
    origin = np.r_[s["origin"], 1] @ matrix
    direction = np.r_[s["along"], 1] @ matrix - origin
    span = np.linalg.norm(direction)
    require(span > 0.01, "Need a nonzero frontage")
    x, y = direction / span
    axes = np.array([[x, y], [-y, x]])
    trace = np.array(s["trace"], dtype=float)
    require(trace.ndim == 2 and trace.shape[1] == 2 and len(trace) >= 3, "Trace at least three corners")
    points = (np.column_stack((trace, np.ones(len(trace)))) @ matrix - origin) @ axes.T
    require(np.linalg.matrix_rank(points - points[0]) == 2, "Degenerate outline")
    save(
        args.output,
        dict(
            source=s["source"],
            years=ref["years"],
            crs=s["crs"],
            unit="m",
            page_to_grid=matrix.tolist(),
            origin=origin.tolist(),
            axes=axes.tolist(),
            span_m=float(span),
            outline=points.tolist(),
            residuals_m=residual.tolist(),
            checks=len(checks),
            assumptions=s["assumptions"],
            survey_sha256=digest(args.survey),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("survey", type=Path)
    parser.add_argument("sources", type=Path)
    parser.add_argument("output", type=Path)
    run(parser.parse_args())
