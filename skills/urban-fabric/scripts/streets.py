"""Measured checks and bounded repairs for create-city plans, in metres."""
from collections import defaultdict
from copy import deepcopy
import math

import shapely as sh
from shapely.ops import nearest_points

from captures import check

EPS=.002
ENDS={"gate","court","alley","steps","door","quay","yard","square",
      "continuation","turnaround","garden","service","landing","barrier"}


def number(x,lo=-1.e6,hi=1.e6):
    check(type(x) in (float,int) and math.isfinite(x) and lo<=x<=hi,"Invalid distance, grade or angle")
    return x


def point(v,size=2):
    check(isinstance(v,(tuple,list)) and len(v)==size,"Malformed coordinate")
    return [number(x) for x in v]


def polygon(ring):
    poly=sh.Polygon([point(p) for p in ring])
    check(poly.is_valid and poly.area>EPS,"Invalid footprint")
    return poly


def ground(d,at):
    a,b,c=d["grade"]
    return a+b*at[0]+c*at[1]


def road_ring(a,b,width):
    L=math.dist(a,b)
    check(L>EPS,"Zero-length street")
    x,y=(a[1]-b[1])*width/(2*L),(b[0]-a[0])*width/(2*L)
    return [[round(c+s*x,6),round(d+s*y,6)] for (c,d),s in ((a,-1),(b,-1),(b,1),(a,1))]


def pairs(rules):
    return {frozenset(g) for g in rules.get("party_walls",[])}


def close_pairs(shapes,distance):
    names=list(shapes)
    if not names:
        return []
    items=list(shapes.values())
    a,b=sh.STRtree(items).query(items,predicate="dwithin",distance=distance)
    return [(names[i],names[j]) for i,j in sorted(zip(a,b)) if i<j]


def nearby(shapes):
    names=list(shapes)
    tree=sh.STRtree(list(shapes.values()))
    return lambda area:((names[i],shapes[names[i]]) for i in sorted(tree.query(area)))


def key(r):
    return frozenset((r["a"],r["b"]))


def dimensions(d,rules):
    check(d.get("version")==1 and d.get("axes")=="X east, Y north, Z up, metres",
          "Supply a create-city plan in east/north metres")
    check(set(rules)<=set("terminals movable party_walls eaves gap_m roof_gap_m path_m max_step_m max_slope max_entry_m layers".split()),
          "Unknown repair rule")
    point(d["grade"],3)
    nodes=d["nodes"]
    for name,v in nodes.items():
        check(isinstance(name,str) and name.strip(),"Use named nodes")
        point(v)
    roads={key(r):r for r in d["roads"]}
    check(roads and len(roads)==len(d["roads"]),"Empty or duplicate road")
    for edge,r in roads.items():
        check(len(edge)==2 and edge<=nodes.keys(),"Invalid road endpoints")
        number(r["width"],.01,500)
        ideal=road_ring(nodes[r["a"]],nodes[r["b"]],r["width"])
        check(polygon(r["ring"]).hausdorff_distance(polygon(ideal))<=EPS,
              "Road outline and axis disagree. Reconcile the survey first.")
    plots={p["id"]:p for p in d["plots"]}
    check(len(plots)==len(d["plots"]),"Duplicate plot ID")
    for ident,p in plots.items():
        check(isinstance(ident,str) and ident.strip(),"Missing plot ID")
        polygon(p["ring"])
        number(p["outward_deg"])
        point(p["entrance"],3)
        check(len(p["street"])==2 and frozenset(p["street"]) in roads,"Unknown frontage")
        number(p["base_z"])
    check(len({s["name"] for s in d["sites"]})==len(d["sites"]),"Duplicate site name")
    for s in d["sites"]:
        polygon(s["ring"])
        check(s["kind"] in ("reserve","water","landmark","square"),"Unknown reservation kind")
    for k in ("eaves","movable"):
        check(rules.get(k,{}).keys()<=plots.keys(),"Unknown plot rule")
    for v in rules.get("eaves",{}).values():
        number(v,0,10)
    for ident,rule in rules.get("movable",{}).items():
        check(set(rule)=={"max_m","parcel"},"A legal parcel and maximum shift are required")
        number(rule["max_m"],.01,10)
        polygon(rule["parcel"])
        check(not set(plots[ident]).intersection({"children","actors","attachments","locked","protected"}),
              "Move compound or protected plots through their owning generator")
    for pair in rules.get("party_walls",[]):
        check(len(pair)==len(set(pair))==2 and set(pair)<=plots.keys(),"Unknown party wall")
    for ident,x in rules.get("terminals",{}).items():
        check(ident in nodes and x["kind"] in ENDS and isinstance(x["evidence"],str) and x["evidence"].strip(),
              "Name each verified terminal and its evidence")
        point(x["at"])
        number(x.get("snap_m",0),0,5)
        number(x.get("tolerance_m",.05),.001,5)
        check(set(x)<=set("at kind evidence snap_m tolerance_m".split()),"Unknown terminal setting")
    layers=rules.get("layers",{})
    check(layers.keys()<=nodes.keys(),"Unknown layer node")
    for name,h in layers.items():
        check(type(h) is int, "Layer numbers must be integers")
    for a,b in roads:
        check(layers.get(a,0)==layers.get(b,0),"Confirm ramps separately. This tool handles planar decks.")
    return roads,plots


