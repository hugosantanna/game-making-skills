"""Turn a layout plan into an editable Blender massing model.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P blender_city.py -- plan.json NEW.blend [--render NEW.png]

1 unit is 1 m, Z up, plan XY kept as is. Existing files are never replaced: the model is
saved in a temporary folder, reopened, checked, rendered, and only then copied into place.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

import city_mesh as cm

PALETTE = {  # linear RGB, roughness
    "terrain": ((.47, .44, .38), .95), "base": ((.30, .20, .12), .7), "table": ((.62, .61, .59), .95),
    "carriageway": ((.36, .36, .35), .9), "kerb": ((.80, .78, .73), .85), "footway": ((.63, .60, .54), .9),
    "square": ((.60, .49, .34), .9), "square_edge": ((.76, .70, .59), .85),
    "reserve": ((.27, .35, .22), .95), "reserve_edge": ((.55, .60, .44), .9),
    "wall_1": ((.82, .79, .73), .85), "wall_2": ((.80, .72, .60), .85),
    "wall_3": ((.70, .70, .68), .85), "wall_4": ((.76, .66, .58), .85), "wall_trim": ((.84, .82, .78), .8),
    "roof_gable": ((.48, .17, .09), .85), "roof_hip": ((.14, .20, .25), .8), "roof_flat": ((.52, .51, .48), .9),
    "landmark": ((.68, .50, .27), .65), "landmark_trim": ((.76, .67, .51), .7), "landmark_roof": ((.10, .27, .24), .6),
    "opening": ((.045, .055, .065), .45), "door": ((.12, .055, .03), .6), "metal": ((.05, .05, .05), .5),
    "timber": ((.33, .19, .09), .7), "figure": ((.40, .07, .045), .75), "ink": ((.02, .02, .02), .8)}
GROUPS = ("Ground", "Streets", "Sites", "Plots", "Scale cues", "Cameras", "Annotations", "Studio")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def finite(v):
    return type(v) in (int, float) and math.isfinite(v) and abs(v) < 1e6


def read_plan(path):
    raw = path.read_bytes()
    try:
        plan = json.loads(raw.decode("utf-8-sig"))
        check_plan(plan)
    except (KeyError, TypeError, IndexError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Not a layout.generate plan: {type(error).__name__} {error}") from error
    return plan, hashlib.sha256(raw).hexdigest()


def check_plan(plan):
    require(plan["version"] == 1 and isinstance(plan["name"], str), "Use a version 1 plan.")
    require("Z up" in plan["axes"] and "metres" in plan["axes"], "Plan axes must be Z up in metres.")
    require(len(plan["grade"]) == 3 and all(map(finite, plan["grade"])), "Grade needs three numbers.")
    require(plan["roads"] and plan["walk"]["stops"], "The plan has no roads or walking stops.")
    require(all(len(p) == 2 and all(map(finite, p)) for p in plan["nodes"].values()), "Check node positions.")

    def rectangle(item, name):
        ring = item["ring"]
        require(len(ring) == 4 and all(len(p) == 2 and all(map(finite, p)) for p in ring), f"{name} needs four corners.")
        # Plain doubles: mathutils vectors would round far coordinates to millimetres.
        a, b, c, d = ring
        w, h = math.dist(a, b), math.dist(b, c)
        require(min(w, h) > .05 and math.hypot(*(a[k]+c[k]-b[k]-d[k] for k in (0, 1))) < .01 and
                abs(sum((b[k]-a[k])*(c[k]-b[k]) for k in (0, 1)))/(w*h) < .001, f"{name} is not a rectangle.")

    for r in plan["roads"]:
        require(r["a"] in plan["nodes"] and r["b"] in plan["nodes"], "A road names an unknown node.")
        require(finite(r["width"]) and r["width"] > 0, "Check road widths.")
        rectangle(r, f"Road {r['a']} to {r['b']}")
    for s in plan["sites"]:
        require(s["kind"] in ("landmark", "square", "reserve"), "Unknown site kind.")
        require(s["kind"] != "landmark" or (finite(s["height"]) and s["height"] > 0), "Check landmark height.")
        rectangle(s, f"Site {s['name']}")
    for p in plan["plots"]:
        require(isinstance(p["id"], str) and 0 < len(p["id"].encode()) <= 40, "Use short plot IDs.")
        require(p["roof"] in ("gable", "hip", "flat") and type(p["floors"]) is int and 1 <= p["floors"] <= 200,
                f"Check roof and floors of {p['id']}.")
        require(len(p["entrance"]) == 3 and all(map(finite, p["entrance"]+[p["outward_deg"], p["base_z"]])),
                f"Check entrance of {p['id']}.")
        rectangle(p, f"Plot {p['id']}")
    for v in plan["walk"]["stops"]:
        require(len(v["xyz_m"]) == 3 and all(map(finite, v["xyz_m"]+[v["yaw_deg"], v["pitch_deg"], v["lens_mm"]])),
                f"Check camera {v['id']}.")
    for group in (plan["plots"], plan["walk"]["stops"]):
        ids = [x["id"] for x in group]
        require(len(ids) == len(set(ids)), "IDs must be unique.")


def short(text, limit=60):
    return text.encode()[:limit].decode(errors="ignore").strip()


def direction(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return Vector((math.cos(y)*math.cos(p), math.sin(y)*math.cos(p), math.sin(p)))


class City:
    def __init__(self, plan, digest):
        self.plan, self.grade, self.nodes = plan, plan["grade"], plan["nodes"]
        self.notes = []
        for name in ("objects", "collections", "meshes", "cameras", "lights", "materials", "worlds", "curves"):
            store = getattr(bpy.data, name)
            for item in list(store):
                store.remove(item)
        self.scene = scene = bpy.context.scene
        scene.name = short(plan["name"]) or "City"
        scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 1
        scene.unit_settings.length_unit = "METERS"
        scene["city_name"], scene["plan_sha256"], scene["axes"] = plan["name"], digest, plan["axes"]
        scene["grade"] = [float(v) for v in self.grade]
        scene["camera_convention"] = "yaw 0 +X, counterclockwise positive; pitch up positive; degrees"
        bpy.data.texts.new("plan.json").write(json.dumps(plan, indent=1, ensure_ascii=False))
        self.groups = {}
        for name in GROUPS:
            self.groups[name] = bpy.data.collections.new(name)
            scene.collection.children.link(self.groups[name])
        self.materials = {}
        for name, (rgb, rough) in PALETTE.items():
            m = bpy.data.materials.new(name)
            m.diffuse_color = (*rgb, 1)
            if not m.node_tree:
                m.use_nodes = True
            shader = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            shader.inputs["Base Color"].default_value = (*rgb, 1)
            shader.inputs["Roughness"].default_value = m.roughness = rough
            self.materials[name] = m
        points = [p for x in plan["roads"]+plan["sites"]+plan["plots"] for p in x["ring"]]
        lo, hi = [min(p[k] for p in points) for k in (0, 1)], [max(p[k] for p in points) for k in (0, 1)]
        margin = max(8, .06*max(hi[0]-lo[0], hi[1]-lo[1]))
        self.lo, self.hi = [v-margin for v in lo], [v+margin for v in hi]
        self.centre = [(a+b)/2 for a, b in zip(self.lo, self.hi)]
        self.radius = math.dist(self.lo, self.hi)/2
        self.joints = []

    def z(self, p):
        return self.grade[0]+p[0]*self.grade[1]+p[1]*self.grade[2]

    def place(self, name, data, group, role, location, rotation=0.0, parent=None, **props):
        obj = bpy.data.objects.new(name, data)
        (group if isinstance(group, bpy.types.Collection) else self.groups[group]).objects.link(obj)
        obj.location = location
        if isinstance(rotation, Matrix):
            obj.rotation_euler = rotation.to_euler()
        else:
            obj.rotation_euler.z = rotation
        obj.parent = parent
        obj["role"] = role
        for key, value in props.items():
            obj[key] = value
        return obj

    def mesh(self, name, m, solid=True):
        data = bpy.data.meshes.new(name)
        names = list(dict.fromkeys(m.mats))
        for n in names:
            data.materials.append(self.materials[n])
        data.from_pydata(m.verts, [], m.faces)
        data.polygons.foreach_set("material_index", [names.index(n) for n in m.mats])
        if solid:
            bm = bmesh.new()
            bm.from_mesh(data)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(data)
            bm.free()
        require(not data.validate(), f"Invalid geometry in {name}.")
        data.update()
        return data

    # Ground, streets and sites are one planar arrangement, so no surfaces overlap or z-fight.
    def surfaces(self):
        plan = self.plan
        regions = [(9, None, "terrain", [(self.lo[0], self.lo[1]), (self.hi[0], self.lo[1]),
                                         (self.hi[0], self.hi[1]), (self.lo[0], self.hi[1])])]
        info = {None: ("Terrain", "Ground", "terrain", self.centre, {})}
        arms = {n: [] for n in self.nodes}
        blocked = [cm.ccw(x["ring"]) for x in plan["plots"]+[s for s in plan["sites"] if s["kind"] != "square"]]
        for i, r in enumerate(plan["roads"]):
            p, q, w = self.nodes[r["a"]], self.nodes[r["b"]], r["width"]
            foot = min(3, w*.2)
            widths = ((3, "footway", w), (2, "kerb", w-2*foot+min(.36, foot*.5)), (1, "carriageway", w-2*foot))
            key = ("road", i)
            info[key] = (short(f"R{i+1:02} {r['a']} to {r['b']}"), "Streets", "street",
                         [(p[0]+q[0])/2, (p[1]+q[1])/2],
                         dict(road_id=f"R{i+1:02}", node_a=r["a"], node_b=r["b"], width_m=float(w),
                              length_m=math.dist(p, q), carriageway_m=w-2*foot, footway_m=foot, district=r["district"]))
            for rank, mat, width in widths:
                regions.append((rank, key, mat, cm.ccw(r["ring"]) if rank == 3 else cm.strip(p, q, width)))
            arms[r["a"]].append((q, widths))
            arms[r["b"]].append((p, widths))
        for node, ends in arms.items():
            key = ("junction", node)
            info[key] = (short(f"J {node}"), "Streets", "junction", self.nodes[node], dict(node=node))
            for k, mat in enumerate(("footway", "kerb", "carriageway")):
                spokes = [(far, w[k][2]/2) for far, w in ends]
                joint = cm.outer_joint(self.nodes[node], spokes, blocked)
                if joint:
                    regions.append((3-k, key, mat, joint))
                    self.joints.append(joint)
                elif k == 0 and cm.outer_joint(self.nodes[node], spokes, []):
                    self.notes.append(f"Outside corner at {node} left open: a plot or reservation touches it.")
        for i, s in enumerate(plan["sites"]):
            if s["kind"] == "landmark":
                continue
            key, ring = ("site", i), cm.ccw(s["ring"])
            c = [sum(p[k] for p in ring)/4 for k in (0, 1)]
            info[key] = (short(f"S{i+1:02} {s['name']}"), "Sites", s["kind"], c,
                         dict(site_id=f"S{i+1:02}", site_name=s["name"], kind=s["kind"]))
            edge = min(.5, min(math.dist(ring[0], ring[1]), math.dist(ring[1], ring[2]))*.08)
            regions += [(0, key, s["kind"]+"_edge", ring), (-1, key, s["kind"], cm.grow(ring, -edge))]

        coords, faces = [], []
        for *_, ring in regions:
            faces.append(list(range(len(coords), len(coords)+len(ring))))
            coords += [Vector((p[0]-self.centre[0], p[1]-self.centre[1])) for p in ring]
        # The source faces reported by delaunay_2d_cdt can be incomplete where edges nearly coincide,
        # so each triangle is classified by its own centroid instead.
        out, _, tris, *_ = delaunay_2d_cdt(coords, [], faces, 0, 1e-4)
        cell, buckets = max(1, self.radius/40), {}
        local = [[(p[0]-self.centre[0], p[1]-self.centre[1]) for p in ring] for *_, ring in regions]
        for i in range(1, len(regions)):
            spans = [range(math.floor(min(p[k] for p in local[i])/cell), math.floor(max(p[k] for p in local[i])/cell)+1)
                     for k in (0, 1)]
            for x in spans[0]:
                for y in spans[1]:
                    buckets.setdefault((x, y), []).append(i)
        parts, area = {}, 0
        for tri in tris:
            a, b, c = (out[i] for i in tri)
            size = (b-a).cross(c-a)/2
            if size < 1e-8:
                continue
            area += size
            mid = [(a[k]+b[k]+c[k])/3 for k in (0, 1)]
            sources = [i for i in buckets.get((math.floor(mid[0]/cell), math.floor(mid[1]/cell)), ())
                       if cm.inside(mid, local[i])]
            _, key, mat, _ = min((regions[i] for i in [0]+sources), key=lambda r: r[0])
            parts.setdefault(key, []).append((tri, mat))
        expected = (self.hi[0]-self.lo[0])*(self.hi[1]-self.lo[1])
        require(abs(area-expected) < expected*1e-4, "Ground triangulation has a gap.")
        for key, found in parts.items():
            name, group, role, origin_xy, props = info[key]
            m, index, z0 = cm.Mesh(), {}, self.z(origin_xy)
            for tri, mat in found:
                for i in tri:
                    if i not in index:
                        index[i] = len(m.verts)
                        p = (out[i][0]+self.centre[0], out[i][1]+self.centre[1])
                        m.verts.append((p[0]-origin_xy[0], p[1]-origin_xy[1], self.z(p)-z0))
                m.faces.append(tuple(index[i] for i in tri))
                m.mats.append(mat)
            self.place(name, self.mesh(name, m, False), group, role, (*origin_xy, z0), **props)
        for key in info.keys()-parts.keys():
            if key[0] == "road":  # wholly under a square or another street
                name, group, role, xy, props = info[key]
                self.place(name, None, group, role, (*xy, self.z(xy)), **props)
                self.notes.append(f"{name} has no visible surface of its own.")

        # Timber base with a flat underside.
        corners = regions[0][3]
        self.bottom = min(map(self.z, corners))-max(2.5, self.radius*.025)
        z0 = self.z(self.centre)
        verts = [(p[0]-self.centre[0], p[1]-self.centre[1], z-z0)
                 for level in (0, 1) for p in corners for z in [self.z(p) if level else self.bottom]]
        m = cm.Mesh()
        m.add(verts, [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], "base")
        self.place("Model base", self.mesh("Model base", m, False), "Ground", "base", (*self.centre, z0))
        for name, p in self.nodes.items():
            empty = self.place(short(f"N {name}"), None, "Annotations", "node", (*p, self.z(p)), node=name)
            empty.empty_display_type, empty.empty_display_size = "PLAIN_AXES", 1.2

    def plots(self):
        walls = {d: f"wall_{i % 4+1}" for i, d in enumerate(sorted({p["district"] for p in self.plan["plots"]}))}
        folders = {}
        rings = [x["ring"] for x in self.plan["plots"]+[s for s in self.plan["sites"] if s["kind"] == "landmark"]]
        self.masses = [([sum(v[k] for v in r)/4 for k in (0, 1)], math.dist(r[0], r[2])/2, r) for r in rings]
        for d in walls:
            folders[d] = bpy.data.collections.new(short("Plots "+d))
            self.groups["Plots"].children.link(folders[d])
        for i, p in enumerate(self.plan["plots"]):
            c = [sum(v[k] for v in p["ring"])/4 for k in (0, 1)]
            turn = math.radians(p["outward_deg"]+90)
            local = [Matrix.Rotation(-turn, 2) @ Vector((v[0]-c[0], v[1]-c[1])) for v in p["ring"]]
            w, d = (max(v[k] for v in local)-min(v[k] for v in local) for k in (0, 1))
            below = max(0, p["base_z"]-min(map(self.z, p["ring"])))+.35
            _, _, top = cm.plot_heights(p, w, d)
            body = self.place(p["id"], self.mesh(p["id"], cm.plot_body(p, w, d, below, walls[p["district"]])),
                              folders[p["district"]], "plot", (*c, p["base_z"]), turn,
                              plot_id=p["id"], street=" to ".join(p["street"]), side=p["side"], district=p["district"],
                              use=p["use"], floors=p["floors"], roof=p["roof"], width_m=w, depth_m=d,
                              base_z_m=float(p["base_z"]), top_z_m=p["base_z"]+top, outward_deg=float(p["outward_deg"]))
            door = min(1.1, w*.35)
            digest = hashlib.sha256(p["id"].encode()).digest()[0]
            self.place(p["id"]+" facade", self.mesh(p["id"]+" facade", cm.plot_facade(p, w, d, door, digest, self.open_sides(i))),
                       folders[p["district"]], "facade", (0, 0, 0), parent=body, plot_id=p["id"])
            e = p["entrance"]
            spot = Matrix.Rotation(-turn, 2) @ Vector((e[0]-c[0], e[1]-c[1]))
            self.place(p["id"]+" entrance", self.mesh(p["id"]+" entrance", cm.entrance(door)),
                       folders[p["district"]], "entrance", (*spot, e[2]-p["base_z"]), parent=body, plot_id=p["id"])

    def open_sides(self, i):
        """Sides with at least 2.5 m clear of other masses, so windows are not drawn on party walls."""
        p = self.plan["plots"][i]
        right, back = direction(p["outward_deg"]+90, 0).xy, -direction(p["outward_deg"], 0).xy
        c = sum((Vector(v) for v in p["ring"]), Vector((0, 0)))/4
        span = {n: max(abs((Vector(v)-c).dot(n_)) for v in p["ring"]) for n, n_ in (("x", right), ("y", back))}
        free = []
        for side, axis, reach, half in (("rear", back, span["y"], span["x"]),
                                        ("left", -right, span["x"], span["y"]),
                                        ("right", right, span["x"], span["y"])):
            a, b = c+axis*(reach+.01), c+axis*(reach+2.5)
            zone = cm.strip(a, b, half*1.9)
            if not any(math.dist(c, m) < r+span["x"]+span["y"]+2.5 and cm.overlap(zone, ring)
                       for k, (m, r, ring) in enumerate(self.masses) if k != i):
                free.append(side)
        return free

    def landmarks(self):
        for i, s in enumerate(self.plan["sites"]):
            if s["kind"] != "landmark":
                continue
            ring = cm.ccw(s["ring"])
            c = [sum(p[k] for p in ring)/4 for k in (0, 1)]
            u = Vector((ring[1][0]-ring[0][0], ring[1][1]-ring[0][1]))
            w, d, turn = u.length, math.dist(ring[1], ring[2]), math.atan2(u.y, u.x)
            levels = [self.z(p) for p in ring]
            base = max(levels)
            name = short(f"S{i+1:02} {s['name']}")
            body = self.place(name, self.mesh(name, cm.landmark(w, d, s["height"], base-min(levels)+.35)),
                              "Sites", "landmark", (*c, base), turn, site_id=f"S{i+1:02}", site_name=s["name"],
                              kind="landmark", height_m=float(s["height"]), base_z_m=base)
            # The portal faces the closest point of any street.
            near = []
            for r in self.plan["roads"]:
                a, b = Vector(self.nodes[r["a"]]), Vector(self.nodes[r["b"]])
                t = max(0, min(1, (Vector(c)-a).dot(b-a)/(b-a).length_squared))
                near.append(a+(b-a)*t-Vector(c))
            v = Matrix.Rotation(-turn, 2) @ min(near, key=lambda n: n.length)
            if abs(v.x)/w > abs(v.y)/d:
                spot, face = Vector((math.copysign(w/2, v.x), 0)), math.copysign(math.pi/2, v.x)
            else:
                spot, face = Vector((0, math.copysign(d/2, v.y))), 0 if v.y < 0 else math.pi
            world = Matrix.Rotation(turn, 2) @ spot + Vector(c)
            head = min(3.4, s["height"]*.36)
            self.place(short(name, 50)+" entrance",
                       self.mesh(name+" entrance", cm.entrance(min(2.4, w*.3, d*.3), head, min(.5, w*.06, d*.06))), "Sites", "entrance",
                       (*spot, self.z(world)-base), face, parent=body, site_id=f"S{i+1:02}")

    def cues(self):
        """Sparse figures, lamps and benches. Kept off the walk line and in one switchable collection."""
        shared = {k: self.mesh(k, f()) for k, f in (("Person", cm.person), ("Lamp", cm.lamp), ("Bench", cm.bench))}
        nodes, count = self.nodes, {k: 0 for k in shared}
        route = [(Vector(nodes[a]), Vector(nodes[b])) for a, b in zip(self.plan["walk"]["nodes"], self.plan["walk"]["nodes"][1:])]
        roads = [(cm.ccw(r["ring"]), cm.strip(nodes[r["a"]], nodes[r["b"]], r["width"]*.6)) for r in self.plan["roads"]]

        def put(kind, p, turn=0.0, clear=1.2, avoid_roads=False):
            q = Vector(p)
            for a, b in route:
                t = max(0, min(1, (q-a).dot(b-a)/(b-a).length_squared))
                if (a+(b-a)*t-q).length < clear:
                    return
            if any(cm.inside(p, ring if avoid_roads else core, .2) for ring, core in roads):
                return
            count[kind] += 1
            self.place(f"{kind} {count[kind]:03}", shared[kind], "Scale cues", "cue", (*p, self.z(p)), turn)

        for i, r in enumerate(self.plan["roads"]):
            a, b, w = Vector(nodes[r["a"]]), Vector(nodes[r["b"]]), r["width"]
            u = (b-a).normalized()
            n, length = Vector((-u.y, u.x)), (b-a).length
            foot = min(3, w*.2)
            for k, along in enumerate((.32, .37, .68)):
                side = 1 if (i+k//2) % 2 else -1
                put("Person", tuple(a+u*length*along+n*side*(w/2-foot*(.35 if k != 1 else .6))), i+k)
            if w >= 5 and length > 12:
                for k in range(1, max(2, min(40, int(length/14)+1))):
                    along = length*k/max(2, min(40, int(length/14)+1))
                    put("Lamp", tuple(a+u*along+n*(1 if (i+k) % 2 else -1)*(w/2-.22)))
        for s in self.plan["sites"]:
            if s["kind"] != "square":
                continue
            ring = cm.ccw(s["ring"])
            o, u, v = Vector(ring[0]), Vector(ring[1])-Vector(ring[0]), Vector(ring[3])-Vector(ring[0])
            for k, (x, y) in enumerate(((.24, .74), (.29, .77), (.73, .27), (.8, .7), (.17, .3))):
                put("Person", tuple(o+u*x+v*y), k*1.3, 1.6)
            if min(u.length, v.length) > 6:
                turn = math.atan2(u.y, u.x)
                for x in (.2, .5, .8):
                    for edge, y in ((.9/v.length, 0), (1-.9/v.length, 1)):
                        put("Bench", tuple(o+u*x+v*edge), turn, 2, True)
        self.cue_count = count

    def cameras(self):
        for v in self.plan["walk"]["stops"]:
            data = bpy.data.cameras.new(v["id"])
            data.sensor_fit, data.sensor_width, data.lens = "HORIZONTAL", 36, v["lens_mm"]
            data.clip_start, data.clip_end, data.display_size = .05, self.radius*20, .6
            obj = self.place(short(f"{v['id']} toward {v['target']}"), data, "Cameras", "walk_camera", v["xyz_m"],
                             stop_id=v["id"], target=v["target"], at_m=float(v["at_m"]), yaw_deg=float(v["yaw_deg"]),
                             pitch_deg=float(v["pitch_deg"]))
            obj.rotation_euler = (math.radians(90+v["pitch_deg"]), 0, math.radians(v["yaw_deg"]-90))
        # Axonometric overview, fitted to the real extents.
        bpy.context.view_layer.update()
        data = bpy.data.cameras.new("Overview")
        obj = self.place("Overview", data, "Cameras", "overview", (0, 0, 0))
        look = direction(118, -40)
        turn = look.to_track_quat("-Z", "Y")
        right, up = turn @ Vector((1, 0, 0)), turn @ Vector((0, 1, 0))
        points = [o.matrix_world @ v.co for o in self.scene.objects
                  if o.type == "MESH" and o["role"] in ("base", "plot", "landmark") for v in o.data.vertices]
        xs, ys, zs = [p.dot(right) for p in points], [p.dot(up) for p in points], [p.dot(look) for p in points]
        self.scene.render.resolution_x, self.scene.render.resolution_y = 1920, 1200
        self.scene.render.resolution_percentage = 100
        data.type, data.sensor_fit = "ORTHO", "HORIZONTAL"
        data.ortho_scale = 1.07*max(max(xs)-min(xs), (max(ys)-min(ys))*1.6)
        obj.location = (right*(max(xs)+min(xs))/2+up*(max(ys)+min(ys))/2+look*(min(zs)-self.radius))
        obj.rotation_euler = turn.to_euler()
        data.clip_start, data.clip_end = .1, max(zs)-min(zs)+self.radius*6
        data.display_size = 3
        self.scene.camera = obj

    def annotations(self):
        """Street widths, names and the walk line. Shown in the viewport, left out of renders."""
        g = Vector((-self.grade[1], -self.grade[2], 1)).normalized()

        def text(name, body, p, along, size, role):
            x = Vector((*along, along[0]*self.grade[1]+along[1]*self.grade[2])).normalized()
            basis = Matrix((x, g.cross(x), g)).transposed()
            curve = bpy.data.curves.new(name, "FONT")
            curve.body, curve.size, curve.align_x, curve.align_y = body, size, "CENTER", "CENTER"
            curve.materials.append(self.materials["ink"])
            self.place(name, curve, "Annotations", role, (*p, self.z(p)+.06), basis)

        for i, r in enumerate(self.plan["roads"]):
            a, b, w = Vector(self.nodes[r["a"]]), Vector(self.nodes[r["b"]]), r["width"]
            u = (b-a).normalized()
            if u.x < -1e-6:
                u = -u
            n, mid, size = Vector((-u.y, u.x)), (a+b)/2, min(1.1, w*.14)
            m = cm.Mesh()
            pieces = [(-w/2, w/2, -.03, .03)]+[(s*w/2-.03, s*w/2+.03, -.4, .4) for s in (-1, 1)]
            for s0, s1, t0, t1 in pieces:
                quad = [n*s+u*t for s, t in ((s0, t0), (s0, t1), (s1, t1), (s1, t0))]
                m.add([(q.x, q.y, self.z(mid+q)-self.z(mid)) for q in quad], [(3, 2, 1, 0)], "ink")
            self.place(f"DIM R{i+1:02}", self.mesh(f"DIM R{i+1:02}", m, False), "Annotations", "dimension",
                       (*mid, self.z(mid)+.05), width_m=float(w))
            text(f"TXT R{i+1:02}", f"{r['a']} – {r['b']}   {w:.1f} m", tuple(mid+n*size*.9), u, size, "label")
        for i, s in enumerate(self.plan["sites"]):
            c = [sum(p[k] for p in s["ring"])/4 for k in (0, 1)]
            low = min(p[1] for p in s["ring"])
            text(f"TXT S{i+1:02}", s["name"], (c[0], low-1) if s["kind"] == "landmark" else c, (1, 0), 1.1, "label")
        curve = bpy.data.curves.new("Walk route", "CURVE")
        curve.dimensions, curve.bevel_depth = "3D", .06
        curve.materials.append(self.materials["figure"])
        line = curve.splines.new("POLY")
        route = self.plan["walk"]["nodes"]
        line.points.add(len(route)-1)
        for point, node in zip(line.points, route):
            p = self.nodes[node]
            point.co = (*p, self.z(p)+.1, 1)
        self.place("Walk route", curve, "Annotations", "route", (0, 0, 0), length_m=float(self.plan["walk"]["length_m"]))
        self.groups["Annotations"].hide_render = True

    def studio(self):
        scene, size = self.scene, self.radius*25
        m = cm.Mesh()
        m.add([(-size, -size, 0), (size, -size, 0), (size, size, 0), (-size, size, 0)], [(0, 1, 2, 3)], "table")
        self.place("Table", self.mesh("Table", m, False), "Studio", "table", (*self.centre, self.bottom-.02))
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy, sun.angle, sun.color = 3.0, math.radians(2.5), (1, .93, .84)
        obj = self.place("Sun", sun, "Studio", "light", (*self.centre, self.radius*2))
        obj.rotation_euler = direction(28, -43).to_track_quat("-Z", "Y").to_euler()
        world = bpy.data.worlds.new("Studio")
        if not world.node_tree:
            world.use_nodes = True
        shade = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
        if shade is None:
            shade = world.node_tree.nodes.new("ShaderNodeBackground")
            out = world.node_tree.nodes.new("ShaderNodeOutputWorld")
            world.node_tree.links.new(shade.outputs[0], out.inputs[0])
        shade.inputs[0].default_value, shade.inputs[1].default_value = (.76, .85, 1, 1), .55
        world.color = (.76, .85, 1)
        scene.world = world
        scene.render.engine = "CYCLES"
        scene.cycles.device, scene.cycles.samples, scene.cycles.seed = "CPU", 128, 0
        scene.cycles.use_denoising = True
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.exposure = 0
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = "//"
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "VIEW_3D":
                    area.spaces.active.clip_end = self.radius*20
                    area.spaces.active.region_3d.view_perspective = "CAMERA"

    def build(self):
        self.surfaces()
        self.plots()
        self.landmarks()
        self.cameras()
        self.cues()
        self.annotations()
        self.studio()


def verify(plan, digest):
    """Check the reopened file against the plan, never against the builder's own state."""
    scene = bpy.context.scene
    require(scene["plan_sha256"] == digest and json.loads(bpy.data.texts["plan.json"].as_string()) == plan,
            "The stored plan changed.")
    require(not bpy.data.libraries and not [i for i in bpy.data.images if i.source == "FILE"], "External data found.")
    bpy.context.view_layer.update()
    grade = plan["grade"]
    reach = max(abs(v) for x in plan["roads"]+plan["sites"]+plan["plots"] for p in x["ring"] for v in p)
    tol = max(.002, reach*2.5e-7)  # .blend coordinates are single precision
    roles = {}
    for o in bpy.data.objects:
        roles.setdefault(o.get("role"), []).append(o)

    # One tree of all physical geometry in world space. Annotations are left out.
    verts, faces, owner = [], [], []
    for o in scene.objects:
        if o.type == "MESH" and o["role"] != "dimension":
            n, m = len(verts), o.matrix_world
            verts += [m @ v.co for v in o.data.vertices]
            faces += [[n+i for i in f.vertices] for f in o.data.polygons]
            owner += [o["role"]]*len(o.data.polygons)
    tree = BVHTree.FromPolygons(verts, faces)

    def height(p):
        return grade[0]+p[0]*grade[1]+p[1]*grade[2]

    def corners(o, ring, name):
        pts = [(o.matrix_world @ v.co).xy for v in o.data.vertices]
        ring = cm.ccw(ring)
        require(all(min((Vector(c)-p).length for p in pts) < tol for c in ring) and
                all(cm.inside(p, ring, tol) for p in pts), f"{name} footprint moved.")

    def closed(o):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        ok = all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True) > 0
        bm.free()
        require(ok, f"{o.name} is not a closed solid.")

    def probe(p):
        # A ray exactly on a triangle seam can slip through, so look again a few millimetres away.
        for dx, dy in ((0, 0), (.003, .002), (-.002, .003)):
            where, normal, face, _ = tree.ray_cast(Vector((p[0]+dx, p[1]+dy, height(p)+1000)), Vector((0, 0, -1)))
            role = "nothing" if face is None else owner[face]
            if role not in ("base", "table", "nothing"):
                break
        return role, where.z if where else math.inf, normal

    plots = {o["plot_id"]: o for o in roles.get("plot", [])}
    doors = {o["plot_id"]: o for o in roles.get("entrance", []) if "plot_id" in o}
    require(len(roles.get("plot", [])) == len(plan["plots"]) == len(plots) == len(doors), "Plot count changed.")
    for p in plan["plots"]:
        o, name = plots[p["id"]], p["id"]
        require(o.name == name and all(o[k] == p[k] for k in ("use", "district", "side", "floors", "roof")),
                f"{name} metadata changed.")
        corners(o, p["ring"], name)
        closed(o)
        door = doors[name]
        require(door.parent == o and (door.matrix_world.translation-Vector(p["entrance"])).length < tol, f"{name} entrance moved.")
        front = (door.matrix_world.to_3x3() @ Vector((0, -1, 0)))
        require((front-direction(p["outward_deg"], 0)).length < 1e-4, f"{name} faces the wrong way.")
        zs = [(o.matrix_world @ v.co).z for v in o.data.vertices]
        require(abs(o.matrix_world.translation.z-p["base_z"]) < tol and abs(max(zs)-o["top_z_m"]) < tol and
                min(zs) < min(map(height, p["ring"])), f"{name} does not meet the ground.")
        require("roof_"+p["roof"] in [m.name for m in o.data.materials], f"{name} roof changed.")
    sites = {o["site_name"]: o for k in ("landmark", "square", "reserve") for o in roles.get(k, [])}
    require(len(sites) == len(plan["sites"]), "Site count changed.")
    for s in plan["sites"]:
        o = sites[s["name"]]
        corners(o, s["ring"], s["name"])
        if s["kind"] == "landmark":
            closed(o)
            top = max((o.matrix_world @ v.co).z for v in o.data.vertices)
            require(abs(top-max(map(height, s["ring"]))-s["height"]) < tol, f"{s['name']} height changed.")
            continue
        ring = cm.ccw(s["ring"])
        for i in range(7):
            for j in range(7):
                u, v = (i+.5)/7, (j+.5)/7
                p = [ring[0][k]+u*(ring[1][k]-ring[0][k])+v*(ring[3][k]-ring[0][k]) for k in (0, 1)]
                role, z, _ = probe(p)
                allowed = ("reserve",) if s["kind"] == "reserve" else ("square", "cue")
                require(role in allowed and (role == "cue" or abs(z-height(p)) < tol), f"{s['name']} is obstructed by {role}.")
    streets = {o["road_id"]: o for o in roles.get("street", [])}
    require(len(streets) == len(plan["roads"]), "Street count changed.")
    normal = Vector((-grade[1], -grade[2], 1)).normalized()
    for i, r in enumerate(plan["roads"]):
        require(abs(streets[f"R{i+1:02}"]["width_m"]-r["width"]) < 1e-6, "Street width changed.")
        a, b = plan["nodes"][r["a"]], plan["nodes"][r["b"]]
        for k in range(1, 10):
            for off in (-.48, 0, .48):
                p = [a[0]+(b[0]-a[0])*k/10, a[1]+(b[1]-a[1])*k/10]
                d = math.dist(a, b)
                p = [p[0]-(b[1]-a[1])/d*off*r["width"], p[1]+(b[0]-a[0])/d*off*r["width"]]
                role, z, n = probe(p)
                require(role in ("street", "junction", "square") or (off and role == "cue"), f"Street {r['a']} to {r['b']} is blocked by {role}.")
                require(role == "cue" or (abs(z-height(p)) < tol and (n-normal).length < 1e-3), "Street slope changed.")
    dims = {o.name: o for o in roles.get("dimension", [])}
    require(len(dims) == len(plan["roads"]) and len(roles.get("node", [])) == len(plan["nodes"]), "Annotations missing.")
    cams = {o["stop_id"]: o for o in roles.get("walk_camera", [])}
    stops = plan["walk"]["stops"]
    require(len(roles.get("walk_camera", [])) == len(stops) == len(cams), "Camera count changed.")
    for v in stops:
        m = cams[v["id"]].matrix_world
        axes = m.to_3x3()
        forward, up = axes @ Vector((0, 0, -1)), axes @ Vector((0, 1, 0))
        yaw, pitch = math.degrees(math.atan2(forward.y, forward.x)), math.degrees(math.asin(max(-1, min(1, forward.z))))
        require((m.translation-Vector(v["xyz_m"])).length < tol and abs((yaw-v["yaw_deg"]+180) % 360-180) < .01 and
                abs(pitch-v["pitch_deg"]) < .01 and up.z > 0 and abs((axes @ Vector((1, 0, 0))).z) < 1e-4,
                f"Camera {v['id']} convention changed.")
        require(abs(cams[v["id"]].data.lens-v["lens_mm"]) < 1e-3, f"Camera {v['id']} lens changed.")
    require(scene.camera and scene.camera["role"] == "overview" and scene.camera.data.type == "ORTHO" and
            len(roles.get("overview", [])) == 1, "Overview camera missing.")
    return dict(plots=len(plots), entrances=len(roles["entrance"]), streets=len(streets), junction_fills=len(roles.get("junction", [])),
                landmarks=len(roles.get("landmark", [])), squares=len(roles.get("square", [])),
                reserves=len(roles.get("reserve", [])), walk_cameras=len(cams), scale_cues=len(roles.get("cue", [])),
                objects=len(bpy.data.objects))


