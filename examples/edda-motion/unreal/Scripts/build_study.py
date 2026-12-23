"""Build Edda's UE 5.9 character study from a Blender export in a fresh project."""

import math
import json
from pathlib import Path
import unreal as u

V, R = u.Vector, u.Rotator
assets = u.EditorAssetLibrary
at = u.AssetToolsHelpers.get_asset_tools()
ed = u.get_editor_subsystem(u.UnrealEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = ed.get_editor_world()
matlib = u.MaterialEditingLibrary


def prop(obj, **args):
    for key, value in args.items():
        obj.set_editor_property(key, value)
    return obj


def load_asset(path):
    obj = assets.load_asset(path)
    if not obj:
        raise ValueError(path)
    return obj


def spawn(cls, name, point, rot=None):
    obj = actors.spawn_actor_from_class(cls, V(*point), rot or R())
    if not obj:
        raise RuntimeError(name)
    obj.set_actor_label(name)
    return obj


def aim(point, target):
    return u.MathLibrary.find_look_at_rotation(V(*point), V(*target))


def stage_light(name, point, target, power, width, height, temp, shadow=True):
    light = spawn(u.RectLight, name, point, aim(point, target))
    c = light.get_component_by_class(u.RectLightComponent)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    light.set_actor_location_and_rotation(V(*point), aim(point, target), False, True)
    prop(
        c,
        intensity_units=u.LightUnits.CANDELAS,
        intensity=float(power),
        attenuation_radius=720.0,
        source_width=float(width),
        source_height=float(height),
        temperature=float(temp),
        use_temperature=True,
        cast_shadows=shadow,
    )
    return light


root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
profile = json.loads((root / "Scripts/lighting.json").read_text("utf8"))
stage = "/Game/Studio"


def note(*items):
    u.log("Edda studio | " + " ".join(map(str, items)))


def save(obj):
    if not obj.get_path_name().startswith(stage + "/"):
        raise ValueError(obj.get_path_name())
    if not assets.save_loaded_asset(obj, only_if_is_dirty=False):
        raise RuntimeError("Save failed for " + obj.get_name())


def background(mat):
    wall = spawn(u.StaticMeshActor, "Paper", (0, -280, 110), R(roll=90.0))
    c = wall.get_component_by_class(u.StaticMeshComponent)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(load_asset("/Engine/BasicShapes/Plane"))
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(False)
    c.set_material(0, mat)
    wall.set_actor_scale3d(V(16, 16, 16))
    return wall


def get_components(part):
    return part.get_component_by_class(u.SkeletalMeshComponent)


def exposure(camera, ev):
    pp = camera.get_editor_property("post_process_settings")
    args = dict(
        auto_exposure_min_brightness=float(ev),
        auto_exposure_max_brightness=float(ev),
        auto_exposure_bias=0.0,
        motion_blur_amount=0.0,
        bloom_intensity=0.0,
        vignette_intensity=0.22,
        ambient_occlusion_intensity=profile["ao"],
        ambient_occlusion_radius=6.0,
    )
    for k, v in args.items():
        prop(pp, **{"override_" + k: True, k: v})
    prop(camera, post_process_settings=pp)


def acquire():
    path = root / "SourceArt/Motion.glb"
    if not path.is_file():
        raise FileNotFoundError(path)
    dest = "/Game/Edda"
    if assets.does_directory_exist(dest):
        raise FileExistsError(dest)
    note("Importing", path)
    task = prop(
        u.AssetImportTask(),
        filename=str(path.resolve()),
        destination_path=dest,
        automated=True,
        save=True,
        replace_existing=False,
    )
    at.import_asset_tasks([task])
    out = assets.list_assets(dest, recursive=True, include_folder=False)
    if not out:
        raise RuntimeError("Import returned no assets")
    note("Imported", dest, len(out))


def make_parts():
    global parts, rootpath, actions
    rootpath = "/Game/Edda/Motion"
    parts = []
    actions = {}
    for path in assets.list_assets(
        rootpath + "/SkeletalMeshes", recursive=True, include_folder=False
    ):
        obj = load_asset(path)
        if isinstance(obj, u.SkeletalMesh):
            actor = spawn(u.SkeletalMeshActor, obj.get_name(), (0, 0, 0))
            c = get_components(actor)
            c.set_mobility(u.ComponentMobility.MOVABLE)
            c.set_skeletal_mesh_asset(obj)
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            c.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
            c.set_update_animation_in_editor(True)
            prop(
                c,
                visibility_based_anim_tick_option=u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
            )
            parts.append(actor)
            note(
                "Mesh",
                obj.get_name(),
                c.get_num_bones(),
                actor.get_actor_bounds(False),
                c.get_socket_location("Head"),
            )
        if isinstance(obj, u.AnimSequence):
            key = obj.get_name().removeprefix("Motion")
            actions[key] = obj
            note("Clip", key, obj.get_play_length())
    if not parts or not actions:
        raise ValueError(rootpath)
    note(
        "Assembled",
        [
            (
                p.get_actor_label(),
                [str(x) for x in get_components(p).get_material_slot_names()],
            )
            for p in parts
        ],
    )

    for name, duration in [("FaceStudy", 9.6), ("HeadTurn", 6.0)]:
        if (
            name not in actions
            or abs(actions[name].get_play_length() - duration) > 0.0001
        ):
            raise ValueError(f"Expected {name} with a duration of {duration}s")
    face = next(
        get_components(a)
        for a in parts
        if get_components(a).get_material_index("Eyes") >= 0
    )
    targets = set(map(str, face.get_skeletal_mesh_asset().get_all_morph_target_names()))
    curves = set(
        map(
            str,
            u.AnimationLibrary.get_animation_curve_names(
                actions["FaceStudy"], u.RawCurveTrackTypes.RCT_FLOAT
            ),
        )
    )
    required = {"Blink_L", "Blink_R", "Smile_L", "Smile_R"}
    if not required.issubset(targets & curves):
        raise ValueError(
            f"Imported morphs or curves are incomplete: {targets}, {curves}"
        )


def surfaces(version="01"):
    global floor

    def custom(name, code, is_floor):
        directory = "/Game/Studio"
        path = directory + "/" + name
        if assets.does_asset_exist(path):
            return load_asset(path)
        obj = at.create_asset(name, directory, u.Material, u.MaterialFactoryNew())
        prop(obj, two_sided=True)
        if not is_floor:
            prop(obj, shading_model=u.MaterialShadingModel.MSM_UNLIT)
        expr = matlib.create_material_expression
        pos = expr(obj, u.MaterialExpressionTextureCoordinate, -850, 0)

        def link(formula, prop_id, shift=0):
            f = expr(obj, u.MaterialExpressionCustom, -550, shift)
            pin = u.CustomInput()
            prop(pin, input_name="PointUV")
            prop(
                f,
                description="Studio paper",
                code=formula,
                output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
                inputs=[pin],
            )
            assert matlib.connect_material_expressions(pos, "", f, "PointUV")
            assert matlib.connect_material_property(f, "", prop_id)

        link(code, u.MaterialProperty.MP_EMISSIVE_COLOR)
        if is_floor:
            link(
                "float2 p = (PointUV - 0.5) * 1600.; return 0.46*exp(-dot(p,p)/4500.)*float3(1.,.98,.96);",
                u.MaterialProperty.MP_BASE_COLOR,
                220,
            )
            rough = expr(obj, u.MaterialExpressionConstant, -370, 430)
            prop(rough, r=1.0)
            matlib.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
            spec = expr(obj, u.MaterialExpressionConstant, -370, 580)
            prop(spec, r=0.0)
            matlib.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)
        matlib.recompile_material(obj)
        return obj

    paper = custom(
        "Wash" + version,
        """
float2 p = (PointUV - .5) * 1600.;
float halo=exp(-dot(p,p)/45500.);
return float3(12.2,14.0,15.4)+float3(9.6,8.4,7.8)*halo;
""",
        False,
    )
    ground = custom(
        "Ground" + version,
        """
float2 p = (PointUV - .5) * 1600.;
float radius=dot(p,p);
float2 foot=float2(abs(p.x) - 12.7, p.y);
float contact=exp(-pow(abs(foot.x)/5.35,2.8)-pow(abs(foot.y)/13.4,3.6));
float pool=exp(-radius/1660.);
float soft=exp(-dot(foot,foot)/213.);
return float3(19.6,20.5,21.3)*max(0.,1.0 - 0.32*pool - 0.24*soft - 0.56*contact);
""",
        True,
    )
    save(paper)
    save(ground)
    background(paper)
    floor = spawn(u.StaticMeshActor, "Ground", (0, 1, -0.055))
    c = floor.get_component_by_class(u.StaticMeshComponent)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(load_asset("/Engine/BasicShapes/Plane"))
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(False)
    floor.set_actor_scale3d(V(16, 16, 16))
    floor.get_component_by_class(u.StaticMeshComponent).set_material(0, ground)


