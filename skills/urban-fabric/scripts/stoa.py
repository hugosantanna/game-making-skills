"""Stage measured common bearings for the four straight civic stoa runs."""
import argparse
import difflib
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh

from captures import check, save, sha
from regia import load, export, contents, get_source

PINS = {
    "arcades": "a0a5794a6903eeb71d82ed0168e79304fcf5afd76339a85a6206e7c693268698",
    "forum": "a56b8a23e6f45aa90609e35fa73eecdf71777d9331813405d1227ac3e4c1a3ab"
}
PATH = "Constantinople1150/District/Tools/arcades.py"
ORDER = {f"Stoa_{i}": 22 if i%2==0 else 14 for i in range(4)}
SPRING = 5.473
TOP = SPRING + .048*1.843*.331
HALF = 4.75/2


def modify(src):
    s=src.decode("utf8")
    check(sha(src)==PINS["arcades"], "Unknown arcade revision")
    start=s.index("def long_arcade(")
    run=s.index("    for j in range(n):\n        x=(j+.5)*bay-edge",start)
    first=s.index("            p.spandrel('OldBrick',x,0,spring,bay*.5,.765",run)
    end=s.index("            p.box('MarbleCut'",first)
    indented="".join("    "+line for line in s[first:end].splitlines(True))
    helper=(Path(__file__).parent/"arcade_course.py").read_text(encoding="utf8")
    helper=helper[helper.index("def _civic_ring"):]
    schedule="""    # The four measured civic runs have equal springing heights and
    # the same capital dimensions. Mixed and end supports need their own fit.
    joined=(arches and posts is None and (bay,height,r)==(4.75,5.473,.331)
            and body=='CivicPale' and other=='CivicGreen' and back=='RedBrick'
            and n in (14,22))
"""
    use="""            if joined:
                if not j:_civic_ring(p,n,bay,height,r,peak)
                for sign in (-1,1):_civic_stones(p,j,n,bay,height,r,sign)
            else:
"""
    result=s[:start]+helper+"\n\n"+s[start:run]+schedule+s[run:first]+use+indented+s[end:]
    compile(result,"arcades.py","exec")
    return result


def sources(district):
    files=get_source(district, {"mesh_record","stonework","mason","transfer","finishes",
                               "goods","openings","quarters_palette","house"})
    for k,digest in PINS.items():
        src=(district/"Tools"/(k+".py")).read_bytes().replace(b"\r\n",b"\n")
        check(sha(src)==digest, f"Check {k}.py before porting an arcade change")
        files[k]=src
    return files


def run_inputs(district):
    files=sources(district)
    world=load(district/"Art/Scene/world.json")
    src=files["arcades"]
    original,baseline=export(files,world["materials"],"export_stoa.py")
    for k in ORDER:
        raw=district/"Checks/Joins/Raw"/(k+".regia")
        prior=load(raw.with_suffix(".json"))
        check(raw.read_bytes()==baseline[k] and prior["raw"]==original["meshes"][k]["hash"],
              "Regenerated run differs from pre-cleanup source: "+k)
        check(prior["output"]==sha((district/"Art/Scene"/(k+".regia")).read_bytes()),
              "Join operation is stale: "+k)
        proxy=k+"_Body"
        check((district/"Art/Scene"/(proxy+".regia")).read_bytes()==baseline[proxy],
              "Collision mismatch in baseline")
    update=modify(src)
    after,new=export(dict(files,arcades=update.encode()),world["materials"],"export_stoa.py")
    check(original["actors"]==after["actors"] and original["lights"]==after["lights"],
          "Actors or lights changed")
    check(set(original["meshes"])==set(after["meshes"])==set(new)==set(baseline),
          "Unexpected dependent set")
    for k in ORDER:
        check(new[k+"_Body"]==baseline[k+"_Body"],"Collision changed: "+k)
    patch="".join(difflib.unified_diff(src.decode().splitlines(True),update.splitlines(True),
                                       "a/"+PATH,"b/"+PATH))
    return original,baseline,after,new,update,patch,world


def coordinates(i,j):
    n=list(ORDER.values())[i]
    x=(j-.5*n)*4.75
    y=-33.25 if i%2==0 else -52.25
    c,s=round(math.cos(i*math.pi*.5)),round(math.sin(i*math.pi*.5))
    return [-40.+c*x-s*y,108.+s*x+c*y,-.31]


def faces(records, sign):
    panels=[r for r in records if r[0] in ("Limestone","RedBrick") and r[1]*sign>0]
    polys=np.array([sh.Polygon(r[3]) for r in panels])
    check(len(polys) and sh.is_valid(polys).all() and sh.area(polys).min()>1.e-5,
          "Missing, folded or sliver stone profile")
    i,j=sh.STRtree(polys).query(polys,predicate="intersects")
    mask=i<j
    overlaps=sh.intersection(polys[i[mask]],polys[j[mask]])
    overlaps=overlaps[sh.area(overlaps)>1.e-8]
    return panels,polys,overlaps


