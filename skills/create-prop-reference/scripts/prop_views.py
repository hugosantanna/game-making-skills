"""Editable prop presets. Generate after the originals have been examined."""

SETS = ("full", "modeling", "study", "concept")
GROUPS = ("Form", "Detail", "State", "Use", "Source")
ROLES = ("form", "construction", "material", "scale", "use", "style")
RING = (0, 45, 90, 135, 180, -135, -90, -45)
CONVENTION = {
    "basis": "Nominal directions only. Fit each image to visible landmarks before modeling.",
    "azimuth": "0 front, +90 right, 180 back, −90 left. Name sides as seen in the front image.",
    "elevation": "0 level, positive above, negative below. In top view the front is at the bottom. "
                 "In bottom view the front is at the top.",
    "blender": "Front camera on −Y, right on +X, up +Z. The prop stays fixed."
}


def shot_list(scope, alternate=None):
    """Generation order keeps reference dependencies earlier than their consumers."""
    shots = []

    def add(key, group, guide, *refs, az=None, el=0):
        shot = dict(id=key, group=group, guide=guide, references=list(refs))
        if az is not None:
            shot["target"] = dict(azimuth_deg=az, elevation_deg=el)
        shots.append(shot)

    add("hero", "Form", "High front-left three-quarter. Establish the silhouette, upper surface, "
        "negative spaces and major joins in one view.", az=-45, el=30)
    if scope == "concept":
        return shots

    add("front", "Form", "Square to the front. Establish widths, offsets, part counts and the contact line.",
        "hero", az=0)
    add("right", "Form", "End view from the right. The front points to screen left. Check depth and protrusions.",
        "hero", "front", az=90)
    add("back", "Form", "Square to the back. The original right is now on screen left. Preserve asymmetries.",
        "hero", "front", "right", az=180)
    if scope in ("modeling", "full"):
        add("left", "Form", "End view from the left. The front points to screen right. Resolve any hidden fittings.",
            "hero", "front", "back", az=-90)
        for side, sign in (("right", 1), ("left", -1)):
            add("front-" + side, "Form", f"Halfway between front and {side}. "
                "Show the overlap at the near corner without looking down.",
                "hero", "front", side, az=45 * sign)
            add("rear-" + side, "Form", f"Halfway between back and {side}. "
                "Show how the far silhouette joins the near face. Keep the same part count.",
                "hero", "back", side, az=135 * sign)
        add("top", "Form", "Directly overhead. Front edge at the bottom, right side on screen right. "
            "Trace the full footprint with projections and openings.", "hero", "front", "back", az=0, el=90)
        add("bottom", "Form", "Directly underneath. Front edge at the top, right side on screen right. "
            "Hide the support surface. Resolve the underside, recesses and actual bearing edges.",
            "hero", "front", "top", az=0, el=-90)
        add("low", "Form", "Low rear-right three-quarter. Show the underside meeting the sides and "
            "the gap below overhangs, with the ground removed.", "hero", "rear-right", "bottom", az=135, el=-25)
    if scope == "modeling":
        return shots

    add("feature", "Detail", "Isolate the identifying feature. Include its edge and a neighboring landmark "
        "so it can be placed on the whole prop.", "hero", "front")
    if scope == "study":
        return shots
    add("join", "Detail", "Show how two parts meet or how the main form changes thickness. "
        "Make attachment, gaps and layer order legible.", "hero", "right")
    add("surface", "Detail", "Use soft raking light to show material grain, finish and one transition "
        "between exposed and sheltered surfaces.", "hero", "front")
    add("support", "Detail", "Show the contact patch, seat, suspension point or grip, including its attachment.",
        "hero", "bottom")
    add("in-use", "Use", "Show the prop in its intended setting. Make the load path and surrounding clearance "
        "visible. Use only the minimum context needed to show the interaction.", "hero", "front")
    if alternate:
        add("alternate", "State", "Match the hero camera. Change only the specified state. "
            "Keep the stationary parts aligned and expose the joint or interface.", "hero", "join")
    return shots


def source_id(ref):
    return ref.get("view", ref.get("id"))


