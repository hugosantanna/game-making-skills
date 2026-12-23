"""Prepare a private, empty Unreal project for one weather comparison.

The separate editor script refuses existing project content. It never opens a game.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

TEMPLATE = """[/Script/EngineSettings.GameMapsSettings]
EditorStartupMap=/Engine/Maps/Entry
GameDefaultMap=/Engine/Maps/Entry

[/Script/Engine.RendererSettings]
r.DefaultFeature.AutoExposure=False
r.DefaultFeature.MotionBlur=False
r.DynamicGlobalIlluminationMethod=0
r.ReflectionMethod=2
r.Shadow.Virtual.Enable=0
r.RayTracing=False
r.GenerateMeshDistanceFields=False
r.AntiAliasingMethod=2

[DevOptions.Shaders]
PercentageUnusedShaderCompilingThreads=60

[/Script/AndroidFileServerEditor.AndroidFileServerRuntimeSettings]
bEnablePlugin=False
bAllowNetworkConnection=False
"""

PROJECT = "StreetWeatherStudy"
MARKER = ".weather-inspection.json"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1<<20), b""):
            h.update(chunk)
        return h.hexdigest()


def inspect(folder):
    manifest = folder / "inspection.json"
    require(manifest.stat().st_size < 128_000 and not manifest.is_symlink(), "Invalid exchange.")
    doc = json.loads(manifest.read_text(encoding="utf8"))
    require(doc["format"] == "street-weathering-inspection/1", "Unknown inspection set.")
    require(doc["state"] in ("dry","rain","drying"), "Unknown state.")
    require(3 <= doc["length_m"] <= 250 and 2.4 <= doc["width_m"] <= 40, "Invalid footprint.")
    names = set(doc["sha256"])
    required = {"Ground.fbx","albedo.png","normal.png","physical.png"}
    require(required <= names <= required|{"Details.fbx","Backdrop.fbx"}, "Unexpected exchange files.")
    require(isinstance(doc.get("street"),str) and doc["street"].isprintable()
            and 0<len(doc["street"])<=120 and isinstance(doc.get("source"),str)
            and re.fullmatch(r"[0-9a-f]{64}",doc["source"]), "Missing source identity.")
    require(type(doc["detail_count"]) is int and doc["detail_count"]>=0
            and bool(doc["detail_count"]) == ("Details.fbx" in names), "Detail count differs from export.")
    for name, sha in doc["sha256"].items():
        f = folder/name
        require(f.is_file() and not f.is_symlink() and f.resolve().parent == folder.resolve()
                and digest(f)==sha, "Missing or changed "+name)
    require({"player","reverse"} <= set(doc["cameras"]) <= {"player","reverse","drain","stable","low"},
            "Missing or unknown camera.")
    for cam in doc["cameras"].values():
        require(len(cam["eye_m"])==len(cam["target_m"])==3 and 10 <= cam["hfov"] <= 120 and
                all(math.isfinite(v) and abs(v)<1000 for v in cam["eye_m"]+cam["target_m"]) and
                math.dist(cam["eye_m"],cam["target_m"])>.01, "Invalid camera.")
    return doc


def prepare(exchange, root, version="5.9", width=1280):
    exchange = exchange.resolve()
    doc = inspect(exchange)
    require(re.fullmatch(r"5\.[0-9]{1,2}",version) and type(width) is int and 480 <= width <= 3840,
            "Expected Unreal 5.x and 480–3840 pixels wide.")
    require(not root.exists() and not root.is_symlink(), "Use a new empty project path.")
    require(not root.resolve().is_relative_to(exchange), "Keep the project separate from the inspection set.")
    for parent in root.resolve().parents:
        require(not next(parent.glob("*.uproject"),None), "Choose a scratch directory outside the game.")
    root.mkdir(parents=True,exist_ok=False)
    (root/"Content").mkdir()
    (root/"Config").mkdir()
    project = {"FileVersion":3, "EngineAssociation":version, "Category":"Sample",
               "Description":"Temporary street weathering comparison",
               "Plugins":[{"Name":n,"Enabled":True} for n in ("PythonScriptPlugin","EditorScriptingUtilities")]}
    project_file = root/(PROJECT+".uproject")
    project_file.write_text(json.dumps(project,indent=2)+"\n",encoding="utf8")
    (root/"Config"/"DefaultEngine.ini").write_text(TEMPLATE,encoding="utf8")
    marker = dict(format=doc["format"],exchange=str(exchange),width=width,
                  manifest=digest(exchange/"inspection.json"),project=digest(project_file))
    (root/MARKER).write_text(json.dumps(marker,indent=2)+"\n",encoding="utf8")
    return project_file.resolve()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exchange",type=Path)
    parser.add_argument("new_project",type=Path)
    parser.add_argument("--version",default="5.9")
    parser.add_argument("--width",type=int,default=1280)
    args = parser.parse_args()
    try:
        print(prepare(args.exchange,args.new_project,args.version,args.width))
    except (ValueError,KeyError,TypeError,OSError,AttributeError,OverflowError) as exc:
        print("Cannot prepare inspection:",exc,file=sys.stderr)
        sys.exit(2)
