"""Build a fresh weathering package for one road segment. Python 3.10+ and NumPy."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from weather_plan import SEASONS, STATES, from_street, plan, starter, validate, need

PRESETS = ("market","avenue","alley","court")


def read(path):
    def unique(pairs):
        d={}
        for key,value in pairs:
            need(key not in d,f"Repeated key {key!r}")
            d[key]=value
        return d
    need(path.stat().st_size<=8_000_000,"Split large briefs into measured segments.")
    return json.loads(path.read_text(encoding="utf-8-sig"),object_pairs_hook=unique)


def address(d,preset):
    if preset=="court":
        d.update(upkeep=1.,surface="setts",days_since_swept=0,carts=0.,horses=0.,feet=.72,
                 crown_cm=.9,drains=[],gutter_depth_cm=0.)
        for shop in d["shops"]:
            shop["trace"]=None
    elif preset=="avenue":
        d.update(upkeep=.94,surface="setts",days_since_swept=0,carts=.44,horses=.20,feet=.90)
        for drain in d["drains"]:
            drain["flow"]=1.
    elif preset=="alley":
        d.update(upkeep=.08,surface="earth",days_since_swept=13,carts=.8,horses=.88,feet=.54)
        for drain in d["drains"]:
            drain["flow"]=.18
    return d


def notes(p):
    d=p["street"]
    skip="\n".join("- "+s["source"]+" · "+s["kind"]+" · "+s["reason"] for s in p["omitted"]) or "No omitted objects."
    shop="\n".join(f'- {s["source"]} · {s["kind"]} at ({s["x"]:.2f}, {s["y"]:.2f}) m'
                   +(f' near {s["anchor"]}' if s.get("anchor") else '')
                   +(' from an earlier shift' if s.get("residual") else '') for s in p["spills"]) or "No mapped trade spills."
    return f"""# {d['name']}

## Astra · Site

{d['length_m']:g} m × {d['width_m']:g} m with a {d['clear_m']:g} m clear route. {d['surface'].title()} surface. {d['season'].title()} conditions with {d['rain_mm']:g} mm design rain and {d['drying_hours']:g} h drying. Check active traders and drainage against the site before approving the design.

{shop}

## Claude · Surface and details

Use the supplied local measurements. Positive X goes along the lane, positive Y points left and Z is up. Match the player eye line in both directions and take a low view along the wheel tracks. Inspect the exact footprints, shadows, worn edges, pooled water, reflection and the gutter. Keep sources editable and compare the states from the same camera.

## Omitted details

{skip}

## Astra · Integration