def complexion(version, config):
    label = "Skin" + version
    directory = "/Game/Studio"
    path = directory + "/" + label
    if assets.does_asset_exist(path):
        m = load_asset(path)
    else:
        m = at.create_asset(label, directory, u.Material, u.MaterialFactoryNew())
        kind = getattr(
            u.MaterialShadingModel, config.get("kind", "MSM_SUBSURFACE_PROFILE")
        )
        prop(m, shading_model=kind)
        matlib.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
        matlib.set_material_usage(m, u.MaterialUsage.MATUSAGE_MORPH_TARGETS)

        def expr(cls, x, y, **props):
            return prop(matlib.create_material_expression(m, cls, x, y), **props)

        def output(node, name, channel=""):
            assert matlib.connect_material_property(
                node, channel, getattr(u.MaterialProperty, "MP_" + name)
            )

        def connect(node, channel, dst, pin):
            assert matlib.connect_material_expressions(node, channel, dst, pin)

        tex = expr(
            u.MaterialExpressionTextureSample,
            -1000,
            -60,
            texture=load_asset(rootpath + "/Textures/Skin"),
        )
        tint = expr(
            u.MaterialExpressionConstant3Vector,
            -1000,
            260,
            constant=u.LinearColor(*config["tint"], 1.0),
        )
        base = expr(u.MaterialExpressionMultiply, -610, 10)
        connect(tex, "RGB", base, "A")
        connect(tint, "", base, "B")
        output(base, "BASE_COLOR")
        output(
            expr(u.MaterialExpressionConstant, -260, 130, r=config["spec"]), "SPECULAR"
        )
        output(
            expr(u.MaterialExpressionConstant, -260, 235, r=config["rough"]),
            "ROUGHNESS",
        )
        if config.get("strength", 0) > 0.0:
            normal = expr(
                u.MaterialExpressionTextureSample,
                -1000,
                470,
                texture=load_asset(rootpath + "/Textures/Skin_relief"),
                sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
            )
            blend = expr(
                u.MaterialExpressionLinearInterpolate,
                -630,
                600,
                const_alpha=config["strength"],
            )
            up = expr(
                u.MaterialExpressionConstant3Vector,
                -1000,
                790,
                constant=u.LinearColor(0.0, 0.0, 1.0, 1.0),
            )
            connect(normal, "RGB", blend, "B")
            connect(up, "", blend, "A")
            output(blend, "NORMAL")
        if kind == u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE:
            output(
                expr(
                    u.MaterialExpressionConstant, -260, 350, r=config.get("mask", 0.73)
                ),
                "OPACITY",
            )
        else:
            output(
                expr(
                    u.MaterialExpressionConstant3Vector,
                    -260,
                    420,
                    constant=u.LinearColor(0.61, 0.29, 0.17, 1.0),
                ),
                "SUBSURFACE_COLOR",
            )
        matlib.recompile_material(m)
    save(m)
    for actor in parts:
        c = get_components(actor)
        idx = c.get_material_index("Skin")
        if idx >= 0:
            c.set_material(idx, m)
    note("Skin", version)


