"""Measure work areas on a single street in local metres."""
import hashlib
import math
import random
import re

# Width runs along the frontage. Depth runs from the facade towards the road.
SIZES = {
    "person": (.62,.62,1.7), "cart": (2.5,1.32,1.35), "table": (1.7,.8,.85),
    "crate": (.75,.65,.69), "basket": (.57,.57,.45), "jar": (.49,.49,.75),
    "cloth": (1.25,.6,.54), "bench": (1.6,.57,.49), "lamp": (.4,.4,2.3),
    "sacks": (1.2,.7,.62), "barrel": (.75,.75,.97), "anvil": (.85,.48,.82)}
HOURS = ("delivery","market","night")
PEOPLE = ("#385C61","#8D4431","#7B722E","#A26838","#494667","#A48A66","#455844","#8A5D6A")


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def finite(n):
    return type(n) in (int,float) and abs(n) < 100000


def text(s):
    return isinstance(s,str) and s.strip() and s.isprintable() and len(s) <= 240


def starter(name, seed):
    def stall(key, side, span, door, trade, goods, color, job, sound, wear, night):
        return dict(id=key, side=side, span=span, door=door, trade=trade, goods=goods,
                    color=color, job=job, sound=sound, wear=wear, night=night)

    return dict(version=1, name=name, seed=seed, length_m=68, width_m=10, clear_m=4,
                story="Ferry cargo arrives at first light. The dye yard and its neighbours sell at noon. The cook stays open after dusk.",
                origin_m=[0,0,0], heading_deg=0, crossings=[[19,23],[45,51]],
                quiet=[[33,39]], door_width_m=1.8,
                shops=[
                    stall("kiln","left",[2,17],8,"potter",["jar","basket","crate"],"#B55B39",
                          "Inspect the last firing","Glazed rims touch","Pale clay and a few sherds under the jars","shut"),
                    stall("dye","right",[6,18],13,"dyer",["cloth","barrel","basket"],"#38657B",
                          "Unroll the cloth","A wooden reel clicks","A dark drip line below the drying cloth","lamp"),
                    stall("forge","left",[24,32],28,"smith",["anvil","crate","barrel"],"#495458",
                          "Straighten a hinge","Three hammer strikes then a pause","A fan of scale beside the anvil","shut"),
                    stall("inn","right",[24,32],30,"cook",["sacks","jar","basket"],"#A35F32",
                          "Portion hot stew","Bowls and a ladle","Grease at the counter and ash near the hearth","open"),
                    stall("grain","left",[52,66],58,"grain seller",["sacks","barrel","crate"],"#A58746",
                          "Weigh grain for the ferry","Seeds rattle in a scoop","Grain gathers along the threshold","lamp")])


def validate(d):
    need(type(d["version"]) is int and d["version"]==1 and type(d["seed"]) is int and text(d["name"]) and text(d["story"]), "Check version, name, story and seed.")
    length, width, clear, door = [d[k] for k in ("length_m","width_m","clear_m","door_width_m")]
    need(all(map(finite,(length,width,clear,door))) and 3 <= length <= 2000 and 1 <= clear <= width-1.6 and
         .8 <= door <= 12 and width <= 100, "Check street, centre lane, and door dimensions.")
    need(len(d["origin_m"]) == 3 and all(map(finite,d["origin_m"])) and finite(d["heading_deg"]), "Set the origin and heading.")
    ids, used = set(), []
    def valid(a,b):
        return finite(a) and finite(b) and 0 <= a < b <= length
    for a,b in d["crossings"] + d["quiet"]:
        need(valid(a,b), "Place passage and quiet intervals inside the street.")
    need(isinstance(d["shops"],list) and d["shops"], "Place a shop, stall or other activity.")
    for s in d["shops"]:
        key = s["id"]
        need(isinstance(key,str) and re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]{0,30}",key) and key not in ids, "Use unique short shop IDs.")
        ids.add(key)
        need(s["side"] in ("left","right") and s["night"] in ("shut","lamp","open"), f"Check side and night activity for {key}.")
        need(all(text(s[k]) for k in ("trade","job","sound","wear")), f"Supply the job, trade, sound and traces for {key}.")
        need(re.fullmatch("#[a-fA-F0-9]{6}",s["color"]), f"Use a hex colour for {key}.")
        need(isinstance(s["goods"],list) and 1 <= len(s["goods"]) <= 8 and
             set(s["goods"]) <= set(SIZES)-{"lamp","person","cart","table"}, f"Check goods for {key}.")
        a,b = s["span"]
        need(valid(a,b) and finite(s["door"]) and a+door/2 <= s["door"] <= b-door/2, f"Check frontage and door for {key}.")
        need(not any(intervals_overlap(s["door"]-door/2, s["door"]+door/2, x, y) for x,y in d["crossings"]),
             f"Door for {key} occupies a side passage. Move the doorway or the crossing.")
        for other in used:
            if other["side"] == s["side"]:
                c,e = other["span"]
                need(b <= c or e <= a, f"Overlapping frontages at {key}.")
        used.append(s)


