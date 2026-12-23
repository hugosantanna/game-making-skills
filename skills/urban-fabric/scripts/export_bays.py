"""Worker for trusted Regia sources staged by regia.py in a disposable folder."""
import json
from pathlib import Path
import sys


def main():
    root = Path.cwd()
    sys.path.insert(0, str(root / "District" / "Tools"))
    import stonework as sw
    import breeze
    if sw.ROOT.resolve() != (root/"District").resolve():
        raise ValueError("Refuse to export outside the staged directory")
    sw.surfaces.update(json.loads((root / "materials.json").read_text(encoding="utf-8")))
    breeze.canopies()
    (root / "export.json").write_text(json.dumps(
        dict(actors=sw.chunks, meshes=sw.mesh_records, linen=sw.surfaces["LinenTension"]),
        indent=2, sort_keys=True, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
