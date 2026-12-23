"""Stage a verified generator change for Regia's Mese awnings on disposable inputs."""
import argparse
import difflib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from bay_checks import compare, mesh
from captures import check, manifest, save, sha, stamp
from regia_patch import modify, specs

# Code runs only from a temporary snapshot with all local imports identified.
# A revision mismatch is a request for a human port, never a fuzzy patch.
PINS = {
    "mesh_record": "9045a2e5972f6d1834f3dc3d1d45609c031dad0bf790b23aab1c89b5712b6e66",
    "stonework": "2026ce9a6481cf6641d1fc98268ea8f0ae737387b936a6fd9b8806c1937e2ceb",
    "mason": "eeedf7f904ff008e39204f95058050cf8fd4a66d659c95345af046403030c41b",
    "transfer": "1abecbec5500478d7433475f7584dd36288c79c6878e7872ff8409f818935b1c",
    "finishes": "27cbf89b96af42f1ef94f97bd607a70c39b264ec7753bc9cd255f280123a2bee",
    "goods": "8401b1f8b674fcfa150537173af1f2ee5e7438ee013db84f0aa341f12f940f9b",
    "openings": "9498e2221228610d68a5c7a974c6577c36cb600f058a06f78cafd1289385eae2",
    "quarters_palette": "f1c2433aa345e6ec543645508537aa579e2e1c43b12d89e111bb2059fec926b0",
    "house": "4b0da8e652b77db0db0dcb453ba0f334f964ce931221278552d31f84fcfe4f66",
    "street": "d354be02aa06a30e1813ec180973779ea6de6e97a1cc7edcaafb9db99016df39",
    "arcades": "a0a5794a6903eeb71d82ed0168e79304fcf5afd76339a85a6206e7c693268698",
    "avenue": "bab9eb49cf167cf8556d553ce801cedd9fa0d79503c9dffe89dd1fceb161b7fc",
    "bread": "0c0febc64f247a86f8124b460f1646bd2beffd4e9a5814fc07a3d0527c3fe279",
    "wearing": "b2b8bb818a74348ee7f91e6cd366ff207e63a84f37dc5e9f07951338f8d82afc",
    "breeze": "284b133bc531e790eb554f5c21abf01a82625555a6eba813838e9d234629ee34"
}
WIND = "d3055e6917535c2c6c1983cb9a99058f4de95580ef737e9dc4fa5e470183e956"

FILES = Path(__file__).parent.resolve()
REL = "Constantinople1150/District/Tools/breeze.py"


def load(p):
    return json.loads(p.read_bytes())


def get_source(district, required=None):
    modules = {}
    for k, expected in PINS.items():
        if required is not None and k not in required:
            continue
        src = (district / "Tools" / (k + ".py")).read_bytes().replace(b"\r\n", b"\n")
        check(sha(src) == expected, f"{k}.py changed. Port and revalidate the repair against that revision.")
        modules[k] = src
    if "breeze" not in modules:
        return modules
    material = (district / "Tools/install.py").read_bytes().replace(b"\r\n", b"\n")
    start = material.index(b"        def wave(velocity,wavelength):")
    end = material.index(b"        elif r.get('fire'):", start)
    check(sha(material[start:end]) == WIND, "The wind model changed. Recalibrate the wind test.")
    return modules


def export(modules, materials, worker="export_bays.py"):
    with tempfile.TemporaryDirectory(prefix="uf-bay-") as tmp:
        root = Path(tmp)
        tools = root / "District/Tools"
        tools.mkdir(parents=True)
        for k, content in modules.items():
            (tools / (k + ".py")).write_bytes(content)
        save(root/"materials.json", materials)
        subprocess.run([sys.executable, "-I", "-B", str(FILES / worker)],
                       cwd=root, check=True, timeout=180)
        record = load(root/"export.json")
        data = {p.stem: p.read_bytes() for p in (root / "District/Art/Scene").glob("*.regia")}
    return record, data


def contents(folder):
    return {f.relative_to(folder).as_posix(): stamp(f) for f in sorted(folder.rglob("*"))
            if f.is_file() and f != folder/"files.json"}