def orders(s, phase, cart):
    if phase == "delivery":
        yield "person", "Unload for the " + s["trade"]
        yield "cart" if cart else "crate", "Arriving stock"
        yield s["goods"][0], "New delivery"
    elif phase == "market" or s["night"] == "open":
        yield "person", s["job"]
        yield "table", "Serve customers"
        yield s["goods"][0], "Goods on offer"
        yield "person", "Customer waiting for the " + s["trade"]
        for good in s["goods"][1:]:
            yield good, "Working stock"
    if phase == "night" and s["night"] != "shut":
        yield "lamp", "Light at the threshold"


def intervals_overlap(a,b,c,d):
    return a < d-1e-7 and b > c+1e-7


def clashes(one,two):
    return (abs(one["x"]-two["x"]) < (one["width_m"]+two["width_m"])/2+.08 and
            abs(one["y"]-two["y"]) < (one["depth_m"]+two["depth_m"])/2+.08)


def free_space(item, shop, d, others):
    half_w = item["width_m"]/2
    half_d = item["depth_m"]/2
    lo, hi = item["x"]-half_w, item["x"]+half_w
    if lo < shop["span"][0] or hi > shop["span"][1]:
        return False
    if abs(item["y"])-half_d < d["clear_m"]/2+.04 or abs(item["y"])+half_d > d["width_m"]/2-.04:
        return False
    door = shop["door"]
    keep = d["quiet"] + d["crossings"] + [[door-d["door_width_m"]/2, door+d["door_width_m"]/2]]
    if any(intervals_overlap(lo,hi,a,b) for a,b in keep):
        return False
    return not any(clashes(item, other) for other in others)


def seed_rng(*items):
    return random.Random(hashlib.sha256(repr(items).encode()).digest())


def world(d, x, y):
    a = math.radians(d["heading_deg"])
    ox,oy,oz = d["origin_m"]
    return [round(ox+x*math.cos(a)-y*math.sin(a),5), round(oy+x*math.sin(a)+y*math.cos(a),5), oz]


def position(d, s, k, kind, role, placed):
    rng = seed_rng(d["seed"],s["id"],k,kind)
    w, depth, h = SIZES[kind]
    if kind == "person":
        h = round(rng.uniform(1.54,1.92),3)
    color = rng.choice(PEOPLE) if kind == "person" else s["color"]
    start, end = s["span"]
    mid = s["door"]
    sign = 1 if s["side"] == "left" else -1
    bias = 1 if seed_rng(d["seed"],s["id"]).random() < .5 else -1
    # Keep an open approach to each stall. Service and stock cluster at one door jamb.
    fraction = {"cart": .20, "table": .52, "lamp": .86, "person": .79 if k == 0 else .18}.get(kind,.65)
    target_y = d["clear_m"]/2 + fraction*(d["width_m"]-d["clear_m"])/2
    target_x = mid+bias*(d["door_width_m"]/2+w/2+.4+rng.uniform(0,.6))
    xs = sorted((round(start+w/2+.12+i*.22,4) for i in range(max(0,int((end-start-w)/.22)+1))),
                key=lambda x:abs(x-target_x))
    ys = sorted((round(d["clear_m"]/2+depth/2+.10+i*.2,4)
                 for i in range(max(0,int(((d["width_m"]-d["clear_m"])/2-depth)/.2)+1))), key=lambda y:abs(y-target_y))
    item = dict(id=f'{s["id"]}-{kind}-{k+1:02}', shop=s["id"], trade=s["trade"], side=s["side"], role=role,
                kind=kind, color=color, width_m=w, depth_m=depth, height_m=h)
    for x in xs:
        for y in ys:
            item.update(x=x,y=y*sign)
            if free_space(item,s,d,placed):
                item["world_m"] = world(d,x,y*sign)
                item["unreal_cm"] = [round(a*b,3) for a,b in zip(item["world_m"],[100,-100,100])]
                item["unreal_yaw_deg"] = round(sign*90-d["heading_deg"],4)
                return item


def generate(d):
    validate(d)
    result = {k:d[k] for k in ("version","name","length_m","width_m","clear_m","origin_m","heading_deg","quiet","crossings")}
    result.update(phases={},omitted=[],cues=[],door_width_m=d["door_width_m"],
                  frontages=[{key:s[key] for key in ("id","side","span","door","trade","color","night")} for s in d["shops"]])
    for phase in HOURS:
        placed = result["phases"][phase] = []
        for index, shop in enumerate(d["shops"]):
            for k,(kind,role) in enumerate(orders(shop,phase,index%3==0)):
                item = position(d,shop,k,kind,role,placed)
                if item:
                    placed.append(item)
                else:
                    result["omitted"].append(dict(phase=phase,shop=shop["id"],kind=kind,role=role,reason="No clear placement"))
            if phase=="market" and any(p["shop"]==shop["id"] for p in placed):
                result["cues"].append(dict(shop=shop["id"],job=shop["job"],sound=shop["sound"],wear=shop["wear"],
                                           active=["market","night"] if shop["night"]=="open" else ["market"]))
        need(placed or phase=="night", f"No space for {phase}. Adjust shop spans, clearances or street width.")
        need(len(placed)<=1500, "Separate this street into smaller sections for Blender.")
    return result
