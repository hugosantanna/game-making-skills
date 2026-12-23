"""One-shot commandlet. Import an inspection set into its new private Unreal project."""
import json
import math
from pathlib import Path
import sys

import unreal as ue

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from unreal_study import PROJECT, MARKER, inspect, digest, require

DEST = "/Game/Study"
LIB = ue.MaterialEditingLibrary
EDIT = ue.EditorAssetLibrary


def props(obj, **values):
    for k, v in values.items():
        obj.set_editor_property(k, v)
    return obj


def check_session():
    cmd = ue.SystemLibrary.get_command_line().lower()
    require("-run=pythonscript" in cmd and "-allowcommandletrendering" in cmd and "-renderoffscreen" in cmd
            and "-nullrhi" not in cmd, "Use the offscreen Python commandlet on a disposable project.")
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.get_project_file_path())).resolve()
    root = project.parent
    require(project.name == PROJECT+".uproject" and (root/MARKER).is_file(),
            "Only a private project created by unreal_study.py can run this check.")
    marker = json.loads((root/MARKER).read_text(encoding="utf8"))
    require(marker["project"] == digest(project) and list(root.glob("*.uproject")) == [project],
            "The project file changed.")
    require(not (root/"Content").is_symlink() and not any((root/"Content").rglob("*.uasset"))
            and not any((root/"Content").rglob("*.umap")), "Start from an empty study project.")
    exchange = Path(marker["exchange"])
    require(digest(exchange/"inspection.json") == marker["manifest"],"Exchange changed since preparation.")
    doc = inspect(exchange)
    out = root/"Frames"
    out.mkdir(exist_ok=False)
    return out, exchange, doc, marker["width"]


def load_file(path, mesh=False):
    task = props(ue.AssetImportTask(),filename=str(path),automated=True,save=True,
                 replace_existing=False,destination_path=DEST,destination_name=path.stem)
    if mesh:
        ui = props(ue.FbxImportUI(),automated_import_should_detect_type=False,
                   import_as_skeletal=False,import_mesh=True,import_materials=False,
                   import_textures=False,import_animations=False,
                   mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH)
        props(ui.static_mesh_import_data,combine_meshes=True,auto_generate_collision=False,
              generate_lightmap_u_vs=False,convert_scene=True,convert_scene_unit=True,
              transform_vertex_to_absolute=True,import_uniform_scale=1.,
              vertex_color_import_option=ue.VertexColorImportOption.REPLACE)
        props(ui.static_mesh_import_data,
              normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        props(task,options=ui,factory=ue.FbxFactory())
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    cls = ue.StaticMesh if mesh else ue.Texture2D
    results = [x for x in task.get_objects() if isinstance(x, cls)]
    require(len(results)==1,"Expected one "+path.name+" object, got "+str(len(results)))
    return results[0]


def material(name, textures=None):
    mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, DEST, ue.Material, ue.MaterialFactoryNew())
    require(mat is not None, "Failed to make "+name)
    mp = ue.MaterialProperty
    def link(node, pin, pin_type):
        require(LIB.connect_material_property(node,pin,pin_type),"Unconnected "+str(pin_type))
    if textures:
        kind = ue.MaterialSamplerType
        for i, (key, sampler, pin, output) in enumerate((
                ("albedo",kind.SAMPLERTYPE_COLOR,"RGB",mp.MP_BASE_COLOR),
                ("physical",kind.SAMPLERTYPE_MASKS,"R",mp.MP_ROUGHNESS),
                ("normal",kind.SAMPLERTYPE_NORMAL,"RGB",mp.MP_NORMAL))):
            node = LIB.create_material_expression(mat,ue.MaterialExpressionTextureSample,-450,-240+i*270)
            props(node,texture=textures[key],sampler_type=sampler)
            link(node,pin,output)
    else:
        node = LIB.create_material_expression(mat,ue.MaterialExpressionVertexColor,-320,0)
        link(node,"",mp.MP_BASE_COLOR)
        link(node,"A",mp.MP_ROUGHNESS)
    errors = LIB.recompile_material(mat)
    require(not errors,name+" failed to compile "+str(errors))
    require(EDIT.save_loaded_asset(mat,False),"Cannot save "+name)
    return mat


