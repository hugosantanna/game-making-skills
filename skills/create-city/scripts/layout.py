"""Street graph, measured plots and a repeatable first-person walk. Units are metres."""
import hashlib
import math
import random

EPS = 1e-6


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(x, lo=-100000, hi=100000):
    return type(x) in (int, float) and lo <= x <= hi


def point(p):
    return isinstance(p, list) and len(p) == 2 and all(number(v) for v in p)


def label(x):
    return isinstance(x, str) and bool(x.strip()) and len(x) <= 250 and x.isprintable()


def starter(name, seed):
    return {
        "version": 1, "name": name, "seed": seed,
        "story": "A port street climbs from a ferry to a market hall. The back lane serves the workshops.",
        "evidence": "An invented example. Replace the street graph and reservations with site evidence.",
        "grade": [0, 0.026, -0.012],
        "nodes": {"Quay": [0, 0], "Turn": [31, -4], "Market": [63, 4], "Hall": [95, 7],
                  "Kilns": [25, 42], "Yard": [59, 48], "Well": [93, 44]},
        "districts": {
            "landing": {"uses": ["sail loft", "warehouse", "oil seller"], "floors": [1, 3],
                        "frontage": [6, 11], "depth": [6, 10], "roofs": ["gable", "flat"]},
            "merchants": {"uses": ["draper", "scribe", "metalworker"], "floors": [2, 4],
                          "frontage": [5, 9], "depth": [7, 11], "roofs": ["gable", "hip"]},
            "workshops": {"uses": ["potter", "cartwright", "dyer"], "floors": [1, 2],
                          "frontage": [7, 12], "depth": [5, 9], "roofs": ["gable", "flat", "hip"]}},
        "streets": [
            ["Quay", "Turn", 9, "landing"], ["Turn", "Market", 10, "merchants"],
            ["Market", "Hall", 8, "merchants"], ["Turn", "Kilns", 5, "workshops"],
            ["Kilns", "Yard", 6, "workshops"], ["Yard", "Well", 5, "workshops"],
            ["Yard", "Market", 5, "merchants"], ["Well", "Hall", 6, "merchants"]],
        "sites": [{"name": "Cloth exchange", "kind": "landmark", "xy": [106, 8], "size": [11, 16], "height": 15},
                  {"name": "Market steps", "kind": "square", "xy": [63, 5], "size": [21, 22]},
                  {"name": "Old cistern", "kind": "reserve", "xy": [43, 23], "size": [10, 9]}],
        "walk": ["Quay", "Turn", "Market", "Hall"],
        "destinations": {"Hall": "Cloth exchange"},
        "camera": {"eye": 1.65, "spacing": 24, "lens_mm": 32}, "pilot_m": 85}


def plus(p, u, t):
    return (p[0] + t * u[0], p[1] + t * u[1])


def vector(a, b):
    d = math.dist(a, b)
    require(d > EPS, "Zero length line.")
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def left(u):
    return (-u[1], u[0])


def rect(c, u, w, d):
    return [plus(plus(c, u, i * w / 2), left(u), j * d / 2)
            for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]


def overlaps(a, b):
    """Separating axes of convex footprints. Touching boundaries are allowed."""
    for ring in (a, b):
        for p, q in zip(ring, ring[1:] + ring[:1]):
            x, y = left(vector(p, q))
            aa = [r[0]*x + r[1]*y for r in a]
            bb = [r[0]*x + r[1]*y for r in b]
            if max(aa) <= min(bb) + EPS or max(bb) <= min(aa) + EPS:
                return False
    return True


def height(grade, p):
    return grade[0] + p[0]*grade[1] + p[1]*grade[2]


def ground(grade, p, dz=0):
    return [p[0], p[1], height(grade, p) + dz]