def with_sources(brief, scope):
    """A source either fills a named view or remains a separate reference."""
    slots = {s["id"]: s for s in shot_list(scope, brief.get("alternate_state"))}
    supplied = []
    anchors = {}
    for ref in brief["references"]:
        key = source_id(ref)
        if "view" in ref:
            if key not in slots:
                raise ValueError(f"No {key} view in {scope}. Use id for a separate source")
            shot = slots.pop(key)
            shot["references"] = []
            shot["guide"] = ref["note"]
        else:
            if key in slots:
                raise ValueError(f"Source {key} collides with a planned view. Rename it or use view")
            shot = dict(id=key, group="Source", references=[], guide=ref["note"])
        supplied.append(shot)
        anchors.setdefault(ref["role"], key)

    # Keep the original form in the chain. Prefer the relevant close-up for a specific task.
    detail_roles = {"feature": "construction", "join": "construction", "support": "construction",
                    "surface": "material", "alternate": "use", "in-use": "use"}
    for key, shot in slots.items():
        roles = ["form"]
        if key == "hero":
            roles += ["construction", "material", "style", "scale"]
        elif key in detail_roles:
            roles += [detail_roles[key]]
        extra = [anchors[role] for role in roles if role in anchors]
        shot["references"] = list(dict.fromkeys(extra + shot["references"]))
    return supplied + list(slots.values())


FRAMING = {
    "Form": "Keep the entire outline in frame with a small margin. Restrained perspective and even diffuse light.",
    "Detail": "One native close-up. Preserve local texture scale. Keep enough of the adjacent form for orientation.",
    "State": "One complete object in the changed state with clearance around moving parts.",
    "Use": "One unobstructed view of the interaction. Keep the prop dominant.",
}


def make_prompt(brief, shot):
    """Describe the actual reference order without putting private filenames in prompts."""
    if shot["group"] == "Source":
        raise ValueError("A source needs an existing image, not a generation prompt")
    style = brief["style"]
    medium = ("Ultra-realistic product photography." if style["kind"] == "ultra-realistic"
              else "Keep the chosen medium, proportions, edge treatment and palette consistent.")
    roles = {source_id(ref): ref["role"] for ref in brief["references"]}
    refs = [f"Image {i} = {key} ({roles.get(key, 'approved design')})"
            for i, key in enumerate(shot["references"], 1)]
    target = shot.get("target")
    camera = ""
    if target:
        az, el = target["azimuth_deg"], target["elevation_deg"]
        if abs(el) == 90:
            camera = "Camera vertically " + ("above" if el > 0 else "below") + " the prop."
        else:
            side = "right" if az > 0 else "left"
            orbit = ("directly behind" if abs(az) == 180 else
                     f"{abs(az)} degrees toward the {side} as seen from the front" if az else "directly in front")
            height = f"{abs(el)} degrees " + ("above" if el > 0 else "below") + " level" if el else "level at mid-height"
            camera = f"Camera {orbit}, {height}."
        camera += " Move the camera only. Keep the object in its resting orientation."
    state = shot.get("state")
    if not state:
        if shot["group"] == "State":
            state = brief.get("alternate_state")
        elif shot["group"] != "Use":
            state = brief["rest_state"]
    size = brief.get("dimensions_cm") or {}
    lines = [
        f'{brief["name"]}. {brief["description"]}', medium + " " + style["direction"],
        "Front convention — " + brief["front"], "State — " + state if state else "",
        "Contact at rest — " + brief["contact"],
        "Dimensions in the resting state only — " + ", ".join(
            f"{axis} {value:g} cm" for axis, value in size.items()) if size else "",
        "Keep fixed — " + " / ".join(brief["identity"]),
        ". ".join(refs) + ". Use each for its listed role only." if refs else "",
        camera, shot["guide"], shot.get("framing", FRAMING[shot["group"]]),
        "Plain contrasting backdrop." if shot["group"] != "Use" else "",
        "One high-resolution image from one angle. Preserve handedness. No added labels, measurements or watermark.",
    ]
    return "\n".join(line for line in lines if line)