def texture_set(exchange):
    result = {}
    cmp = ue.TextureCompressionSettings
    for name,mode in (("albedo",cmp.TC_DEFAULT),("physical",cmp.TC_MASKS),("normal",cmp.TC_NORMALMAP)):
        tex = load_file(exchange/(name+".png"))
        # Apply once so the editor does not begin a new async texture build
        # for each property while the previous update is still pending.
        tex.set_editor_properties(dict(compression_settings=mode,srgb=(name=="albedo"),
            never_stream=True,flip_green_channel=(name=="normal"),
            address_x=ue.TextureAddress.TA_CLAMP,address_y=ue.TextureAddress.TA_CLAMP))
        require(EDIT.save_loaded_asset(tex,False),"Cannot save "+name)
        result[name] = tex
    return result


def spawn(cls,pos=(0,0,0),pitch=0.,yaw=0.):
    actor = ue.get_editor_subsystem(ue.EditorActorSubsystem).spawn_actor_from_class(
            cls,ue.Vector(*pos),ue.Rotator(roll=0.,pitch=pitch,yaw=yaw))
    require(actor is not None, "Spawn failed "+str(cls))
    return actor


def bounds_cm(mesh):
    bounds = mesh.get_bounds()
    return dict(centre=[round(getattr(bounds.origin,a),3) for a in "xyz"],
                extents=[round(getattr(bounds.box_extent,a),3) for a in "xyz"])


def placement(mesh,mat,label):
    actor = spawn(ue.StaticMeshActor)
    actor.set_actor_label(label)
    component = actor.static_mesh_component
    component.set_static_mesh(mesh)
    component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    for idx in range(max(1,component.get_num_materials())):
        component.set_material(idx,mat)
    return actor


