"""Editable starting points for a biped. Adapt the exported shots to the brief."""

SETS = ("full", "modeling", "study", "portrait")
GROUPS = ("Source", "Head", "Body", "Detail", "Expression", "Motion")
RING = (0, 45, 90, 135, 180, -135, -90, -45)
SIDES = (("right", 1), ("left", -1))


def shot_list(scope):
    shots = []
    head = ["head-front"]
    body = head + ["body-front"]

    def add(key, group, guide, references, azimuth=None, elevation=0):
        item = dict(id=key, group=group, guide=guide, references=references)
        if azimuth is not None:
            item["target"] = dict(azimuth_deg=azimuth, elevation_deg=elevation)
        shots.append(item)

    add("head-front", "Head", "Front, neutral jaw, level eyes, straight gaze. Read both ears, hairline and chin.", [], 0)
    if scope != "portrait":
        add("body-front", "Body", "Front, balanced low A stance, relaxed separate fingers, level hips and both soles flat.", head, 0)

    sides = SIDES[:1] if scope == "study" else SIDES
    for side, sign in sides:
        direction = f"Camera on the character's {side}. Nose points toward screen {side}."
        add(f"head-profile-{side}", "Head",
            f"{direction} Strict profile. One eye visible. Read brow, lips, jaw and back of skull. Do not mirror markings.",
            head if sign > 0 else head + ["head-profile-right"], 90 * sign)
        if scope != "study":
            add(f"head-three-quarter-{side}", "Head",
                f"{direction} Halfway between front and profile. Keep both eyes visible. Show cheek projection.",
                head + [f"head-profile-{side}"], 45 * sign)
    if scope == "portrait":
        return shots

    for side, sign in sides:
        add(f"body-profile-{side}", "Body",
            f"Strict {side}-side profile. Nose and toes point screen {side}. Match neutral stance and head level.",
            body + [f"head-profile-{side}"], 90 * sign)
    add("body-back", "Body", "Straight rear, same low A, same heel spacing. Show seams, fasteners and heel shapes.", body, 180)
    if scope in ("modeling", "full"):
        add("head-back", "Head", "Rear. Show ear height, hair mass, nape and collar. Keep the face hidden.",
            head + ["body-back", "head-profile-right"], 180)
        for side, sign in SIDES:
            add(f"head-rear-{side}", "Head",
                f"Rear three-quarter from the {side}. Halfway from profile to back. Show near ear, back of jaw and nape.",
                head + [f"head-profile-{side}", "head-back"], 135 * sign)
            add(f"body-three-quarter-{side}", "Body",
                f"Front three-quarter from the {side}. Nose and toes point screen {side}. Show depth and layer overlap.",
                body + [f"body-profile-{side}", f"head-three-quarter-{side}"], 45 * sign)
            add(f"body-rear-{side}", "Body",
                f"Rear three-quarter from the {side}. Show back construction, near shoulder, side seam and heel.",
                body + ["body-back", f"body-profile-{side}", f"head-rear-{side}"], 135 * sign)

        profiles = head + ["head-profile-right", "head-profile-left"]
        add("head-high", "Head", "Look down from the front. Read hairline, brow depth, upper eyelids and nose bridge.",
            profiles, 0, 35)
        add("head-low", "Head", "Look up from the front. Read nostrils, lower lip, underside of jaw and chin-to-neck transition.",
            profiles, 0, -25)
        add("head-crown", "Head", "Overhead. Show entire hair footprint. Forehead at bottom of frame, nape at top.",
            head + ["head-back", "head-profile-right"], 0, 90)
        add("body-high", "Body", "Look down from in front. Read shoulder breadth, collar opening and boot tops.",
            body + ["body-profile-right"], 0, 25)
        add("body-back-high", "Body", "Look down from behind. Show how shoulders, back layers and equipment overlap.",
            body + ["body-back", "head-back"], 180, 25)
        add("body-low", "Body", "Low frontal angle. Read hem depth, sleeve openings, jaw and boot silhouette.",
            body + ["head-low", "body-profile-right"], 0, -10)
    if scope == "modeling":
        return shots
    if scope == "full":
        add("collar", "Detail", "From base of ears to upper chest. Show neckline, material thickness and shoulder construction.", body)
        add("waist", "Detail", "Lower ribs to upper thighs. Show layer order, attachments, closures and clearance for hip flexion.", body)
        add("foot-side", "Detail", "Right foot in true side view, planted. Include ankle, toe, heel, ground and fastening.", body)
        add("foot-sole", "Detail", "Right foot lifted, underside facing lens. Include whole sole, wear and heel edge.", body + ["foot-side"])
    add("hand-back", "Detail", "Back of relaxed anatomical right hand. Show individual fingers, thumb, nails, wrist and cuff.", body)
    if scope == "full":
        add("hand-palm", "Detail", "Palm of the same right hand open. Show thumb base, finger pads, joints and cuff.", body + ["hand-back"])
        add("blink", "Expression", "Same front portrait, both eyelids gently closed. Relaxed brow and mouth.", head)
        add("jaw-open", "Expression", "Same front portrait, speaking a quiet open vowel. Show jaw travel without a smile.", head)
        add("smile", "Expression", "Same front portrait, natural smile. Show cheek rise, eyelid compression and lip corners.", head)
        add("idle", "Motion", "Quiet standing three-quarter, weight on right foot, soft left knee. Show the resting silhouette.", body)

    side_view = body + ["body-profile-right"]
    add("walk-contact", "Motion",
        "Side view walking screen right. Right heel just landing, left toe trailing, left arm forward. Show both contacts.", side_view)
    if scope == "full":
        add("walk-passing", "Motion",
            "Same side view. Right foot flat under weight, left knee swinging through, left foot clear of ground.", side_view)
        add("walk-opposite", "Motion",
            "Same side view. Left heel just landing, right toe trailing, right arm forward. Show both contacts.", side_view)
        add("reach", "Motion",
            "Three-quarter standing reach above eye level with right arm. Show shoulder rotation and opposite weight shift.", body)
        add("grip", "Detail",
            "Right hand grasping a simple handle appropriate to the role. Show thumb opposition, pressure and wrist angle.",
            body + ["hand-back"])
        add("crouch", "Motion",
            "Three-quarter working squat with planted feet. Show knee folds, hip bend, balance and layer clearance.", body)
    return shots