def audit(d,rules):
    roads,plots=dimensions(d,rules)
    nodes=d["nodes"]
    layers=rules.get("layers",{})
    gap=number(rules.get("gap_m",.15),0,10)
    air=number(rules.get("roof_gap_m",0),0,10)
    path=number(rules.get("path_m",.9),.1,10)
    step=number(rules.get("max_step_m",.20),0,2)
    slope=number(rules.get("max_slope",.14),0,1)
    reach=number(rules.get("max_entry_m",8.),.01,1000)
    term=rules.get("terminals",{})
    issues={}
    def issue(code,*ids):
        token=(code,*sorted(map(str,ids)))
        issues[token]=dict(code=code,refs=list(map(str,ids)))
    adjacency=defaultdict(set)
    edges={}
    surfaces={}
    def layer(edge):
        return layers.get(next(iter(edge)),0)
    def label(edge):
        return " / ".join(sorted(edge))
    for edge,r in roads.items():
        a,b=r["a"],r["b"]
        adjacency[a].add(b)
        adjacency[b].add(a)
        edges[edge]=sh.LineString([nodes[a],nodes[b]])
        surfaces[edge]=polygon(r["ring"])
        if r["width"]+EPS<path:
            issue("narrow-road",label(edge))
        if abs(ground(d,nodes[a])-ground(d,nodes[b]))>slope*edges[edge].length+EPS:
            issue("grade",label(edge))
    remaining=set(nodes)
    components=[]
    while remaining:
        frontier=[min(remaining)]
        connected=set()
        while frontier:
            a=frontier.pop()
            if a in connected:
                continue
            connected.add(a)
            frontier.extend(adjacency[a]-connected)
        components.append(sorted(connected))
        remaining-=connected
    seen=set()
    for group in components:
        level=layers.get(group[0],0)
        if level in seen:
            issue("disconnected",*group)
        seen.add(level)
    for a in nodes:
        if not adjacency[a]:
            issue("isolated-node",a)
        if len(adjacency[a])==1:
            if a not in term:
                issue("unknown-end",a)
            elif math.dist(term[a]["at"],nodes[a])>term[a].get("tolerance_m",.05):
                issue("missed-end",a)
    for a,b in close_pairs(edges,EPS):
        if layer(a)!=layer(b):
            continue
        overlap=edges[a].intersection(edges[b])
        if overlap.length>EPS or (not (a&b) and edges[a].distance(edges[b])<=EPS):
            issue("unjoined-crossing",label(a),label(b))
    for a,b in zip(d.get("walk",{}).get("nodes",[]),d.get("walk",{}).get("nodes",[])[1:]):
        if frozenset((a,b)) not in roads:
            issue("broken-walk",a,b)
    sites={s["name"]:polygon(s["ring"]) for s in d["sites"] if s["kind"]!="square"}
    blocked=nearby(sites)
    lanes=nearby(surfaces)
    for name,site in sites.items():
        for e,s in lanes(site):
            if layer(e)==0 and s.intersection(site).area>.0001:
                issue("protected-road",name,label(e))
    walls={k:polygon(p["ring"]) for k,p in plots.items()}
    roofs={k:v.buffer(rules.get("eaves",{}).get(k,0),join_style=2) for k,v in walls.items()}
    party=pairs(rules)
    buildings=nearby(walls)
    deck=lambda k:layer(frozenset(plots[k]["street"]))
    roof_zones=rules.get("eaves",{})
    for a,b in close_pairs(roofs,max(EPS,gap,air)):
        if deck(a)!=deck(b):
            continue
        u,v=walls[a],walls[b]
        if u.intersection(v).area>.0001:
            issue("wall-overlap",a,b)
        elif frozenset((a,b)) in party:
            if u.boundary.intersection(v.boundary).length<.25:
                issue("missing-party-wall",a,b)
        elif u.distance(v)<max(EPS,gap-EPS):
            issue("wall-contact",a,b)
        if roofs[a].intersection(roofs[b]).area>.0001 and (a in roof_zones or b in roof_zones):
            issue("roof-overlap",a,b)
        elif a in roof_zones and b in roof_zones and frozenset((a,b)) not in party and roofs[a].distance(roofs[b])<air-EPS:
            issue("roof-clearance",a,b)
    for k,p in plots.items():
        for name,site in blocked(roofs[k]):
            if deck(k)==0 and roofs[k].intersection(site).area>.0001:
                issue("protected-plot",k,name)
        for e,surface in lanes(walls[k]):
            if layer(e)==deck(k) and walls[k].intersection(surface).area>.0001:
                issue("wall-on-lane",k,label(e))
        door=sh.Point(p["entrance"][:2])
        if walls[k].boundary.distance(door)>EPS:
            issue("detached-door",k)
        if abs(p["entrance"][2]-ground(d,p["entrance"]))>step+EPS:
            issue("threshold-height",k)
        e=frozenset(p["street"])
        hit=nearest_points(door,surfaces[e])[1]
        dist=door.distance(hit)
        if dist>reach+EPS:
            issue("no-approach",k)
        if dist<=EPS:
            hit=nearest_points(door,edges[e])[1]
            dist=door.distance(hit)
        if dist<=EPS:
            issue("no-approach",k)
            continue
        rad=math.radians(p["outward_deg"])
        aim=math.cos(rad)*(hit.x-door.x)+math.sin(rad)*(hit.y-door.y)
        if aim<.5*dist:
            issue("backward-door",k)
        if abs(ground(d,hit.coords[0])-ground(d,door.coords[0]))>dist*slope+EPS:
            issue("entry-grade",k)
        corridor=sh.LineString([door,hit]).buffer(path/2,cap_style=2)
        for other,shape in buildings(corridor):
            if deck(other)==deck(k) and shape.intersection(corridor).area>.0001:
                issue("blocked-door",k,other)
        for name,site in blocked(corridor):
            if deck(k)==0 and site.intersection(corridor).area>.0001:
                issue("protected-entry",k,name)
    return [issues[k] for k in sorted(issues)]


