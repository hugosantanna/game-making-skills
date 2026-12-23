"""A removable test set for reading the street surface, plus a matching-stage adapter."""
import math
import random

import bpy
import bmesh
from mathutils import Vector

from weather_plan import need


def replace_paving(d):
    """Keep an existing stage, trimming only its temporary paving in this copy."""
    scene = bpy.context.scene
    guide, paving = (scene.objects.get(s) for s in ("GUIDE_clear_route","SET_paving"))
    need(guide and paving and not scene.get("weather_state"), "Expected a fresh street-life scene.")
    need(d.get("source_phase") and scene.get("street_name") == d["name"] and
         scene.get("street_phase") == d["source_phase"], "Street name or phase differs.")
    length, width = d["length_m"], d["width_m"]
    need(abs(guide.dimensions.x-length)<.005 and abs(guide.dimensions.y-d["clear_m"])<.005
         and abs(paving.dimensions.y-width)<.08, "Wrong footprint for this street.")
    need(abs(d["slope_pct"]) < .001 and d["crown_cm"] <= 2, "A flat stage needs a flat grade and low crown.")
    for shop in d["shops"]:
        door = scene.objects.get("DOOR_"+shop["id"])
        need(door and abs(door.location.x - shop["door"]) < .01 and
             (door.location.y > 0) == (shop["side"]=="left"), "Frontage mismatch "+shop["id"])
        anchor = shop.get("anchor")
        if anchor and anchor.get("phase") == d.get("source_phase"):
            ob = scene.objects.get(anchor["id"])
            need(ob and ob.get("street_id")==anchor["id"] and
                 math.hypot(ob.matrix_world.translation.x-anchor["x"],
                            ob.matrix_world.translation.y-anchor["y"])<.006,
                 "The work station moved. Rebuild the stage and weather brief for "+shop["id"]+".")
    # A matching phase and street name are insufficient if the artist has
    # rearranged the market since the weather package was built.
    for ob in scene.objects:
        if not ob.get("street_id"):
            continue
        corners = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        need(any(all(x0-.001 <= v.x <= x1+.001 and y0-.001 <= v.y <= y1+.001
                     for v in corners) for x0,x1,y0,y1 in d.get("occupied",[])),
             "The stage footprint changed at "+ob.name+". Rebuild the weather brief.")
    need(not paving.modifiers and paving.matrix_world.is_identity, "Expected unmodified stage paving.")
    bm = bmesh.new()
    try:
        bm.from_mesh(paving.data)
        for x in (0., length):
            bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                                   dist=.00001, plane_co=(x,0,0), plane_no=(1,0,0))
        remove = [f for f in bm.faces if 0.00001 < f.calc_center_median().x < length-.00001]
        need(remove, "No paving inside measured area.")
        bmesh.ops.delete(bm, geom=remove, context='FACES')
        bm.to_mesh(paving.data)
        paving.data.update()
    finally:
        bm.free()


def color(code):
    v = [int(code[k:k+2],16)/255 for k in (0,2,4)]
    return tuple(c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4 for c in v)


def lighting(scene, group):
    # A warm break in overcast skies, held constant across the three moisture states.
    scene.world = bpy.data.worlds.new("SW_Sky")
    world = scene.world
    if world.node_tree is None:
        world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    out = next(n for n in nodes if n.type=="OUTPUT_WORLD")
    bg = nodes.new("ShaderNodeBackground")
    tex = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    wash = nodes.new("ShaderNodeValToRGB")
    wash.color_ramp.elements[0].color = (1.07,1.22,1.44,1)
    wash.color_ramp.elements[1].color = (.38,.66,1.18,1)
    bg.inputs[1].default_value = .97
    links.new(tex.outputs["Normal"], sep.inputs[0])
    links.new(sep.outputs["Z"], wash.inputs[0])
    links.new(wash.outputs[0], bg.inputs[0])
    links.new(bg.outputs[0], out.inputs["Surface"])
    sun = bpy.data.lights.new("Break in cloud", "SUN")
    sun.energy, sun.angle, sun.color = 3.05, math.radians(4), (1.,.815,.59)
    ob = bpy.data.objects.new("SW_Sun", sun)
    group.objects.link(ob)
    ob.location = (7.1,3.4,6.9)
    ob.rotation_euler = Vector((-7.1,-3.4,-6.9)).to_track_quat("-Z","Y").to_euler()
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = .25


