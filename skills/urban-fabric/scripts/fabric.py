"""Stage reversible repairs, read paired F12s, or retest registered view regions."""
import argparse
from collections import Counter
import html
import json
import math
from pathlib import Path
import sys

from captures import check, manifest, save, sha, stamp


def reject_constant(name):
    raise ValueError("Invalid JSON number "+name)


def unique(items):
    result = {}
    for key,value in items:
        check(key not in result,"Duplicate key: "+key)
        result[key] = value
    return result


def read(path):
    raw=path.read_bytes()
    return json.loads(raw.decode("utf-8-sig"),object_pairs_hook=unique,
                      parse_constant=reject_constant),sha(raw)


def fresh(directory):
    check(not directory.exists() and not directory.is_symlink(),"Use a fresh output directory")
    check(not directory.resolve().is_relative_to(Path(__file__).resolve().parents[1]),
          "Use a working folder outside this skill")
    directory.mkdir(parents=True,exist_ok=False)


def review(plan,trial,rules,report):
    from streets import polygon
    esc=lambda s:html.escape(str(s),quote=True)
    xs,ys=[],[]
    for d in (plan,trial):
        for p in d["plots"]+d["roads"]+d["sites"]:
            for x,y in p["ring"]:
                xs.append(x)
                ys.append(-y)
    for t in rules.get("terminals",{}).values():
        xs.append(t["at"][0])
        ys.append(-t["at"][1])
    size=max(max(xs)-min(xs),max(ys)-min(ys),1.)
    pad=size*.07
    view=" ".join(map(str,[min(xs)-pad,min(ys)-pad,max(xs)-min(xs)+2*pad,max(ys)-min(ys)+2*pad]))
    def board(d,faults):
        trouble={name for f in faults for name in f["refs"]}
        marks=[]
        def shape(ring,cls,title):
            xy=" ".join(f"{x:.6g},{-y:.6g}" for x,y in ring)
            marks.append(f'<polygon class="{cls}" points="{xy}"><title>{esc(title)}</title></polygon>')
        def dot(xy,r,cls,title):
            marks.append(f'<circle cx="{xy[0]}" cy="{-xy[1]}" r="{r}" class="{cls}"><title>{esc(title)}</title></circle>')
        for r in d["roads"]:
            shape(r["ring"],"road",r["a"]+" → "+r["b"])
        for s in d["sites"]:
            shape(s["ring"],"site",s["name"])
        for p in d["plots"]:
            k=p["id"]
            amount=rules.get("eaves",{}).get(k,0)
            if amount:
                shape(polygon(p["ring"]).buffer(amount,join_style=2).exterior.coords,"roof",k+" · eaves")
            shape(p["ring"],"alert" if k in trouble else "house",k)
            dot(p["entrance"],max(.10,size*.005),"door",k+" · entrance")
        for k,t in rules.get("terminals",{}).items():
            dot(t["at"],size*.014,"target",k+" · "+t["kind"])
            dot(d["nodes"][k],size*.007,"alert" if k in trouble else "house",k)
        return f'<svg role="img" aria-label="Plan of {esc(d["name"])}" viewBox="{view}">{"".join(marks)}</svg>'
    def rows(cases):
        return "".join("<li>"+esc(x["code"].replace("-"," "))+" · "+esc(" / ".join(x["refs"]))+"</li>"
                       for x in cases) or "<li>All listed plan checks clear.</li>"
    actions=[]
    for x in report["changes"]:
        delta=(math.dist(x["old"],x["new"]) if "new" in x else math.hypot(*x["delta_m"][:2]))
        actions.append(f'<li>{esc(x["id"])} · {esc(x["kind"].replace("-"," "))} · {delta:.2f} m</li>')
    for record in report["clearances"]:
        pair=esc(" / ".join(record["plots"]))
        end=record["after"]
        gap=f'{end["wall_gap_m"]:.2f} m between walls'
        if "eave_gap_m" in end:
            gap+=f' · {end["eave_gap_m"]:.2f} m between eaves'
        actions.append(f'<li>{pair} · {gap}</li>')
    style="""body{margin:4vw auto;max-width:1140px;padding:0 18px;color:#173736;background:#f9f7f2;font:16px/1.5 system-ui}
    h1{font:normal clamp(32px,5vw,60px) Georgia;margin:.15em 0}h2{font:500 22px Georgia}article{display:grid;grid-template-columns:1fr 1fr;gap:18px}
    small{letter-spacing:.13em;font-weight:600}section{min-width:0;border-top:1px solid #bcc6be}svg{width:100%;background:#f3efe4;border-radius:7px}
    polygon,circle{stroke-width:1.3;vector-effect:non-scaling-stroke}.house{fill:#95b6a4;stroke:#176457}.alert{fill:#edb198;stroke:#a33625}
    .road{stroke:#c3bca7;fill:#d6cebb}.roof{fill:#79999440;stroke:#4d807e;stroke-dasharray:3 2}.door{fill:#173736;stroke:#fff}
    .target{fill:none;stroke:#176457}.site{fill:#fdfaf4;stroke:#838775;stroke-dasharray:4 3}ul{padding-left:20px}footer{border-top:1px solid #aaa;margin:1em 0;padding:1em 0}
    @media(max-width:640px){article{grid-template-columns:1fr}}"""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{esc(plan["name"])} · Repair trial</title><style>{style}</style>
    <small>URBAN FABRIC &nbsp; / &nbsp; PLAN CHECK &nbsp; / &nbsp; METRES</small><h1>{esc(plan["name"])}</h1>
    <p>North is up. Red marks issues. Dots mark doors and rings mark known destinations. Dashed outlines show eaves and reservations.</p>
    <article><section><h2>Before</h2>{board(plan,report["before"])}<ul>{rows(report["before"])}</ul></section>
    <section><h2>Staged copy</h2>{board(trial,report["after"])}<ul>{rows(report["after"])}</ul></section></article>
    <section><h2>Changes</h2><ul>{"".join(actions) or "<li>No permitted safe edit found.</li>"}</ul></section>
    <footer>Plan only. Confirm roof height, terrain, collision, neighbours and player views in the owning build.</footer></html>"""


def result(source,rules_path):
    from streets import solve
    plan,src=read(source)
    rules,params=read(rules_path) if rules_path else ({},None)
    trial,report=solve(plan,rules)
    report.update(schema=1,input_sha256=src,rules_sha256=params,plots=len(plan["plots"]),
                  roads=len(plan["roads"]),eaves_declared=len(rules.get("eaves",{})),
                  type_counts=dict(Counter(x["code"] for x in report["before"])),
                  not_checked=["Attachments and actual roof profiles","Terrain and game collision",
                               "Walking or frame timing in the game","History and intentional design"])
    page=review(plan,trial,rules,report).encode("utf8")
    encode=lambda d:(json.dumps(d,sort_keys=True,indent=2,allow_nan=False,ensure_ascii=False)+"\n").encode()
    return report,{"plan.json":encode(trial),"repairs.json":encode(report),"index.html":page}


def compare_frames(images,rect):
    import numpy as np
    from PIL import Image
    check(len(images)>=3,"Use arrival, intermediate and settled views")
    x,y,w,h=rect
    check(min(x,y)>=0 and min(w,h)>0,"Use positive region dimensions")
    rows=[]
    arrays=[]
    sizes=set()
    for p in images:
        with Image.open(p) as im:
            check(x+w<=im.width and y+h<=im.height,"Region outside image")
            sizes.add(im.size)
            arr=np.asarray(im.convert("RGB"),dtype=np.int16)[y:y+h,x:x+w].copy()
        rows.append(dict(frame=p.name,sha256=stamp(p)))
        arrays.append(arr)
    check(len(sizes)==1,"Mismatched viewport")
    for row,arr in zip(rows,arrays):
        delta=np.abs(arr-arrays[-1])
        row.update(mean_rgb_delta=round(float(delta.mean()),3),
                   fraction_over_32=round(float((delta.max(axis=-1)>32).mean()),6))
    return dict(region_xywh=rect,viewport=list(next(iter(sizes))),frames=rows,
                meaning="Pixel changes relative to last frame. Confirm camera, timing, moving objects, exposure and geometry separately.")


def run():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("init",help="Make an invented street with two faults").add_argument("folder",type=Path)
    for action in ("repair","verify"):
        w=sub.add_parser(action)
        w.add_argument("plan",type=Path)
        w.add_argument("folder",type=Path)
        w.add_argument("--rules",type=Path)
        w.add_argument("--require-clear",action="store_true")
    q=sub.add_parser("photos")
    q.add_argument("output",type=Path)
    q.add_argument("frames",type=Path,nargs="+")
    t=sub.add_parser("frames")
    t.add_argument("output",type=Path)
    t.add_argument("frames",type=Path,nargs="+")
    t.add_argument("--xywh",type=int,nargs=4,required=True)
    a=p.parse_args()
    if a.action=="photos":
        save(a.output,manifest(a.frames))
        print(a.output)
    elif a.action=="frames":
        save(a.output,compare_frames(a.frames,a.xywh))
        print(a.output)
    elif a.action=="init":
        from streets import example
        plan,rules=example()
        fresh(a.folder)
        save(a.folder/"plan.json",plan)
        save(a.folder/"rules.json",rules)
        print(a.folder)
    else:
        report,files=result(a.plan,a.rules)
        if a.action=="repair":
            fresh(a.folder)
            for filename,content in files.items():
                with (a.folder/filename).open("xb") as f:
                    f.write(content)
        else:
            check(not a.folder.is_symlink() and {p.name for p in a.folder.iterdir()}==set(files),
                  "Unexpected folder contents")
            for name,content in files.items():
                file=a.folder/name
                check(not file.is_symlink() and file.read_bytes()==content,
                      "Candidate differs from replay: "+name)
        print(f"{len(report['changes'])} staged changes / {len(report['after'])} unresolved / {report['outcome']}")
        print(a.folder/"index.html")
        if a.require_clear and report["after"]:
            sys.exit(2)


if __name__=="__main__":
    try:
        run()
    except (ValueError,KeyError,OSError,IndexError,ImportError,TypeError) as e:
        sys.exit(f"Stopped: {e}")