def translate(plan, ident, distance):
    p=next(it for it in plan["plots"] if it["id"]==ident)
    a,b=(plan["nodes"][k] for k in p["street"])
    dx,dy=[(q-p0)*distance/math.dist(a,b) for p0,q in zip(a,b)]
    dz=plan["grade"][1]*dx+plan["grade"][2]*dy
    def moved(pt):
        return [round(x+t,6) for x,t in zip(pt,(dx,dy,dz))]
    p["ring"]=[moved(q) for q in p["ring"]]
    p["entrance"]=moved(p["entrance"])
    p["base_z"]=round(p["base_z"]+dz,6)
    return p,[round(v,6) for v in (dx,dy,dz)]


def solve(plan,rules):
    """Commit a trial only when a full rescan strictly removes failures."""
    current=deepcopy(plan)
    before=audit(current,rules)
    active=before
    changes=[]
    ids=lambda items:{(r["code"],*r["refs"]) for r in items}

    def attempt(trial, change, required):
        nonlocal current,active
        found=audit(trial,rules)
        if not ids(found)<ids(active) or required(found):
            return False
        change["cleared"]=[list(row) for row in sorted(ids(active)-ids(found))]
        changes.append(change)
        current,active=trial,found
        return True

    # Preserve all existing walk samples. Route changes require re-authoring
    # and replay of those cameras in the parent city generator.
    fixed=set(plan.get("walk",{}).get("nodes",[]))
    for name,rule in sorted(rules.get("terminals",{}).items()):
        if ("missed-end",name) not in ids(active) or name in fixed:
            continue
        node=current["nodes"][name]
        goal=rule["at"]
        adjacent=next(r for r in current["roads"] if name in key(r))
        other=current["nodes"][next(v for v in key(adjacent) if v!=name)]
        if math.dist(node,goal)>rule.get("snap_m",0) or math.dist(other,goal)<EPS:
            continue
        if abs(sh.LineString([node,other]).length+math.dist(node,goal)-math.dist(other,goal))>EPS:
            continue
        trial=deepcopy(current)
        trial["nodes"][name]=list(goal)
        for r in trial["roads"]:
            if name in key(r):
                r["ring"]=road_ring(trial["nodes"][r["a"]],trial["nodes"][r["b"]],r["width"])
        attempt(trial,dict(kind="extend-to-survey",id=name,old=node,new=goal,evidence=rule["evidence"]),
                lambda new:("missed-end",name) in ids(new))
    # Revisit earlier plots once their neighbours have shifted. Each accepted
    # move eliminates all issues concerning that plot, never more than once.
    moved=set()
    while True:
        was=len(changes)
        for ident,permission in sorted(rules.get("movable",{}).items()):
            if ident in moved or not any(ident in x["refs"] for x in active):
                continue
            if any(ident in pair for pair in pairs(rules)):
                continue
            parcel=polygon(permission["parcel"]).buffer(EPS)
            limit=permission["max_m"]
            for i in range(1,math.ceil(limit/.05)+1):
                success=False
                for s in (1,-1):
                    trial=deepcopy(current)
                    p,delta=translate(trial,ident,s*min(limit,i*.05))
                    shape=polygon(p["ring"]).buffer(rules.get("eaves",{}).get(ident,0),join_style=2)
                    if not parcel.covers(shape):
                        continue
                    action=dict(kind="slide-in-parcel",id=ident,delta_m=delta)
                    if attempt(trial,action,lambda rows:any(ident in x["refs"] for x in rows)):
                        moved.add(ident)
                        success=True
                        break
                if success:
                    break
        if len(changes)==was:
            break
    measurements=[]
    eaves=rules.get("eaves",{})
    frozen={p["id"]:p for p in plan["plots"]}
    updated={p["id"]:p for p in current["plots"]}
    for a,b in sorted({tuple(sorted((k,x))) for k in moved for x in frozen if k!=x}):
        if rules.get("layers",{}).get(frozen[a]["street"][0],0)!=rules.get("layers",{}).get(frozen[b]["street"][0],0):
            continue
        item=dict(plots=[a,b])
        for state,source in (("before",frozen),("after",updated)):
            u,v=polygon(source[a]["ring"]),polygon(source[b]["ring"])
            info=dict(wall_gap_m=round(u.distance(v),4),overlap_m2=round(u.intersection(v).area,4))
            if a in eaves and b in eaves:
                eu,ev=u.buffer(eaves[a],join_style=2),v.buffer(eaves[b],join_style=2)
                info.update(eave_gap_m=round(eu.distance(ev),4),roof_overlap_m2=round(eu.intersection(ev).area,4))
            item[state]=info
        if min(item[state]["wall_gap_m"] for state in ("before","after"))<=max(2.,eaves.get(a,0)+eaves.get(b,0)+.5):
            measurements.append(item)
    return current,dict(before=before,changes=changes,after=active,clearances=measurements,
                        outcome="needs review" if active else "plan checks clear")


