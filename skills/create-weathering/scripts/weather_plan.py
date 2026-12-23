"""Measured weathering plan. X follows the road, positive Y is its left side."""
from __future__ import annotations
import math
import random
import re
from hashlib import sha256

SEASONS = ("spring", "summer", "autumn", "winter")
STATES = ("dry", "rain", "drying")
TRADE = {
    "butcher": ("blood", "bones"), "slaughterhouse": ("blood", "bones"),
    "smith": ("ash", "cinders"), "blacksmith": ("ash", "cinders"), "forge": ("ash", "cinders"),
    "dyer": ("dye", "sherds"), "potter": ("clay", "sherds"), "kiln": ("clay", "sherds"),
    "grain seller": ("grain", "chaff"), "baker": ("grain", "chaff"), "mill": ("grain", "chaff"),
    "stable": ("muck", "manure"), "livery": ("muck", "manure"),
    "cook": ("grease", "cinders"), "tavern": ("grease", "refuse"), "inn": ("grease", "refuse"),
    "tanner": ("effluent", "refuse"), "fishmonger": ("effluent", "refuse"),
    "drain": ("effluent", None),
}
EQUIPMENT = {
    "muck":("cart","sacks","basket"), "blood":("table","crate"),
    "ash":("anvil","forge","barrel"), "dye":("cloth","barrel","jar"),
    "clay":("jar","basket","crate"), "grease":("table","jar","basket","sacks"),
    "grain":("sacks","basket","crate"), "effluent":("barrel","jar","basket"),
}
KINDS = ("grate", "manure", "refuse", "weeds", "sherds", "chaff", "cinders",
         "leaves", "gravel", "bones")
RANGE = dict(manure=(.22,.36),refuse=(.34,.50),weeds=(.10,.22),sherds=(.16,.29),
             chaff=(.19,.29),cinders=(.16,.27),leaves=(.16,.35),gravel=(.16,.32),
             bones=(.15,.26),grate=(.20,.27))


def rng(seed, *keys):
    token = repr((seed, *keys)).encode("utf8")
    return random.Random(int.from_bytes(sha256(token).digest()[:8],"big"))


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def number(x, low, high):
    return type(x) in (float,int) and low <= x <= high


def starter(name="Tanners’ Bend", seed=73):
    def shop(key, side, door, trade):
        return dict(id=key, side=side, door=door, trade=trade)
    return dict(version=1, name=name, seed=seed, length_m=26., width_m=7., clear_m=2.6,
                origin_m=[0.,0.,0.], heading_deg=0., slope_pct=-.35, crown_cm=4.,
                surface="mixed", upkeep=.24, days_since_swept=6, season="autumn",
                rain_mm=19., drying_hours=5., carts=.9, feet=.78, horses=.95,
                door_width_m=1.45, crossings=[[12,14]], quiet=[], protected=[],
                shops=[shop("stable","left",3.3,"stable"),shop("butcher","right",4.8,"butcher"),
                       shop("dye","left",8.2,"dyer"),shop("forge","right",9.6,"smith"),
                       shop("kiln","left",16.2,"potter"),shop("inn","right",17.9,"cook"),
                       shop("grain","left",22.3,"grain seller"),shop("hides","right",23.2,"tanner")],
                drains=[dict(x=6.,side="right",flow=.27),dict(x=10.7,side="left",flow=.95),
                        dict(x=20.,side="right",flow=.74),dict(x=24.6,side="left",flow=.4)])