def validate(d):
    require(type(d["version"]) is int and d["version"] == 1 and label(d["name"]) and type(d["seed"]) is int, "Check version, name and integer seed.")
    for key in ("story", "evidence"):
        require(isinstance(d[key], str) and d[key].strip(), "Describe " + key + ".")
    g = d["grade"]
    require(len(g) == 3 and number(g[0]) and all(number(s, -.25, .25) for s in g[1:]),
            "Grade needs a base Z and two finite slopes between -0.25 and 0.25.")
    nodes = d["nodes"]
    require(len(nodes) >= 2 and all(label(n) and point(v) for n, v in nodes.items()), "Use named XY nodes.")
    require(len(set(map(tuple, nodes.values()))) == len(nodes), "Merge nodes sharing the same coordinates.")
    for key, zone in d["districts"].items():
        require(label(key) and isinstance(zone["uses"], list) and zone["uses"] and all(map(label, zone["uses"])),
                "Give each district a name and uses.")
        require(zone["roofs"] and set(zone["roofs"]) <= {"gable", "hip", "flat"}, "Unknown roof profile.")
        for k, lo, hi in [("floors", 1, 80), ("frontage", 2.5, 120), ("depth", 2, 120)]:
            a, b = zone[k]
            require(number(a, lo, hi) and number(b, a, hi), f"{key} needs increasing {k} limits.")
            if k == "floors":
                require(type(a) is type(b) is int, "Use whole storeys.")
    edges = set()
    reached = {next(iter(nodes))}
    roads = []
    for a, b, w, z in d["streets"]:
        require(a in nodes and b in nodes and a != b and z in d["districts"], f"Check street {a} to {b}.")
        require(number(w, 2, 120), "Street widths include walking space and must be at least 2 m.")
        key = frozenset([a, b])
        require(key not in edges, f"Repeated street {a} to {b}.")
        edges.add(key)
        p, q = nodes[a], nodes[b]
        u = vector(p, q)
        require(math.dist(p, q) >= 1, "Separate junctions by at least 1 m.")
        ring = rect(plus(p, u, math.dist(p, q)/2), u, math.dist(p, q), w)
        for r in roads:
            if not ({a, b} & {r["a"], r["b"]}):
                require(not overlaps(ring, r["ring"]), f"Street {a} to {b} crosses another road. Split both at a shared junction.")
            else:
                node = next(iter({a, b} & {r["a"], r["b"]}))
                v1 = vector(nodes[node], nodes[b if a == node else a])
                v2 = vector(nodes[node], nodes[r["b"] if r["a"] == node else r["a"]])
                require(math.dist(v1, v2) > EPS, f"Roads double back at {node}.")
        roads.append(dict(a=a, b=b, width=w, district=z, ring=ring))
    while True:
        expanded = reached.union(*(edge for edge in edges if reached.intersection(edge)))
        if reached == expanded:
            break
        reached = expanded
    require(reached == set(nodes), "Connect all playable streets. Unreached nodes " + ", ".join(sorted(set(nodes)-reached)))
    route = d["walk"]
    require(len(route) >= 2 and all(frozenset(pair) in edges for pair in zip(route, route[1:])),
            "The walk must follow consecutive street edges.")
    sites = []
    for source in d["sites"]:
        s = dict(source)
        require(label(s["name"]) and not any(s["name"] == t["name"] for t in sites), "Name each site uniquely.")
        require(s["kind"] in ("reserve", "landmark", "square") and point(s["xy"]) and point(s["size"]) and
                min(s["size"]) > 0.25, "Check site type, position and size.")
        s["ring"] = rect(s["xy"], (1, 0), *s["size"])
        require(not any(overlaps(s["ring"], t["ring"]) for t in sites), f"Overlapping site {s['name']}.")
        if s["kind"] != "square":
            require(not any(overlaps(s["ring"], r["ring"]) for r in roads), f"Road enters {s['name']}.")
        if s["kind"] == "landmark":
            require(number(s["height"], .5, 500), "Set landmark height in metres.")
        sites.append(s)
    landmarks = {s["name"]: s["xy"] for s in sites if s["kind"] == "landmark"}
    for n, target in d.get("destinations", {}).items():
        require(n in route and target in landmarks, "Aim a walking stop at a named landmark.")
    c = d["camera"]
    require(number(c["eye"], .2, 4) and number(c["lens_mm"], 10, 150) and number(c["spacing"], 2, 100),
            "Check camera eye height, lens and spacing.")
    require(number(d["pilot_m"], 1), "Set a positive pilot length.")
    return roads, sites, landmarks


def axis_angle(u):
    return math.degrees(math.atan2(u[1], u[0]))