def sky_radiance(target):
    """Generate a small neutral, overcast lighting reference in Radiance RGBE."""
    from math import pi, sin, cos, exp, frexp
    width, height = 256,128
    with target.open("xb") as stream:
        stream.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 128 +X 256\n")
        for j in range(height):
            lat = pi*(.5-(j+.5)/height)
            z = sin(lat)
            scan = bytearray()
            for i in range(width):
                lon = 2*pi*(i+.5)/width
                t = min(1.,max(0.,z*7+.2))
                arc = .58+.20*sin(4*lon+3*lat)+.12*sin(9*lon-5*lat)
                glow = exp(-((z-.45)/.26)**2)*max(0.,cos(lon-.68))**6
                high=(.51+.24*arc+1.05*glow,.67+.26*arc+.94*glow,.93+.27*arc+.76*glow)
                rgb=[a+(b-a)*t for a,b in zip((.085,.071,.048),high)]
                scale,exponent = frexp(max(rgb))
                scale *= 256/max(rgb)
                scan.extend([int(c*scale) for c in rgb]+[128+exponent])
            # Four channel runs. Literal blocks keep the encoding unambiguous.
            stream.write(bytes((2,2,width//256,width%256)))
            for channel in range(4):
                row=scan[channel::4]
                for i in range(0,width,64):
                    stream.write(b"\x40"+row[i:i+64])


def environment():
    # Some offscreen commandlets do not tick enough to update the sky capture.
    # Give reflections and shadowed faces the same independent ambient source.
    path=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir()))/"StudySky.hdr"
    sky_radiance(path)
    task=props(ue.AssetImportTask(),filename=str(path),automated=True,save=True,
               replace_existing=False,destination_path=DEST,destination_name="T_InspectionSky")
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    cubes=[t for t in task.get_objects() if isinstance(t,ue.TextureCube)]
    require(len(cubes)==1, "This editor needs HDR cubemap import for the light rig.")
    cube=cubes[0]
    volume=spawn(ue.PostProcessVolume)
    settings=props(volume.get_editor_property("settings"),
                   ambient_cubemap=cube,override_ambient_cubemap_intensity=True,
                   ambient_cubemap_intensity=.087,override_ambient_occlusion_intensity=True,
                   ambient_occlusion_intensity=.9,override_screen_space_reflection_intensity=True,
                   screen_space_reflection_intensity=65.)
    props(volume,unbound=True,settings=settings)
    return cube


def light_rig():
    sun = spawn(ue.DirectionalLight,(0,0,900),-41.,154.)
    key = sun.get_component_by_class(ue.DirectionalLightComponent)
    key.set_intensity(1.46)
    key.set_light_color(ue.LinearColor(1.,.84,.63,1.))
    props(key,atmosphere_sun_light=True,light_source_angle=3.5)
    spawn(ue.SkyAtmosphere)
    sky = spawn(ue.SkyLight,(0,0,450)).get_component_by_class(ue.SkyLightComponent)
    sky.set_mobility(ue.ComponentMobility.MOVABLE)
    cube=environment()
    props(sky,source_type=ue.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.set_cubemap(cube)
    sky.set_intensity(.052)
    sky.recapture_sky()
    fill = spawn(ue.DirectionalLight,(0,0,900),-55.,-33.)
    bounce = fill.get_component_by_class(ue.DirectionalLightComponent)
    bounce.set_intensity(.44)
    bounce.set_light_color(ue.LinearColor(.64,.79,1.,1.))
    props(bounce,atmosphere_sun_light=False,cast_shadows=False)


def shot(world,out,cam,name,width):
    x,y,z = cam["eye_m"]
    a,b,c = cam["target_m"]
    yaw = math.degrees(math.atan2(y-b,a-x))
    pitch = math.degrees(math.atan2(c-z,math.hypot(b-y,a-x)))
    position = (100*x,-100*y,100*z)
    actor = spawn(ue.SceneCapture2D,position,pitch,yaw)
    actor.set_actor_label(name)
    comp = actor.capture_component2d
    rt = ue.RenderingLibrary.create_render_target2d(world,width,round(width*9/16),
                                                    ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    props(comp,texture_target=rt,capture_every_frame=False,capture_on_movement=False,
          always_persist_rendering_state=True,
          capture_source=ue.SceneCaptureSource.SCS_FINAL_COLOR_LDR,fov_angle=cam["hfov"])
    for _ in range(4):
        comp.capture_scene()
    ue.RenderingLibrary.export_render_target(world,rt,str(out),name+".png")
    f = out/(name+".png")
    with f.open("rb") as saved:
        header=saved.read(24)
    require(f.is_file() and f.stat().st_size>3000 and header[:8]==b"\x89PNG\r\n\x1a\n",
            "Empty capture "+name)
    require(int.from_bytes(header[16:20],"big")==width and
            int.from_bytes(header[20:24],"big")==round(width*9/16),
            "The captured frame size changed: "+name)
    props(comp,texture_target=None)
    ue.get_editor_subsystem(ue.EditorActorSubsystem).destroy_actor(actor)
    return dict(position_cm=position,pitch=pitch,yaw=yaw,hfov=cam["hfov"],sha256=digest(f))


def main():
    out,exchange,doc,width = check_session()
    world = ue.EditorLoadingAndSavingUtils.new_blank_map(False)
    require(world,"Cannot start empty inspection map.")
    for command in ("Interchange.FeatureFlags.Import.FBX 0","r.TextureStreaming 0",
                    "r.EyeAdaptationQuality 0","r.ScreenPercentage 100","r.MotionBlurQuality 0",
                    "r.AntiAliasingMethod 1","r.FXAA.Quality 5"):
        ue.SystemLibrary.execute_console_command(world,command)
    ue.log("WEATHER_IMPORT "+doc["street"])
    roadmat = material("M_WetRoad",texture_set(exchange))
    detailmat = material("M_Palette")
    geometry = {}
    for key in ("Ground","Details","Backdrop"):
        f = exchange/(key+".fbx")
        if f.name not in doc["sha256"]:
            continue
        mesh = load_file(f,True)
        geometry[key] = bounds_cm(mesh)
        ue.log("WEATHER_MESH "+key+" "+str(geometry[key]))
        placement(mesh,roadmat if key=="Ground" else detailmat,key)
    b = geometry["Ground"]
    require(abs(b["centre"][0]-doc["length_m"]*50)<.5 and abs(b["centre"][1])<.5
            and abs(b["extents"][0]-doc["length_m"]*50)<.5
            and abs(b["extents"][1]-doc["width_m"]*50)<.5,
            "The imported street has a scale or axis mismatch. Inspect the FBX settings.")
    light_rig()
    level = DEST+"/Comparison"
    require(ue.EditorLoadingAndSavingUtils.save_map(world,level),"Could not save study map.")
    cameras = {name:shot(world,out,cam,name,width) for name,cam in doc["cameras"].items()}
    require(len({cam["sha256"] for cam in cameras.values()})==len(cameras),
            "Two views are identical. Inspect the render targets and cameras.")
    report = dict(state=doc["state"],source=doc["source"],static_meshes=geometry,
                  width_px=width,height_px=round(width*9/16),detail_count=doc["detail_count"],
                  detail_budget=doc.get("detail_budget"),
                  cameras=cameras,level=level,engine=ue.SystemLibrary.get_engine_version(),
                  limits="Private visual check only. No collision, navigation, streaming or play test.")
    (out/"inspection-result.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    ue.log("WEATHER_CAPTURE "+str(out))


if __name__ == "__main__":
    main()