FRAMING = {
    "Head": "Entire head and tops of shoulders, with room around the hair and visible silhouette.",
    "Body": "Include the full silhouette with small margins. Match the neutral body scale.",
    "Detail": "One tight material and construction study. Include the adjacent joint for scale.",
    "Expression": "Match the neutral front head crop, lighting and camera. Only the facial action changes.",
    "Motion": "Show the whole figure, support surface and free space around the limbs.",
    "Source": "Use the supplied source. Preserve its original framing.",
}


def make_prompt(brief, shot):
    style = brief["style"]
    if style["kind"] == "ultra-realistic":
        medium = "Ultra-realistic natural photograph. True material texture, no beauty retouching."
    else:
        medium = "Maintain the chosen art style, proportions, line, texture and palette at every scale."
    refs = ", ".join(f"image {i} = {name}" for i, name in enumerate(shot["references"], 1))
    target = shot.get("target")
    camera = ""
    if target:
        az, el = target["azimuth_deg"], target["elevation_deg"]
        side = "right" if az > 0 else "left"
        orbit = {0: "directly in front", 180: "directly behind"}.get(az, f"{abs(az)} degrees from front on the character's {side}")
        height = "above" if el > 0 else "below"
        elevation = f"{abs(el)} degrees {height} level" if el else "level with the eyes" if shot["group"] == "Head" else "at waist height"
        camera = f"Camera {orbit}, {elevation}. Keep the character still. Move the camera, with no head turn, tilt or eye tracking."
        if el == 90:
            camera = "Camera directly over the crown, pointing vertically down. Keep the subject upright."
    lines = [
        f'{brief["name"]}. {brief["description"]}',
        medium + " " + style["direction"],
        "Keep fixed: " + " / ".join(brief["identity"]),
        f"Attached in order: {refs}. Preserve identity and all visible construction." if refs else "",
        camera, shot["guide"], shot.get("framing", FRAMING[shot["group"]]),
        "One high-resolution view. Restrained perspective, diffuse even light and a plain contrasting backdrop. "
        "One subject from one angle, without a caption or watermark. Keep markings on their anatomical sides.",
    ]
    return "\n".join(line for line in lines if line)