def grade(camera, settings):
    pp = camera.get_editor_property("post_process_settings")
    for key, values in settings.items():
        val = u.Vector4(*values) if isinstance(values, list) else float(values)
        prop(pp, **{"override_" + key: True, key: val})
    prop(camera, post_process_settings=pp)


SHOTS = [
    ("Facial motion", 0, 288, 14.96, 112.0, 151.2, 155.9, 4.0),
    ("Whole character", 288, 480, 16.65, 499.0, 84.55, 112.0, 2.0),
    ("Portrait rotation", 480, 672, 15.88, 112.0, 151.4, 155.9, 4.0),
]


def still_camera(shot, reference):
    name, _, _, lens, dist, target_z, camera_z, y = shot
    pos = (0.0, dist + y, camera_z)
    rot = aim(pos, (0.0, y, target_z))
    camera = spawn(u.CameraActor, name, pos, rot)
    c = camera.get_component_by_class(u.CameraComponent)
    prop(
        c,
        aspect_ratio=0.75,
        constrain_aspect_ratio=True,
        field_of_view=lens,
        post_process_blend_weight=1.0,
        post_process_settings=reference,
    )
    return camera


def turn_track(binding, is_floor):
    movement = binding.add_track(u.MovieScene3DTransformTrack)
    section = movement.add_section()
    section.set_range(0, 672)
    channels = section.get_all_channels()
    # Sequencer applies the default scale even when only yaw is keyed.
    scale = 16.0 if is_floor else 1.0
    for ch, initial in zip(
        channels,
        (
            0.0,
            1.0 if is_floor else 0.0,
            -0.055 if is_floor else 0.0,
            0.0,
            0.0,
            0.0,
            scale,
            scale,
            scale,
        ),
    ):
        ch.set_default(initial)
    for frame in [0, *range(288, 673)]:
        if frame < 288:
            yaw = 0.0
        else:
            yaw = -360.0 * (frame - 288) / 192
        rad = math.radians(yaw)
        pivot = 1.0 if frame < 480 else 4.0
        pairs = [(5, yaw)]
        if not is_floor:
            pairs.extend(
                [(0, math.sin(rad) * pivot), (1, (1.0 - math.cos(rad)) * pivot)]
            )
        for index, value in pairs:
            channels[index].add_key(
                u.FrameNumber(frame),
                float(value),
                interpolation=u.MovieSceneKeyInterpolation.LINEAR,
            )