def analyse(district, photos, scene, wind, candidate=None):
    check(8 <= wind <= 4096, "Use between 8 and 4096 wind samples")
    original = get_source(district)
    src = original["breeze"]
    bays = specs(src)
    replacement = modify(src)
    patch = "".join(difflib.unified_diff(src.decode().splitlines(True),
                                        replacement.splitlines(True), "a/"+REL, "b/"+REL))
    doc = load(scene/"world.json")
    targets = {name for name, info in doc["meshes"].items()
               if "LinenTension" in info["materials"] or name.startswith("Suncloth")}
    check(targets == set(bays), "Different Suncloth kit or extra instances need review")
    actors = [a for a in doc["actors"] if a[0] in bays]
    check(sorted(a[0] for a in actors) == sorted(bays), "Actor count differs from the measured 12")
    cloth = doc["materials"]["LinenTension"]
    check(cloth.get("both") and cloth.get("wind"), "Expected two-sided, wind-enabled linen")
    related = {k: doc["meshes"][k] for k in sorted(bays)}
    if candidate is None:
        old, baseline = export(original, doc["materials"])
        check(old["meshes"] == related and old["actors"] == actors and old["linen"] == cloth,
              "Baseline generator differs from the supplied scene")
        for k in bays:
            check(baseline[k] == (scene/(k+".regia")).read_bytes(), "Different baseline: "+k)
        updated = dict(original, breeze=replacement.encode())
        new, data = export(updated, doc["materials"])
    else:
        check((candidate/"breeze.py").read_bytes() == replacement.encode(), "Candidate generator changed")
        check((candidate/"breeze.patch").read_bytes() == patch.encode(), "Candidate patch changed")
        check(load(candidate/"specs.json") == bays, "Support data changed")
        new = load(candidate/"export.json")
        data = {k: (candidate/"Scene"/(k+".regia")).read_bytes() for k in bays}
    check(new["actors"] == actors and new["linen"] == cloth, "Actor or linen settings changed")
    check(set(data) == set(bays) == set(new["meshes"]), "Incomplete candidate")
    rows = {}
    for a in actors:
        key = a[0]
        raw = (scene / (key+".regia")).read_bytes()
        x, y = related[key], new["meshes"][key]
        flags = lambda m: {k:v for k,v in m.items() if k not in ("hash","bbox","triangles")}
        check(flags(x) == flags(y), "Render or collision flag change for "+key)
        result = compare(mesh(raw,x), mesh(data[key],y), bays[key], a, photos, wind)
        result.update(input_sha256=sha(raw), candidate_sha256=sha(data[key]))
        rows[key] = result
    summary = dict(schema=1, stage="isolated generator repair", source=REL,
                   source_sha256=sha(src), replacement_sha256=sha(replacement.encode()),
                   wind_expression_sha256=WIND, family="LinenTension", units="m",
                   samples_per_bay=wind, bays=rows, shots=photos, game_changed=False,
                   unverified=["Packaged result and streaming", "In-game wind and collision",
                               "Occlusion and adjacent actors", "Ground clearance over terrain"])
    return summary, new, data, replacement, patch, bays


def stage(district, dest, scene, photos, wind):
    district = district.resolve()
    scene = (scene or district/"Art/Scene").resolve()
    check(not dest.exists() and not dest.is_symlink(), "Choose a new staging folder")
    check(not any(dest.resolve().is_relative_to(p) for p in (district, scene, FILES.parent)),
          "Stage outside the district, input scene and installed skill")
    shots = manifest(photos)
    report, new, data, replacement, patch, bays = analyse(district,shots,scene,wind)
    dest.mkdir(parents=True,exist_ok=False)
    (dest/"Scene").mkdir()
    for k, payload in data.items():
        (dest/"Scene"/(k+".regia")).write_bytes(payload)
    (dest/"breeze.py").write_bytes(replacement.encode())
    (dest/"breeze.patch").write_bytes(patch.encode())
    for k, obj in (("export",new),("report",report),("cameras",shots),("specs",bays)):
        save(dest/(k+".json"),obj)
    save(dest/"files.json",contents(dest))
    return report


def verify(district, dest, scene, photos, rebuild):
    scene = scene or district/"Art/Scene"
    check(not any(p.is_symlink() for p in dest.rglob("*")), "Unexpected links in candidate")
    check(contents(dest) == load(dest/"files.json"), "Missing, changed or extra files")
    shots = manifest(photos)
    check(shots == load(dest/"cameras.json"), "Pass the same F12 pairs, in the original order")
    saved = load(dest/"report.json")
    report = analyse(district,shots,scene,saved["samples_per_bay"],dest)[0]
    check(saved == report, "Evidence is stale. Regenerate the candidate.")
    if rebuild:
        rebuilt = analyse(district,shots,scene,saved["samples_per_bay"])[0]
        check(report == rebuilt, "Independent export differs")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("repair","verify"))
    p.add_argument("district", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--scene", type=Path, help="Defaults to DISTRICT/Art/Scene")
    p.add_argument("--photo", action="append", default=[], type=Path)
    p.add_argument("--wind", type=int, default=240)
    p.add_argument("--rebuild", action="store_true", help="Replay both exports during verification")
    a = p.parse_args()
    if a.action == "repair":
        data = stage(a.district,a.folder,a.scene,a.photo,a.wind)
    else:
        data = verify(a.district,a.folder,a.scene,a.photo,a.rebuild)
    count = len(data["bays"])
    print(f"{count} awnings / {data['samples_per_bay']} wind samples each / no game changes")
    print(a.folder/"report.json")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, IndexError, OSError, subprocess.SubprocessError) as e:
        sys.exit(f"Stopped: {e}")