The files include {len(p['details'])} proposed pieces. Preserve protected areas. Validate the approved placement in the target world. Unreal transforms are in centimetres, with Y reflected after rotation. The surface maps and standalone Blender scenes are design studies. No approval, live weather, collision or navigation change is implied.
"""


def content(d,ppm,states):
    try:
        from weather_maps import bake, json_bytes
    except ModuleNotFoundError as exc:
        if exc.name=="numpy":
            raise ValueError("NumPy is required for baking. Use Blender in background mode or install NumPy for this interpreter.") from None
        raise
    from weather_sheet import sheet
    p=plan(d)
    yield "brief.json",json_bytes(d)
    yield from bake(p,ppm,states)
    yield "index.html",sheet(p).encode("utf8")
    yield "HANDOFF.md",notes(p).encode("utf8")


def hash_bytes(payload):
    return hashlib.sha256(payload).hexdigest()


def manifest(filemap,ppm,states):
    return dict(version=1,tool="create-weathering",ppm=ppm,states=list(states),sha256=filemap)


def build(d,path,ppm=None,states=STATES):
    validate(d)
    if ppm is None:
        length,width=d["length_m"],d["width_m"]
        ppm=max(16,min(80,int(math.sqrt(2_100_000/(width*length))),int(8180/max(width,length))))
    need(not os.path.lexists(path),"Choose a new output directory.")
    path.parent.mkdir(exist_ok=True,parents=True)
    files={}
    with tempfile.TemporaryDirectory(dir=path.parent,prefix=".weather-") as raw:
        tmp=Path(raw)
        for name,data in content(d,ppm,states):
            file=tmp/name
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(data)
            files[name]=hash_bytes(data)
        result=manifest(files,ppm,states)
        (tmp/"manifest.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8",newline="\n")
        need(not os.path.lexists(path),"Output path has appeared during the build.")
        tmp.rename(path)
    return result


def verify(path,quick=False):
    m=read(path/"manifest.json")
    need(m["version"]==1 and m["tool"] in ("create-weathering","street-weathering"),"Unrecognised package.")
    need(set(m["states"])<=set(STATES) and m["states"],"Missing weather state.")
    root=path.resolve()
    require={"weather.json","brief.json","index.html","HANDOFF.md","elevation.f32","placements.csv","tracks.png","wear.png","access.png"}
    for state in m["states"]:
        require.update(f"{state}/{name}" for name in ("physical.png","albedo.png","normal.png","traces.png","wetness.u8","depth.f32"))
    need(set(m["sha256"])==require,"Unexpected or incomplete file inventory.")
    for name,checksum in m["sha256"].items():
        f=path/name
        need(f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(root)
             and hash_bytes(f.read_bytes())==checksum,"Missing or changed file "+name)
    p=read(path/"weather.json")
    need(p["states"]==m["states"] and p["street"]==read(path/"brief.json"),"Mismatched street brief or states.")
    validate(p["street"])
    if not quick:
        actual={n:hash_bytes(v) for n,v in content(p["street"],m["ppm"],m["states"])}
        need(dict(m,tool="create-weathering")==manifest(actual,m["ppm"],m["states"]),"Generated output differs. Use the original generator and NumPy version, or build a new revision.")
    return p


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="command",required=True)
    init=subs.add_parser("init",help="Write a new brief or adapt an existing street")
    init.add_argument("file",type=Path)
    init.add_argument("--name")
    init.add_argument("--seed",type=int)
    init.add_argument("--from-street",type=Path,metavar="JSON")
    init.add_argument("--phase",default="market")
    init.add_argument("--preset",choices=PRESETS,default="market")
    init.add_argument("--season",choices=SEASONS)
    make=subs.add_parser("build",help="Bake a measured, local material pack")
    make.add_argument("brief",type=Path)
    make.add_argument("folder",type=Path)
    make.add_argument("--ppm",type=int,help="Pixels per metre for the surface textures")
    make.add_argument("--only",choices=STATES,help="Bake only one state")
    check=subs.add_parser("verify",help="Check hashes and regenerate in memory")
    check.add_argument("folder",type=Path)
    check.add_argument("--quick",action="store_true",help="Check inventory and hashes without regeneration")
    a=parser.parse_args(argv)
    if a.command=="init":
        d=from_street(read(a.from_street),a.phase,a.seed) if a.from_street else starter()
        if a.preset=="court" and not a.from_street:
            d.update(name="Court approach",shops=[],crossings=[],slope_pct=-.16)
        if a.name is not None: d["name"]=a.name
        if a.seed is not None: d["seed"]=a.seed
        if a.season is not None: d["season"]=a.season
        validate(address(d,a.preset))
        a.file.parent.mkdir(exist_ok=True,parents=True)
        with a.file.open("x",encoding="utf8",newline="\n") as out:
            out.write(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
        print(a.file.resolve())
    elif a.command=="build":
        m=build(read(a.brief),a.folder.resolve() if not a.folder.is_symlink() else a.folder,
                a.ppm,[a.only] if a.only else STATES)
        print("Built",len(m["sha256"])+1,"files in",a.folder.resolve())
    else:
        p=verify(a.folder,a.quick)
        print("Verified",len(p["details"]),"details and",len(p["states"]),"weather states.")


if __name__=="__main__":
    try:
        cli=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None
        main(cli)
    except (ValueError,OSError,KeyError,IndexError,TypeError,AttributeError,OverflowError) as problem:
        print(f"create-weathering stopped: {problem}",file=sys.stderr)
        sys.exit(2)