def from_street(doc, phase="market", seed=None):
    """Read a plain street brief or measured staging snapshot, without another skill."""
    source = doc["frontages"] if "frontages" in doc else doc["shops"]
    d = starter(doc["name"], doc.get("seed",73) if seed is None else seed)
    for k in ("length_m","width_m","clear_m","origin_m","heading_deg","door_width_m","crossings","quiet"):
        if k in doc:
            d[k] = doc[k]
    d["shops"] = [{k:s[k] for k in ("id","side","door","trade")} for s in source]
    for src,shop in zip(source,d["shops"]):
        for key in ("trace","anchor","span","wear"):
            if key in src:
                shop[key]=src[key]
    d["protected"] = list(doc.get("protected",[]))
    d["slope_pct"], d["crown_cm"] = doc.get("slope_pct",0.), doc.get("crown_cm",1.2)
    for k in ("gutter_depth_cm","occupied"):
        if k in doc:
            d[k]=list(doc[k]) if k=="occupied" else doc[k]
    if "phases" in doc:
        need(phase in doc["phases"],"This street has no such phase.")
        d["source_phase"] = phase
        d.setdefault("occupied", [])
        for item in doc["phases"][phase]:
            x,y = item["x"],item["y"]
            need(number(x,0,d["length_m"]) and number(y,-d["width_m"]/2,d["width_m"]/2)
                 and number(item["width_m"],.001,d["length_m"])
                 and number(item["depth_m"],.001,d["width_m"]), "Check the staged footprint.")
            w,h = item["width_m"]/2+.03, item["depth_m"]/2+.03
            d["occupied"].append([max(0,x-w), min(d["length_m"],x+w),
                                   max(-d["width_m"]/2,y-h),min(d["width_m"]/2,y+h)])
        # Tie residue to the work. When the stall closes, a faint memory of its
        # working position can remain even though the objects have gone home.
        cues={c["shop"]:c for c in doc.get("cues",[])}
        for shop in d["shops"]:
            key=shop["id"]
            cue=cues.get(key,{})
            if cue.get("wear"):
                shop["wear"]=cue["wear"]
            trade=shop.get("trace",shop["trade"].strip().casefold())
            if trade not in TRADE or "anchor" in shop:
                continue
            equipment=EQUIPMENT[TRADE[trade][0]]
            for phase_name in dict.fromkeys([phase]+cue.get("active",[])+["market"]):
                props=[o for o in doc["phases"].get(phase_name,[])
                       if o.get("shop")==key and o.get("kind") in equipment]
                if not props:
                    continue
                source=min(props,key=lambda o:equipment.index(o["kind"]))
                shop["anchor"]=dict(id=source["id"],x=source["x"],y=source["y"],phase=phase_name)
                break
    if "drains" in doc:
        # An explicit empty list also has meaning on a surveyed site.
        d["drains"] = [dict(dr) for dr in doc["drains"]]
        return validate(d)
    d["drains"] = []
    validate(d)
    for side, offset in (("left",.62),("right",.40)):
        for section in range(math.ceil(d["length_m"]/18)):
            x = (section+offset)*d["length_m"]/math.ceil(d["length_m"]/18)
            for delta in (0,1,-1,2,-2,3,-3):
                test = round(x+delta,3)
                if fits(d, test, sign(side)*gutter(d), .28, []):
                    d["drains"].append(dict(x=test,side=side,flow=.65))
                    break
    return d


