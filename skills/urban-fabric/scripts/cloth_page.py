"""Make a portable comparison from matching isolated Blender studies and optional F12s."""
import argparse
from base64 import b64encode
import json
from pathlib import Path
import re
import struct
import sys

from captures import check, manifest, stamp


def png(path,size):
    raw=path.read_bytes()
    check(raw[:8]==b"\x89PNG\r\n\x1a\n" and list(struct.unpack(">II",raw[16:24]))==size,
          "Unexpected image dimensions in "+path.name)
    return "data:image/png;base64,"+b64encode(raw).decode("ascii")


def study(trial, renders, photos, labels):
    load=lambda p:json.loads(p.read_bytes())
    run=load(trial/"report.json")
    b=load(renders/"report.json")
    check(b["inputs_unchanged"] and b["same_placement"] and b["blender_meshes_equal_exported_files"],
          "Inspect the Blender import first")
    check(b["input_sha256"]["candidate export"]==stamp(trial/"export.json") and
          b["input_sha256"]["cameras"]==stamp(trial/"cameras.json"), "Wrong Blender input")
    for k,v in run["bays"].items():
        check(re.fullmatch("Suncloth[0-9]{2}",k) and not v["after"]["errors"],"Unresolved bay")
        check(v["candidate_sha256"]==stamp(trial/"Scene"/(k+".regia"))==
              b["imports"]["after"][k]["sha256"] and
              v["input_sha256"]==b["imports"]["before"][k]["sha256"],"Mesh changed: "+k)
        check(b["imports"]["after"][k]["normals_against_winding"]==0 and
              b["imports"]["after"][k]["zero_area_triangles"]==0,"Inspect cloth normals in "+k)
    poses=load(trial/"cameras.json")
    check(poses==run["shots"],"Invalid camera report")
    if photos:
        check(manifest(photos)==poses,"Supply the paired F12s in camera order")
    out=[]
    order=list(b["views"])
    if labels:
        check(len(labels)==len(order),"Supply one label per view")
    for i,name in enumerate(order):
        check(re.fullmatch("[A-Za-z0-9_-]+",name),"Unsafe view name")
        row=b["views"][name]
        title=labels[i] if labels else name.replace("_"," ").capitalize()
        panel=dict(title=title,size=row["size"])
        for state in ("before","after"):
            panel[state]=png(renders/"renders"/f"{name}_{state}.png",row["size"])
        if row.get("photo"):
            idx=next(j for j,v in enumerate(poses) if v["stem"]==row["photo"])
            reg=poses[idx]
            check(row["eye_m"]==reg["eye_m"] and row["hfov"]==reg["fov"] and
                  row["size"]==reg["viewport"] and all(row[k]==reg[k] for k in ("pitch","yaw","roll")),
                  "View does not match F12")
            if photos:
                panel["photo"]=png(photos[idx].with_suffix(".png"),row["size"])
        out.append(panel)
    check(out,"No views")
    return dict(panels=out,bays=len(run["bays"]),tests=len(run["bays"])*run["samples_per_bay"])


def main():
    args=argparse.ArgumentParser(description=__doc__)
    for name in ("trial","study","output"):
        args.add_argument(name,type=Path)
    args.add_argument("--photo",action="append",type=Path,default=[])
    args.add_argument("--label",action="append",default=[])
    a=args.parse_args()
    data=study(a.trial,a.study,a.photo,a.label)
    template=Path(__file__).with_name("comparison.html.in").read_text(encoding="utf8")
    payload=json.dumps(data,ensure_ascii=True,separators=(",",":")).replace("<",r"\u003c")
    with a.output.open("x",encoding="utf8",newline="\n") as page:
        page.write(template.replace("__PAYLOAD__",payload))
    print(a.output,a.output.stat().st_size,"bytes")


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,KeyError,StopIteration) as err:
        sys.exit(f"Stopped: {err}")