def add_context(d, height, group):
    """All backdrop meshes are a schematic lighting rig, separate from the deliverable."""
    rng = random.Random(d["seed"])
    length, half = d["length_m"], d["width_m"]/2
    walls = ["D7C4A3","BF9C75","BCAC93","BB805F","C9AA88","A9967D"]
    stones = ["867465","96826E","AC9A81","998C77","988170","AA9678"]
    wood = ["593F2C","6D4F37","70533D","866849","74573B"]
    canvas = ["9E392B","93672F","496B66","D4B886","80523F"]
    verts, faces, ids = [], [], []
    mats = {}
    def mat(c):
        if c not in mats:
            m = bpy.data.materials.new("Set_"+c)
            if m.node_tree is None:
                m.use_nodes = True
            base = color(c)
            m.diffuse_color = base+(1.,)
            nodes, links = m.node_tree.nodes, m.node_tree.links
            bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
            bsdf.inputs["Base Color"].default_value = m.diffuse_color
            bsdf.inputs["Roughness"].default_value = .79
            coord = nodes.new("ShaderNodeTexCoord")
            noise = nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 7.
            noise.inputs["Detail"].default_value = 6.
            ramp = nodes.new("ShaderNodeValToRGB")
            for e, k, p in zip(ramp.color_ramp.elements,(.40,1.3),(.24,.78)):
                e.position, e.color = p, tuple(ch*k for ch in base)+(1.,)
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = .43
            bump.inputs["Distance"].default_value = .009
            links.new(coord.outputs["Object"],noise.inputs[0])
            links.new(noise.outputs["Fac"],ramp.inputs[0])
            links.new(noise.outputs["Fac"],bump.inputs["Height"])
            links.new(bump.outputs[0],bsdf.inputs["Normal"])
            links.new(ramp.outputs[0],bsdf.inputs["Base Color"])
            mats[c] = (len(mats),m)
        return mats[c][0]
    def block(c, x, y, bottom, a, b, h, tilt=0):
        n = len(verts)
        for k in (0,1):
            for u,v in ((-1,-1),(1,-1),(1,1),(-1,1)):
                verts.append((x+u*a*.5,y+v*b*.5,bottom+k*h+v*tilt*.5))
        for q in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            faces.append(tuple(n+v for v in q))
            ids.append(mat(c))
    def extension(a, b, fixed, outer, along_x):
        # Pick up the measured edge, including the crown, where a road meets
        # the flat test set. Keep distant mock paving out of the study mesh.
        steps=max(2,math.ceil((b-a)*20))
        start=len(verts)
        def point(v,t):
            return (v,t) if along_x else (t,v)
        for i in range(steps+1):
            v=a+(b-a)*i/steps
            x,y=point(v,fixed)
            z=height(x,y)
            toe=height((a+b)/2,fixed) if along_x else height(fixed,0.)
            u,w=point(v,outer)
            verts.extend(((x,y,z-.0005),(u,w,toe-.008)))
        forward=(outer>fixed)==along_x
        for i in range(steps):
            j=start+2*i
            q=(j,j+2,j+3,j+1)
            faces.append(q if forward else q[::-1])
            ids.append(mat("887763" if along_x else "887359"))
    def worn_sill(x, y, sign, z):
        # A shallow dished tread with the wear concentrated on the approach side.
        n = len(verts)
        steps = 23
        for i in range(steps):
            u = -1+2*i/(steps-1)
            dish = .026*d["feet"]*math.exp(-((u-.035)/.51)**2)
            for v,level in ((-.245,-.13),(-.245,.11-dish),(-.215,.142-dish),
                            (.245,.142-.32*dish),(.245,-.13)):
                verts.append((x+.76*u,y+sign*v,z+level))
        def face(q):
            faces.append(tuple(q) if sign>0 else tuple(q)[::-1])
            ids.append(mat("B4A48A"))
        for i in range(steps-1):
            for k in range(5):
                a,b=n+5*i+k,n+5*i+(k+1)%5
                face((a,a+5,b+5,b))
        face(range(n,n+5))
        face(reversed(range(n+5*(steps-1),n+5*steps)))
    for side, s in (("left",1),("right",-1)):
        cuts = sorted(d["crossings"])
        streetedge = lambda y: s*(half+y)
        def gap(x):
            return next((b for a,b in cuts if a-.0001 <= x < b-.0001),None)
        for a,b in cuts:
            extension(a,b,streetedge(0),streetedge(4.9),True)
            block("A69579",(a+b)/2,streetedge(4.7),height((a+b)/2,s*half)-.6,b-a,.3,5)
        x = -4.
        while x<length+4:
            if gap(x) is not None:
                x = gap(x)
                continue
            stop = min([a for a,b in cuts if a>x]+[length+4])
            w = min(rng.uniform(.45,.97),stop-x)
            if w>.02:
                z = height(x+w/2,s*half)
                block(rng.choice(stones),x+w/2,streetedge(.182),z-.14,w-.009,.39,
                      .218+rng.uniform(-.01,.012))
            x += w
        doors = sorted([shop["door"] for shop in d["shops"] if shop["side"]==side])
        spans = list(zip([-4.]+[b for a,b in cuts],[a for a,b in cuts]+[length+4]))
        for a,b in spans:
            positions = [x for x in doors if a<x<b]
            x = a+2.
            while x < b-1.:
                if all(abs(x-other)>3.65 for other in positions):
                    positions.append(x)
                x += 4.55
            positions.sort()
            if not positions:
                positions = [(a+b)/2]
            edges = [a]+[(u+v)/2 for u,v in zip(positions,positions[1:])]+[b]
            for j,door in enumerate(positions):
                l, r = edges[j:j+2]
                w, mid = r-l, (l+r)/2
                z = height(door,s*half)
                top = rng.uniform(4.6,7.7)
                block(rng.choice(walls),mid,streetedge(1.43),z-.31,w-.003,2,top+.31)
                block("76634F",mid,streetedge(.393),z-.24,w,.105,1.01)
                for row in range(3):
                    x = l
                    while x < r-.03:
                        a1 = min(r-x,rng.uniform(.32,.81))
                        block(rng.choice(stones),x+a1/2,streetedge(.337),z+.053+.24*row,
                              a1-.012,rng.uniform(.103,.16),.225)
                        x += a1
                block("76553A",mid,streetedge(.344),z+2.9,w,.22,.16)
                block("814735",mid,streetedge(.68),z+top-.1,w,2.1,.17,.39*s)
                for i in range(max(1,round(w/1.57))):
                    u = l+(i+.5)*w/max(1,round(w/1.57))
                    block("2D2521",u,streetedge(.405),z+3.47,.84,.08,1.18)
                    for k in (-1,1):
                        block(rng.choice(wood),u+.527*k,streetedge(.30),z+3.45,.21,.12,1.23)
                    block(rng.choice(stones),u,streetedge(.254),z+3.36,1.12,.38,.11)
                if min(door-l,r-door)<.71:
                    continue
                block("382C24",door,streetedge(.211),z+.075,1.29,.136,2.21)
                for k in range(7):
                    block(rng.choice(wood),door+(k-3)*.157,streetedge(.144),z+.13,.15,.069,2.08)
                for k in (-1,1):
                    block("493425",door+k*.628,streetedge(.172),z+.072,.115,.23,2.24)
                block("A99678",door,streetedge(.146),z+2.302,1.57,.41,.189)
                worn_sill(door,streetedge(.145),s,z)
                for level in (.36,1.89):
                    block("463D31",door,streetedge(.089),z+level,1.06,.052,.066)
                if rng.random()<.68:
                    shade = rng.choice(canvas)
                    wide = min(w*.73,2.64)
                    block(shade,door,streetedge(-.18),z+2.655,wide,1.19,.037,s*.358)
                    for k in range(12):
                        block(shade if k%4 else "C2AC83",door+wide*((k+.5)/12-.5),streetedge(-.766),
                              z+2.302+rng.uniform(-.019,.017),wide/12-.003,.045,.183)
                    for k in (-1,1):
                        block("4F3E2B",door+k*wide*.44,streetedge(-.177),z+2.605,.065,1.28,.052,s*.375)
    for end in (-4,length+4):
        h0=height(end,0)
        start=len(verts)
        block("A79375",end,0,-.4,.38,2*half+2,5.15)
        block("483528",end,0,-.2,.47,2.07,2.91)
        for side in (-1,1):
            block("857363",end,side*1.16,-.28,.69,.28,3.013)
            block("8C795F",end,side*1.16,2.64,.78,.39,.22)
            block("332922",end,side*2.29,1.42,.48,.82,1.17)
            for k in range(6):
                block(rng.choice(wood),end,side*(.088+k*.166),-.13,.53,.158,2.71)
            for level in (.44,2.13):
                block("493F36",end,side*.54,level,.59,.86,.079)
        block("AB967C",end,0,2.85,.79,2.97,.261)
        block("724B33",end,0,3.32,.63,2*half+2,.18)
        block("864930",end,0,4.78,1.03,2*half+2,.21)
        for idx in range(start,len(verts)):
            x,y,z=verts[idx]
            verts[idx]=(x,y,z+h0)
        extension(-half,half,0 if end<0 else length,end,False)
    mesh = bpy.data.meshes.new("SW_Backdrop")
    mesh.from_pydata(verts,[],faces)
    for _,m in mats.values():
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", ids)
    mesh.update()
    obj = bpy.data.objects.new("SW_Study_set",mesh)
    group.objects.link(obj)
    mod = obj.modifiers.new("Soften test set edges","BEVEL")
    mod.width, mod.segments = .012, 2
    mod.use_clamp_overlap = False
