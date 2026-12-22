"""Rebuild the Lido study from reviewed measurements. No downloads or installation."""

import argparse
import os
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New run directory")
    parser.add_argument("--skills", type=Path, default=HERE.parents[1] / "skills")
    parser.add_argument("--local", type=Path, help="Private originals to verify against the catalog")
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
    parser.add_argument("--prepare-only", action="store_true", help="Stop before Blender")
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)

    def step(name, script, *params):
        path = args.skills / name / "scripts" / (script + ".py")
        print(name, flush=True)
        if script == "building":
            command = [
                args.blender,
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--offline-mode",
                "-t",
                "8",
                "--python-exit-code",
                "1",
                "-P",
                path,
                "--",
            ]
        else:
            command = [sys.executable, "-B", "-X", "utf8", path]
        subprocess.run([*command, *params], check=True)

    brief, sources, evidence, site, kit, materials, camera = (
        out / (key + ".json")
        for key in ("brief", "sources", "evidence", "site", "kit", "materials", "camera")
    )
    drawing = out / "draw" / "blueprint.json"
    step("research-historical-city", "brief", HERE / "brief.json", brief)
    step(
        "collect-historical-references",
        "sources",
        HERE / "sources.json",
        sources,
        *(["--local", args.local] if args.local else []),
    )
    step("catalog-historical-evidence", "evidence", brief, sources, HERE / "claims.json", evidence)
    step("reconstruct-historical-map", "survey", HERE / "survey.json", sources, site)
    step("create-building-reference", "drawing", HERE / "building.json", site, evidence, drawing.parent)
    step("create-architectural-kit", "kit", drawing, kit)
    step("create-historical-materials", "materials", HERE / "palette.json", evidence, materials)
    step("match-historical-camera", "camera", HERE / "camera.json", drawing, sources, camera)
    if args.prepare_only:
        print(drawing)
        return
    step("create-3d-building", "building", drawing, kit, materials, camera, out / "model")
    step("validate-historical-reconstruction", "review", camera, out / "model", out / "review")
    print(out / "review" / "index.html")


if __name__ == "__main__":
    main()