def inspect(run,old,new,world):
    n=ORDER[run]
    i=list(ORDER).index(run)
    result=[]
    bed=[r for r in new if r[0]=="Mortar"]
    core=[r for r in new if r[0]=="OldBrick"]
    check(len(bed)==2 and len(core)==1, "Expect one through core and two bedding faces")
    check(all(sh.Polygon(r[3]).is_valid for r in bed+core), "Crossed core")
    for sign in (-1,1):
        a,polys,hits=faces(old,sign)
        b,repaired,more=faces(new,sign)
        check(not len(more), "Stone overlap remains")
        check(len(a)==25*n, "Incomplete original ring")
        layer=next(r for r in bed if sign*r[1]>0)
        check(abs(core[0][2]*.5-(abs(layer[1])-layer[2]*.5))<1.e-6 and all(
            abs(abs(r[1])-r[2]*.5-(abs(layer[1])+layer[2]*.5))<1.e-6 for r in b),
            "Gap or interpenetration at the bedding plane")
        for j in range(1,n):
            x=(j-.5*n)*4.75
            point=coordinates(i,j)
            actors=[row for row in world["actors"] if row[0] in ("CivicPale","CivicGreen")
                    and math.dist(point,row[1:4])<.001]
            check(len(actors)==1, "Missing or doubled support")
            post=actors[0]
            check(abs(world["meshes"][post[0]]["bbox"][1][2]-TOP)<.0001 and
                  post[5:8]==[1.,1.,1.], "Unmeasured capital")
            crop=sh.box(x-.5,SPRING-.02,x+.5,SPRING+1.4)
            area=float(sh.area(sh.intersection(hits,crop)).sum())
            check(area>.1, "Original clash did not reproduce")
            p=sh.Point(x,TOP+.045)
            check(sh.contains(repaired,p).sum()==1 and sh.contains(sh.Polygon(layer[3]),p),
                  "Starter missing at bearing")
            check(sh.contains(sh.Polygon(core[0][3]),p), "Bearing missing behind face")
            width=sh.Polygon(core[0][3]).intersection(sh.LineString(
                [(x-.5,TOP+.0001),(x+.5,TOP+.0001)])).length
            check(.33<width<.43,"Implausible bearing width")
            # Sweep both faces at the springing. Each bed break is backed
            # by one mortar layer. No second skin obscures a crossing.
            probes=sh.points(np.full(200,x),np.linspace(TOP+.001,SPRING+.93,200))
            counts=sh.STRtree(repaired).query(probes,predicate="within")[0]
            check(len(counts)==len(np.unique(counts)) and len(counts)>171 and
                  sh.contains(sh.Polygon(layer[3]),probes).all(),"Bad centre-line course or gap")
            result.append(dict(support=j,side=sign,base_m=point,capital=post[0],
                               before_overlap_m2=round(area,6),after_overlap_m2=0.,
                               bearing_mm=round(width*1000,3),face_samples=len(counts)))
    return result


def stage(district,dest):
    check(not dest.exists() and not dest.is_symlink(),"Use a new repair folder")
    check(not any(dest.resolve().is_relative_to(p.resolve()) for p in
                  (district, Path(__file__).parents[1])), "Use an external folder")
    old,baseline,new,data,update,patch,world=run_inputs(district)
    groups={k:inspect(k,old["sections"][k],new["sections"][k],world) for k in ORDER}
    total=lambda rows:sum(rows["meshes"][k]["triangles"] for k in ORDER)
    check(total(new)<1.03*total(old),"Triangle budget exceeded")
    report=dict(stage="generator trial before district cleanup",runs=groups,
                before_triangles=total(old),after_triangles=total(new),
                arcade_source=PINS["arcades"],arcade_candidate=sha(update.encode()),
                input_sha256={k:sha(v) for k,v in baseline.items()},
                candidate_sha256={k:sha(v) for k,v in data.items()},
                collision_unchanged=True,game_changed=False,
                unverified=["Exact column in screenshot","Four perpendicular returns",
                            "Other orders","Whole-district cleanup, cook and player views"])
    dest.mkdir(parents=True)
    (dest/"arcades.py").write_bytes(update.encode())
    (dest/"arcades.patch").write_bytes(patch.encode())
    (dest/"Scene").mkdir()
    for k in ORDER:
        (dest/"Scene"/(k+".regia")).write_bytes(data[k])
    save(dest/"report.json",report)
    save(dest/"export.json",dict(meshes=new["meshes"],actors=new["actors"]))
    save(dest/"profiles.json",dict(before=old["sections"]["Stoa_0"],after=new["sections"]["Stoa_0"]))
    save(dest/"files.json",contents(dest))
    return report


def main():
    import tempfile
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("action",choices=("repair","verify"))
    a.add_argument("district",type=Path)
    a.add_argument("folder",type=Path)
    args=a.parse_args()
    if args.action=="repair":
        report=stage(args.district,args.folder)
    else:
        with tempfile.TemporaryDirectory(prefix="uf-order-") as d:
            ref=Path(d)/"check"
            report=stage(args.district,ref)
            check(not any(p.is_symlink() for p in args.folder.rglob("*")) and
                  contents(args.folder)==load(args.folder/"files.json")==contents(ref),
                  "Stale or changed repair")
    print(f"{sum(map(len,report['runs'].values()))//2} straight joins, both sides. "
          f"{report['before_triangles']} to {report['after_triangles']} triangles. No game changes.")


if __name__=="__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError) as err:
        sys.exit(f"Stopped: {err}")