def add_performance(seq, actor, take, end, rest):
    parent = seq.add_possessable(actor)
    if rest:
        turn_track(parent, False)
    bind = seq.add_possessable(get_components(actor))
    bind.set_parent(parent)
    track = bind.add_track(u.MovieSceneSkeletalAnimationTrack)
    for start, stop, hold in (
        [(0, 288, False), (288, end, True)] if rest else [(0, end, False)]
    ):
        section = track.add_section()
        section.set_range(start, stop)
        params = section.params
        params.animation = take
        params.force_custom_mode = True
        if hold:
            res = seq.get_tick_resolution()
            params.end_frame_offset = u.FrameNumber(
                round(res.numerator / res.denominator * 287 / 30.0)
            )
        section.params = params


def timeline(path, cameras, turn=False):
    directory, name = path.rsplit("/", 1)
    if assets.does_asset_exist(path):
        raise FileExistsError(path)
    seq = at.create_asset(name, directory, u.LevelSequence, u.LevelSequenceFactoryNew())
    seq.set_display_rate(u.FrameRate(30, 1))
    seq.set_playback_start(0)
    end = 180 if turn else 672
    seq.set_playback_end(end)
    seq.set_view_range_start(-0.1)
    seq.set_view_range_end(end / 30.0 + 0.1)
    for actor in parts:
        add_performance(
            seq, actor, actions["HeadTurn" if turn else "FaceStudy"], end, not turn
        )
    if not turn:
        turn_track(seq.add_possessable(floor), True)
    cuts = seq.add_track(u.MovieSceneCameraCutTrack)
    for cam_obj, shot in zip(cameras, [("Head turn", 0, 180)] if turn else SHOTS):
        bind = seq.add_possessable(cam_obj)
        sec = cuts.add_section()
        sec.set_camera_binding_id(seq.get_binding_id(bind))
        sec.set_range(shot[1], shot[2])
    note("Timeline", path, end, [p.get_display_name() for p in seq.get_bindings()])
    return seq


