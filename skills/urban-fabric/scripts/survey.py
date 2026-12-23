"""Screen the Regia Quarters export for spatial evidence. Never edit a survey."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
import shapely as sh

from captures import check, save, sha


def survey(src, width=.9, gap=.12):
    check(.05<width<8 and 0<gap<5,"Use physical widths and gaps in metres")
    raw=src.read_bytes()
    d=json.loads(raw)
    lots=[lot for lot in d["lots"] if lot.get("levels")]
    streets=d["streets"]
    check(lots and streets and all("door" in h for h in lots), "Need a Regia Quarters survey")
    floors=sh.polygons([h["footprint"] for h in lots])
    roofs=sh.polygons([[a[:2] for a in h["eaves"]] for h in lots])
    lanes=np.array([sh.Polygon(r["footprint"][0],r["footprint"][1:]) for r in streets])
    check(all(sh.is_valid(p).all() for p in (floors,roofs,lanes)), "Invalid survey ring")
    named=lambda i:dict(block=lots[i]["block"],seed=lots[i]["seed"],model=lots[i]["model"],
                        zone=lots[i]["zone"],door=lots[i]["door"])
    visits=[]
    count=Counter()
    floor_index=sh.STRtree(floors)
    lane_index=sh.STRtree(lanes)

    def mark(tag,i,j=None,**data):
        item=dict(code=tag,subject=named(i),**data)
        if j is not None:
            item["other"]=named(j)
        visits.append(item)
        count[tag]+=1

    zbase=np.array([h["pose"][2] for h in lots])
    zeave=np.array([min(e[2] for e in h["eaves"]) for h in lots])
    zpeak=np.array([max(e[2] for e in h["ridge"]) for h in lots])
    for surfaces,lo,hi,name in ((floors,zbase,zeave,"wall"),(roofs,zeave,zpeak,"roof")):
        i,j=sh.STRtree(surfaces).query(surfaces,predicate="dwithin",distance=gap)
        good=(i<j)&(lo[i]<hi[j])&(lo[j]<hi[i])
        for a,b in zip(i[good],j[good]):
            area=surfaces[a].intersection(surfaces[b]).area
            distance=surfaces[a].distance(surfaces[b])
            mark(name+("-overlap" if area>.0001 else "-close"),a,b,area_m2=round(area,5),
                 gap_m=round(distance,5))
    i,j=lane_index.query(floors,predicate="intersects")
    for a,b in zip(i,j):
        area=floors[a].intersection(lanes[b]).area
        if area>.0001:
            mark("wall-on-lane",a,section=int(b),area_m2=round(area,5))
    ids=np.array([k for k,h in enumerate(lots) if h.get("access")],dtype=int)
    corridors=[]
    for i in ids:
        h=lots[i]
        route=h["access"]
        section=route["section"]
        path=np.array(route["path"],float)
        check(0<=section<len(streets) and np.isfinite(path).all(), "Bad access record")
        forward=np.array(h["facing"])-h["door"][:2]
        if (np.linalg.norm(path[0]-h["door"][:2])>.005 or
            not lanes[section].buffer(.002).covers(sh.Point(path[-1])) or
            streets[section]["street"]!=route["street"] or
            np.dot(forward,path[-1]-path[0])<=0):
            mark("entry-misses-lane",i,section=section)
        corridors.append(sh.LineString(path).buffer(width/2,cap_style="flat"))
    if corridors:
        i,j=floor_index.query(corridors,predicate="intersects")
        for a,b in zip(ids[i],j):
            if a!=b:
                mark("entry-width",a,b)
    # The clipped street paths cover only part of the published world.
    # Flag isolated sample ends for source tracing, never extrapolate a road.
    ends=[]
    for i,seg in enumerate(streets):
        for pth in seg["paths"]:
            for pt in (pth[0],pth[-1]):
                pos=sh.Point(pt[:2])
                found=lane_index.query(pos,predicate="dwithin",distance=max(.5,seg["width"]*.5))
                if not any(k!=i for k in found):
                    ends.append(dict(section=i,street=seg["street"],xy=list(pos.coords[0])))
    counts=dict(houses=len(lots),gardens=len(d["lots"])-len(lots),lane_sections=len(lanes),
                explicit_entries=len(ids),without_explicit_entry=len(lots)-len(ids),
                tips_needing_context=len(ends))
    return dict(schema=1,sha256=sha(raw),collision=d.get("collision"),counts=counts,
                parameters=dict(clear_path_width_m=width,proximity_m=gap),
                candidates=dict(count),visits=visits,unclassified_tips=ends,
                limits=["Envelope screen only. Confirm room, roof and terrain geometry in 3D.",
                        "Missing entry records do not prove an inaccessible house.",
                        "A clipped centreline may continue in another layer or end intentionally.",
                        "Resolve ownership and protected boundaries before writing a generator change."])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("quarters",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--width",type=float,default=.9)
    p.add_argument("--gap",type=float,default=.12)
    a=p.parse_args()
    try:
        report=survey(a.quarters,a.width,a.gap)
        save(a.output,report)
        print(report["counts"],report["candidates"])
    except (OSError,ValueError,KeyError,IndexError) as error:
        sys.exit(f"Stopped: {error}")