def publish(pairs):
    """Copy with exclusive creation. On failure remove only what this call created."""
    made = []
    try:
        for source, target in pairs:
            with open(source, "rb") as src, open(target, "xb") as dst:
                made.append(target)
                shutil.copyfileobj(src, dst)
    except BaseException:
        for target in made:
            target.unlink(missing_ok=True)
        raise


def main():
    require(bpy.app.background, "Run in background mode (-b). This script clears the open scene.")
    require("--" in sys.argv, "Pass plan.json NEW.blend after --.")
    parser = argparse.ArgumentParser(prog="blender_city.py", allow_abbrev=False)
    parser.add_argument("plan", type=Path)
    parser.add_argument("blend", type=Path)
    parser.add_argument("--render", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    require(not bpy.data.filepath, "Start without opening a .blend file.")
    outputs = [(args.blend.absolute(), ".blend")]+([(args.render.absolute(), ".png")] if args.render else [])
    for path, suffix in outputs:
        require(path.suffix.lower() == suffix, f"{path.name} must end in {suffix}.")
        require(path.parent.is_dir(), f"Folder does not exist: {path.parent}")
        require(not path.exists() and not path.is_symlink(), f"Refusing to replace {path}")
    plan, digest = read_plan(args.plan.absolute())
    with tempfile.TemporaryDirectory(prefix="create-city-") as folder:
        draft, image = Path(folder)/"city.blend", Path(folder)/"city.png"
        city = City(plan, digest)
        city.build()
        bpy.ops.wm.save_as_mainfile(filepath=str(draft), check_existing=False, compress=True)
        bpy.ops.wm.open_mainfile(filepath=str(draft), load_ui=False, use_scripts=False)
        report = verify(plan, digest)
        pairs = [(draft, outputs[0][0])]
        if args.render:
            bpy.context.scene.render.filepath = str(image)
            bpy.ops.render.render(write_still=True)
            require(image.is_file() and image.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "Render was not written.")
            pairs.append((image, outputs[1][0]))
        publish(pairs)
    print("CITY_OK "+json.dumps(dict(blend=str(outputs[0][0]), render=str(outputs[1][0]) if args.render else None,
                                     **report, notes=city.notes)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        print(f"CITY_ERROR {error}", file=sys.stderr)
        sys.exit(1)