def materials():
    for key, params in profile["materials"].items():
        inst = at.create_asset(
            "MI_" + key,
            stage,
            u.MaterialInstanceConstant,
            u.MaterialInstanceConstantFactoryNew(),
        )
        matlib.set_material_instance_parent(
            inst, load_asset(rootpath + "/Materials/" + key)
        )
        for name, value in params.items():
            if isinstance(value, list):
                matlib.set_material_instance_vector_parameter_value(
                    inst, name, u.LinearColor(*value, 1.0)
                )
            else:
                matlib.set_material_instance_scalar_parameter_value(
                    inst, name, float(value)
                )
        matlib.update_material_instance(inst)
        save(inst)
        for actor in parts:
            c = get_components(actor)
            index = c.get_material_index(key)
            if index >= 0:
                c.set_material(index, inst)
    complexion("Daylight", profile["skin"])


def build():
    global world
    if not (root / "EddaStudy.uproject").is_file():
        raise RuntimeError("Use the example project")
    if assets.does_directory_exist(stage) or assets.does_directory_exist("/Game/Edda"):
        raise FileExistsError("Use a fresh copy. Existing assets are never replaced.")
    if not levels.new_level(stage + "/L_Edda"):
        raise RuntimeError("Cannot create a new study map")
    world = ed.get_editor_world()
    note("Engine", u.SystemLibrary.get_engine_version(), "World", world.get_path_name())
    acquire()
    make_parts()
    surfaces()
    materials()
    for name, (point, target, power, width, height, temp, mirror, shadows) in profile[
        "lights"
    ].items():
        light = stage_light(
            name, point, target, power, width, height, temp, bool(shadows)
        )
        prop(
            light.get_component_by_class(u.RectLightComponent),
            specular_scale=float(mirror),
        )
    hero = spawn(u.CameraActor, "Temporary settings", (0, 100, 150))
    ref = hero.get_component_by_class(u.CameraComponent)
    exposure(ref, profile["exposure"])
    grade(ref, profile["grade"])
    settings = ref.get_editor_property("post_process_settings")
    cameras = [still_camera(s, settings) for s in SHOTS]
    neck = still_camera(
        ("Head turn", 0, 180, 17.88, 112.0, 151.0, 155.9, 4.0), settings
    )
    actors.destroy_actor(hero)
    film = timeline(stage + "/LS_EddaStudy", cameras)
    head = timeline(stage + "/LS_HeadTurn", [neck], True)
    save(film)
    save(head)
    playback = spawn(u.LevelSequenceActor, "Edda Vale", (0, 0, 0))
    playback.set_sequence(film)
    opts = playback.get_editor_property("playback_settings")
    opts.auto_play = True
    opts.loop_count = u.MovieSceneSequenceLoopCount(value=-1)
    prop(playback, playback_settings=opts)
    # Keep the default game pawn behind all three lenses, clear of the boots.
    spawn(u.PlayerStart, "Behind cameras", (0, 800, 115), R(yaw=-90.0))
    ed.set_level_viewport_camera_info(
        V(-58, 223, 131), aim((-58, 223, 131), (0, 0, 104))
    )
    actors.set_selected_level_actors([])
    if not levels.save_current_level():
        raise RuntimeError("Study map was not saved")
    note("BUILD COMPLETE")


if __name__ == "__main__":
    build()
