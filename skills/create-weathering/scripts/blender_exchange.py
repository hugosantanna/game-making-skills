"""Export a temporary, local Unreal inspection set from a saved weather study.

Run in a separate Blender background process. This does not modify the .blend.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import tempfile

import bpy
import bmesh
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from weather_plan import need


def palette(ob, shared):
    """Flatten private test-set materials to RGBA per corner, preserving seams."""
    mesh = ob.data
    # Reproject the simplified inspection copy, since newly collapsed edges
    # can have identical UV coordinates. Preserve the authored Blender UVs.
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bmesh.ops.dissolve_degenerate(bm,dist=.000002,edges=list(bm.edges))
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bm.to_mesh(mesh)
    finally:
        bm.free()
    mesh.update()
    slots = []
    for mat in mesh.materials:
        color, rough = (.4,.4,.4), .68
        if mat:
            color = mat.diffuse_color[:3]
            if mat.node_tree:
                bs = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"),None)
                if bs:
                    color = bs.inputs["Base Color"].default_value[:3]
                    rough = bs.inputs["Roughness"].default_value
        slots.append((*color,rough))
    need(slots, "Missing display materials on "+ob.name)
    faces = np.empty(len(mesh.polygons),dtype="i4")
    count = np.empty_like(faces)
    mesh.polygons.foreach_get("material_index",faces)
    mesh.polygons.foreach_get("loop_total",count)
    rgba = np.asarray(slots,dtype="f4")[np.repeat(faces,count)]
    layer = mesh.color_attributes.new(name="Weather",type="BYTE_COLOR",domain="CORNER")
    layer.data.foreach_set("color",rgba.ravel())
    mesh.color_attributes.active_color = layer
    mesh.materials.clear()
    mesh.materials.append(shared)
    mesh.polygons.foreach_set("material_index",np.zeros_like(faces))
    # These preview materials sample only vertex colour. Each face gets a
    # local UV basis aligned to its longest edge, with a consistent winding.
    # A face split here is cheap compared with losing tangents on fine stems.
    need(np.all(count==3),"Triangulation failed on "+ob.name)
    pos = np.empty(len(mesh.vertices)*3,"f4")
    idx = np.empty(len(mesh.loops),"i4")
    mesh.vertices.foreach_get("co",pos)
    mesh.loops.foreach_get("vertex_index",idx)
    xyz=pos.reshape(-1,3)[idx].reshape(-1,3,3).astype("f8")
    edges=np.roll(xyz,-1,axis=1)-xyz
    order=np.linalg.norm(edges,axis=2).argmax(axis=1)
    row=np.arange(len(xyz))
    x0=xyz[row,order]
    u=xyz[row,(order+1)%3]-x0
    width=np.linalg.norm(u,axis=1)
    need(np.all(width>1e-8),"Zero edge in "+ob.name)
    u/=width[:,None]
    v=xyz[row,(order+2)%3]-x0
    h=np.linalg.norm(np.cross(u,v),axis=1)
    need(np.all(h>1e-10),"Zero area in "+ob.name)
    uv=np.zeros((len(xyz),3,2),"f4")
    uv[row,(order+1)%3,0]=1.
    uv[row,(order+2)%3,0]=(u*v).sum(1)/width
    uv[row,(order+2)%3,1]=np.maximum(h/width,1e-3)
    layer=mesh.uv_layers.active or mesh.uv_layers.new(name="Preview")
    layer.data.foreach_set("uv",uv.ravel())
    mesh.update()
    # A pair of opposed faces can share a UV endpoint and cancel the tangent.
    # Isolate only affected triangles, then check the actual exported frame.
    for attempt in range(4):
        mesh.calc_tangents(uvmap=layer.name)
        try:
            bad=np.zeros(len(xyz),bool)
            values=np.empty((len(mesh.loops),3),"f4")
            for field in ("normal","tangent","bitangent"):
                mesh.loops.foreach_get(field,values.ravel())
                norm=np.einsum("ij,ij->i",values,values)
                bad|=((norm<.01)|~np.isfinite(norm)).reshape(-1,3).any(1)
        finally:
            mesh.free_tangents()
        if not bad.any():
            break
        affected=np.flatnonzero(bad)
        sequence=np.arange(len(affected))
        # A rounded tip's interpolated normal may be parallel to the longest
        # edge. Use its own face normal and a rotated chart on that tiny tip.
        for face in affected:
            mesh.polygons[int(face)].use_smooth=False
        uv[affected]=uv[affected] @ np.array([[.80,.60],[-.60,.80]],dtype="f4")
        uv[affected,:,0]+=2+2*(sequence[:,None]%24)
        uv[affected,:,1]+=2+2*(sequence[:,None]//24)+attempt
        layer.data.foreach_set("uv",uv.ravel())
        mesh.update()
    else:
        raise ValueError("Could not resolve tangent seams on "+ob.name)


def write_fbx(path, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    result = bpy.ops.export_scene.fbx(
        filepath=str(path),use_selection=True,object_types={"MESH"},bake_anim=False,
        use_custom_props=False,mesh_smooth_type="FACE",use_triangles=True,
        use_mesh_modifiers=False,use_tspace=True,colors_type="LINEAR",prioritize_active_color=True,
        axis_forward="-Z",axis_up="Y",path_mode="STRIP",apply_unit_scale=True)
    need("FINISHED" in result and path.stat().st_size>1000,"Could not write "+path.name)


def simplify(objects, fraction):
    # Work only in this throwaway Blender process. The master stays untouched.
    before = sum(len(obj.data.loop_triangles) for obj in objects)
    retained=[]
    if fraction<1:
        for obj in objects:
            mod=obj.modifiers.new("Inspection density", "DECIMATE")
            mod.ratio=fraction
            mod.use_collapse_triangulate=True
        deps=bpy.context.evaluated_depsgraph_get()
        reduced=[]
        for obj in objects:
            data=bpy.data.meshes.new_from_object(obj.evaluated_get(deps),depsgraph=deps)
            # Evaluated meshes may contain temporary custom data. Strip it,
            # then validate again before retaining a lower resolution copy.
            data.validate(clean_customdata=True)
            data.update()
            if (len(data.polygons)<4 or not data.materials or data.validate()
                    or not data.uv_layers or len(data.loop_triangles)>=len(obj.data.loop_triangles)):
                retained.append(obj.name)
                reduced.append(obj.data)
                bpy.data.meshes.remove(data)
            else:
                reduced.append(data)
        for obj,data in zip(objects,reduced):
            obj.modifiers.clear()
            obj.data=data
    total=sum(len(o.data.loop_triangles) for o in objects)
    return dict(requested_fraction=fraction,source_triangles=before,exported_triangles=total,retained_full=retained)


def export(folder, context, fraction):
    scene = bpy.context.scene
    need(scene.get("weather_state") and "SW_Ground" in scene.objects,"Open a saved weather scene.")
    p = json.loads(bpy.data.texts["SW_weather.json"].as_string())
    manifest = json.loads(bpy.data.texts["SW_manifest.json"].as_string())
    state = scene["weather_state"]
    need(state in p["states"],"Inconsistent scene state.")
    ground = scene.objects["SW_Ground"]
    need(ground.matrix_world.is_identity,"Use the original local space.")
    for tex in ground.data.materials[0].node_tree.nodes:
        if tex.type != "TEX_IMAGE":
            continue
        need(tex.label in ("albedo","physical","normal") and tex.image.packed_file,
             "Expected the three original packed ground maps.")
        name = tex.label+".png"
        data = tex.image.packed_file.data
        need(sha256(data).hexdigest()==manifest["sha256"][state+"/"+name],"Map changed: "+name)
        (folder/name).write_bytes(data)
    need(all((folder/(x+".png")).is_file() for x in ("physical","albedo","normal")), "Missing road textures.")
    # Keep the FBX free of local texture dependencies and per-scatter material slots.
    ground.data.materials.clear()
    ground.data.materials.append(bpy.data.materials.new("Ground"))
    write_fbx(folder/"Ground.fbx",[ground])
    details = [scene.objects[d["id"]] for d in p["details"]]
    context_meshes = [scene.objects["SW_Study_set"]] if context and "SW_Study_set" in scene.objects else []
    budget = simplify(details,fraction)
    mat = bpy.data.materials.new("Palette")
    for ob in details+context_meshes:
        palette(ob,mat)
    budget["exported_triangles"]=sum(len(o.data.loop_triangles) for o in details)
    if details:
        write_fbx(folder/"Details.fbx",details)
    if context_meshes:
        write_fbx(folder/"Backdrop.fbx",context_meshes)
    cameras = {}
    for cam in scene.objects:
        if cam.type == "CAMERA" and cam.name.startswith("SW_") and cam.data.type=="PERSP" and "target_m" in cam:
            cameras[cam.name[3:]] = dict(eye_m=list(cam.location),target_m=list(cam["target_m"]),
                                        hfov=math.degrees(cam.data.angle_x))
    need("player" in cameras and "reverse" in cameras,"Expected the comparison cameras.")
    files = {path.name: sha256(path.read_bytes()).hexdigest() for path in sorted(folder.iterdir())}
    report = {"format":"street-weathering-inspection/1","street":p["street"]["name"],
              "source":manifest["sha256"]["weather.json"],"state":state,
              "length_m":p["street"]["length_m"],"width_m":p["street"]["width_m"],
              "detail_count":len(details),"detail_budget":budget,"cameras":cameras,"sha256":files}
    (folder/"inspection.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n",encoding="utf8")
    print("WEATHER_EXCHANGE",state,len(details),list(files),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--no-backdrop",action="store_true")
    parser.add_argument("--detail-ratio",type=float,default=1.,
                        help="Preview simplification of props only, 0.05 to 1.0")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    need(bpy.app.background,"Use a fresh Blender background process.")
    need(args.study.is_file() and args.study.suffix==".blend","Expected a Blender master.")
    need(not args.folder.exists() and not args.folder.is_symlink(),"Use a fresh exchange folder.")
    args.folder.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(args.study.resolve()),load_ui=False,use_scripts=False)
    with tempfile.TemporaryDirectory(dir=args.folder.parent) as temp:
        stage = Path(temp)/"export"
        stage.mkdir()
        need(.05 <= args.detail_ratio <= 1,"Set --detail-ratio from 0.05 to 1.")
        export(stage, not args.no_backdrop, args.detail_ratio)
        need(not args.folder.exists(),"Destination appeared during export.")
        stage.rename(args.folder)


if __name__ == "__main__":
    main()