def example():
    """Invented metres. Two genuine faults and one permitted party wall."""
    nodes={"Gate":[0,0],"Turn":[16,0],"Court":[32,0],"Quay":[16,-10.35]}
    roads=[dict(a=a,b=b,width=w,district="Kilns",ring=road_ring(nodes[a],nodes[b],w))
           for a,b,w in (("Gate","Turn",4),("Turn","Court",4),("Turn","Quay",3))]
    def house(k,x,w,front):
        return dict(id=k,street=[roads[front]["a"],roads[front]["b"]],side="L",
                    ring=[[x,2.8],[x+w,2.8],[x+w,8.3],[x,8.3]],entrance=[x+w/2,2.8,.03],
                    base_z=0.,outward_deg=-90,depth=5.5,width=w,district="Kilns",roof="gable",
                    floors=2,use="shop")
    sites=[dict(name="Cistern",kind="reserve",ring=[[19,-10],[24,-10],[24,-4],[19,-4]])]
    plan=dict(name="Potters' lane",axes="X east, Y north, Z up, metres",version=1,
              nodes=nodes,roads=roads,plots=[house("Kiln",1,6,0),house("Shed",6.65,6,0),
              house("Oil",18,5,1),house("Wine",23,5,1)],sites=sites,grade=[0,0,0],
              walk=dict(nodes=["Gate","Turn","Court"],stops=[]))
    rules=dict(terminals={
        "Gate":dict(kind="gate",at=[0,0],evidence="West threshold, sample drawing"),
        "Court":dict(kind="court",at=[32,0],evidence="Courtyard entry, sample drawing"),
        "Quay":dict(kind="quay",at=[16,-11],snap_m=.7,evidence="Stone landing, sample drawing")},
        movable={"Shed":dict(max_m=1.4,parcel=[[6,2.4],[15,2.4],[15,9],[6,9]])},
        party_walls=[["Oil","Wine"]],eaves={"Kiln":.24,"Shed":.24},
        gap_m=.2,roof_gap_m=.18,path_m=.9,max_step_m=.18,max_slope=.12)
    return plan,rules