def parcels(d, roads, sites):
    obstacles = [v["ring"] for v in roads + sites]
    lots = []
    for road in roads:
        a, b = road["a"], road["b"]
        p, q = d["nodes"][a], d["nodes"][b]
        district = d["districts"][road["district"]]
        u, length = vector(p, q), math.dist(p, q)
        for sign, side in ((1, "L"), (-1, "R")):
            key = f"{a}/{b}/{side}"
            rng = random.Random(hashlib.sha256(f"{d['seed']}|{key}".encode()).digest())
            normal = [v * sign for v in left(u)]
            w0, w1 = district["frontage"]
            space = length - 1
            count = max(1, round(space / ((w0 + w1) / 2)))
            while space/count < w0 and count > 1:
                count -= 1
            start = .5
            previous = None
            for i in range(count):
                if space < w0 - EPS:
                    break
                remain = count-i-1
                width = rng.uniform(max(w0, min(w1, space-remain*w1)), min(w1, space-remain*w0))
                face = plus(plus(p, u, start+width/2), normal, road["width"]/2 + rng.uniform(.3, .95))
                start += width
                space -= width
                gap = min(.28, width*.05)
                depth_lo, depth_hi = district["depth"]
                for depth in (rng.uniform(depth_lo, depth_hi), depth_lo):
                    ring = rect(plus(face, normal, depth/2), u, width-gap, depth)
                    if not any(overlaps(ring, other) for other in obstacles):
                        break
                else:
                    continue
                obstacles.append(ring)
                uses = [x for x in district["uses"] if x != previous] or district["uses"]
                previous = rng.choice(uses)
                level = max(height(d["grade"], v) for v in ring)
                lots.append(dict(id=f"P{len(lots)+1:03}", street=[a,b], side=side, district=road["district"],
                                 use=previous, floors=rng.randint(*district["floors"]), roof=rng.choice(district["roofs"]),
                                 entrance=ground(d["grade"], face), outward_deg=axis_angle([-s for s in normal]),
                                 ring=ring, width=width-gap, depth=depth, base_z=level))
    return lots


def walk(d, landmarks):
    route, nodes = d["walk"], d["nodes"]
    stops, distance = [], 0
    eye, step = d["camera"]["eye"], d["camera"]["spacing"]

    def add(p, direction, name, m):
        pos = ground(d["grade"], p, eye)
        # Both coordinate systems use Z up. UE uses a reflected Y and centimetres.
        ue = [100*pos[0], -100*pos[1], 100*pos[2]]
        rise = sum(d["grade"][i+1]*v for i,v in enumerate(direction))
        yaw, pitch = axis_angle(direction), math.degrees(math.atan(rise))
        stops.append(dict(id=f"V{len(stops)+1:02}", at_m=m, target=name, xyz_m=pos, yaw_deg=yaw,
                          pitch_deg=pitch, lens_mm=d["camera"]["lens_mm"], unreal_local_cm=ue,
                          unreal_yaw_deg=-yaw, unreal_pitch_deg=pitch))

    for a, b in zip(route, route[1:]):
        p, q = nodes[a], nodes[b]
        u, length = vector(p, q), math.dist(p, q)
        n = math.ceil(length/step)
        for i in range(n):
            along = i * length / n
            stop = plus(p, u, along)
            focus = d.get("destinations", {}).get(a) if i == 0 else None
            add(stop, vector(stop, landmarks[focus]) if focus else u, focus or b, distance+along)
        distance += length
    target = d.get("destinations", {}).get(route[-1])
    if target:
        add(q, vector(q, landmarks[target]), target, distance)
    add(q, vector(q, p), a + " (return)", distance)
    return dict(length_m=distance, pilot_m=min(d["pilot_m"], distance), nodes=route, stops=stops)


def rounded(v):
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, (list, tuple)):
        return [rounded(x) for x in v]
    if isinstance(v, dict):
        return {k:rounded(x) for k,x in v.items()}
    return v


def generate(d):
    roads, sites, landmarks = validate(d)
    lots = parcels(d, roads, sites)
    return rounded(dict(version=1, name=d["name"], axes="X east, Y north, Z up, metres", grade=d["grade"],
                        nodes=d["nodes"], roads=roads, sites=sites, plots=lots, walk=walk(d, landmarks)))