def validate(d):
    need(isinstance(d,dict) and type(d["version"]) is int and d["version"]==1,"Expected street weather brief version 1.")
    need(isinstance(d["name"],str) and 0<len(d["name"].strip())<=120 and d["name"].isprintable(),"Give the street a short printable name.")
    need(type(d["seed"]) is int and abs(d["seed"])<2**63,"Use an integer seed.")
    for k,low,high in [("length_m",3,250),("width_m",2.4,40),("clear_m",.8,38),
                        ("rain_mm",0,120),("drying_hours",0,96),("upkeep",0,1),
                        ("carts",0,1),("horses",0,1),("feet",0,1),("days_since_swept",0,365),
                        ("door_width_m",.5,12),("heading_deg",-360,360),
                        ("slope_pct",-8,8),("crown_cm",0,14)]:
        need(number(d[k],low,high),f"{k} must be between {low} and {high}.")
    need(number(d.get("gutter_depth_cm",3.),0,12),"Set a gutter depth of 0–12 cm.")
    length,width = d["length_m"],d["width_m"]
    need(width-d["clear_m"]>=1.4,"Leave at least 70 cm per side for the gutter and verge.")
    need(len(d["origin_m"])==3 and all(number(c,-1e6,1e6) for c in d["origin_m"]),"Use three origin coordinates in metres.")
    need(d["season"] in SEASONS and d["surface"] in ("setts","earth","mixed"),"Check season and surface.")
    for key in ("crossings","quiet","protected","drains","shops"):
        need(isinstance(d[key],list) and len(d[key])<=2048, "Expected a list of local "+key+".")
    for a,b in d["crossings"]+d["quiet"]:
        need(number(a,0,length) and number(b,0,length) and a<b,"Check the passage or quiet span.")
    spans=sorted(d["crossings"])
    need(all(a[1]<=b[0] for a,b in zip(spans,spans[1:])),"Side passages must not overlap.")
    need(isinstance(d.get("occupied",[]),list) and len(d.get("occupied",[]))<=2048,"Invalid occupied rectangles.")
    for a,b,c,e in d["protected"]+d.get("occupied",[]):
        need(number(a,0,length) and number(b,0,length) and a<b and number(c,-width/2,width/2)
             and number(e,-width/2,width/2) and c<e,"Use [start X, end X, min Y, max Y] inside the road for each protected rectangle.")
    used=set()
    doorways={"left":[],"right":[]}
    dw=d["door_width_m"]/2
    for s in d["shops"]:
        key=s["id"]
        need(isinstance(key,str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,30}",key) and key not in used,"Supply unique shop IDs beginning with a letter.")
        used.add(key)
        need(s["side"] in ("left","right") and number(s["door"],dw,length-dw),f"Check the side and door of {key}.")
        need(all(abs(s["door"]-other)>=dw*2-1e-8 for other in doorways[s["side"]]),
             "Overlapping doors on one side. Check entrance widths.")
        doorways[s["side"]].append(s["door"])
        need(isinstance(s["trade"],str) and s["trade"].strip() and s["trade"].isprintable() and len(s["trade"])<=100, "Supply a printable trade.")
        need(s.get("trace") is None or s["trace"] in TRADE,"Use a known trade key for trace.")
        if "span" in s:
            a,b=s["span"]
            need(number(a,0,length) and number(b,0,length) and a<s["door"]<b,"Check the frontage span.")
        if "wear" in s:
            need(isinstance(s["wear"],str) and s["wear"].isprintable() and len(s["wear"])<=500,"Invalid wear cue.")
        if "anchor" in s:
            src=s["anchor"]
            need(isinstance(src,dict) and number(src["x"],0,length)
                 and number(src["y"],-width/2,width/2) and src["y"]*sign(s["side"])>0,
                 "Place the spill anchor on the shop side.")
            need(isinstance(src.get("id"),str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",src["id"]),
                 "Give the spill anchor a short prop ID.")
            need(isinstance(src.get("phase",""),str) and len(src.get("phase",""))<=32,"Invalid source phase.")
            if "span" in s:
                need(s["span"][0]<=src["x"]<=s["span"][1],"Spill anchor outside the frontage.")
        need(not any(s["door"]-dw<b and s["door"]+dw>a for a,b in d["crossings"]),"A door opens into a side passage.")
    for i,drain in enumerate(d["drains"]):
        need(number(drain["x"],0,length) and drain["side"] in ("left","right") and number(drain["flow"],0,1),f"Check drain {i+1}.")
    return d


def sign(side):
    return 1 if side=="left" else -1


def gutter(d):
    return d["width_m"]/2 - min(.41, (d["width_m"]-d["clear_m"])*.25)


def reserves(d):
    half,clear,door=d["width_m"]/2,d["clear_m"]/2,d["door_width_m"]/2
    yield from d["protected"]
    yield from d.get("occupied",[])
    for x0,x1 in d["quiet"]+d["crossings"]:
        yield (x0,x1,-half,half)
    for shop in d["shops"]:
        y0,y1=(clear,half) if shop["side"]=="left" else (-half,-clear)
        yield (shop["door"]-door,shop["door"]+door,y0,y1)


def fits(d,x,y,r,items):
    r+=.025
    if x<r or x>d["length_m"]-r or abs(y)<d["clear_m"]/2+r or abs(y)>d["width_m"]/2-r:
        return False
    for a,b,c,e in reserves(d):
        if (max(a-x,0,x-b)**2+max(c-y,0,y-e)**2)<r*r:
            return False
    return all((x-i["x"])**2+(y-i["y"])**2 >= (r+i["radius_m"])**2 for i in items)


def world(d,x,y,z=0):
    ang=math.radians(d["heading_deg"])
    ox,oy,oz=d["origin_m"]
    return [round(100*(ox+x*math.cos(ang)-y*math.sin(ang)),3),
            round(-100*(oy+x*math.sin(ang)+y*math.cos(ang)),3), round(100*(oz+z),3)]


def plan(d):
    validate(d)
    details,spills,skipped,drains=[],[],[],[]
    length,half,core=d["length_m"],d["width_m"]/2,d["clear_m"]/2
    margin=half-core
    dirt=(1-d["upkeep"])*(.2+.8*(1-math.exp(-d["days_since_swept"]/4)))
    season=d["season"]
    def add(kind,source,points,radius=None,amount=1.):
        random=rng(d["seed"],kind,source)
        r=round(radius if radius is not None else random.uniform(*RANGE[kind]),4)
        for x,y in points:
            x,y=round(x,4),round(y,4)
            if fits(d,x,y,r,details):
                i=dict(id=f"SW_{kind}_{len(details)+1:04d}",kind=kind,source=source,x=x,y=y,
                       radius_m=r,scale=round(amount,4),season=season,seed=random.randrange(1,2**31),
                       yaw_deg=0 if kind=="grate" else round(random.uniform(-180,180),3))
                details.append(i)
                return i
        skipped.append(dict(kind=kind,source=source,reason="No clear space at source"))
        return None
    for ix,drain in enumerate(d["drains"]):
        x=drain["x"]
        y=sign(drain["side"])*gutter(d)
        item=add("grate","drain-"+str(ix+1),[(x,y)],radius=min(.25,margin*.34))
        if item:
            drains.append({**drain,"x":item["x"],"y":item["y"],"id":item["id"]})
    for s in d["shops"]:
        identity=s["id"]
        trade=s.get("trace",s["trade"].casefold().strip())
        if trade not in TRADE:
            continue
        trace,kind=TRADE[trade]
        if trace=="muck" and not d["horses"]:
            continue
        random=rng(d["seed"],identity,"trace")
        k=sign(s["side"])
        anchor=s.get("anchor")
        def beside(x,y):
            a,b=s.get("span",(0,length))
            if not (a<=x<=b and k*y>0):
                return False
            if anchor and (x-s["door"])*(anchor["x"]-s["door"])<0:
                return False
            return True
        def candidates():
            if anchor:
                # Walk out from the actual prop until a free patch is found.
                yield anchor["x"],anchor["y"]
                for i in range(1,13):
                    for point in range(24):
                        angle=(point+i*.37)*math.tau/24
                        yield (anchor["x"]+.10*i*math.cos(angle),
                               anchor["y"]+.10*i*math.sin(angle))
            else:
                for _ in range(42):
                    yield (s["door"]+random.choice((-1,1))*(d["door_width_m"]/2+random.uniform(.32,1.6)),
                           k*(core+margin*random.uniform(.33,.79)))
        pos=None
        for x,y in candidates():
            x,y=round(x,4),round(y,4)
            if beside(x,y) and fits(d,x,y,.11 if anchor else min(.21,.2*margin),details):
                pos=(x,y)
                break
        if not pos:
            skipped.append(dict(kind=trace,source=identity,reason="No clear spill origin"))
            continue
        x,y=pos
        amount=(.14+.86*dirt)*(.5+.5*d["horses"] if trace=="muck" else 1)
        residual=bool(anchor and anchor.get("phase") and d.get("source_phase")
                      and anchor["phase"]!=d["source_phase"])
        if residual:
            amount*=.4
        spills.append(dict(kind=trace,source=identity,side=s["side"],x=x,y=y,
                           radius_m=round(random.uniform(.30,.56),4),strength=round(amount,4)))
        if anchor:
            spills[-1].update(anchor=anchor["id"],residual=residual)
        if kind and not residual and dirt>.072 and d["days_since_swept"]>0:
            near=[(x,y)]+[(x+random.uniform(-.58,.58),y+random.uniform(-.37,.37)) for _ in range(26)]
            add(kind,"shop-"+identity,[(u,v) for u,v in near if beside(u,v)],amount=min(1,.32+dirt))
    # Seeds are local to each type. More litter never moves a grate or a shop spill.
    rates={"manure":.12*d["horses"],"refuse":.24,"weeds":.78*dict(winter=.18,autumn=.62,summer=.94,spring=1)[season],
           "leaves":.77*dict(winter=.19,autumn=1,summer=.09,spring=.15)[season],
           "gravel":.31 if d["surface"]!="setts" else .1}
    for kind,rate in rates.items():
        intensity=(1-d["upkeep"]) if kind in ("weeds","gravel") else (dirt if d["days_since_swept"] else 0)
        count=round(rate*length*intensity*min(1,margin/1.2))
        for n in range(count):
            random=rng(d["seed"],kind,n)
            k=random.choice((1,-1))
            edge={"manure":.23,"refuse":.71,"weeds":.9,"leaves":.8,"gravel":.57}[kind]
            x0=random.uniform(0,length)
            def spots():
                for attempt in range(22):
                    x=x0+random.gauss(0, .35+.12*attempt)
                    yield x,k*(core+margin*min(.93,max(.12,random.gauss(edge,.13))))
            add(kind,f"verge-{n:03d}",spots(),amount=.32+.68*intensity)
    return dict(version=1,street=d,details=details,spills=spills,drains=drains,omitted=skipped,
                gutter_y_m=gutter(d),states=list(STATES),dirt=round(dirt,5))
