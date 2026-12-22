"""Editable starting points for a biped. Adapt the exported shots to the brief."""

SETS = ("full", "study", "portrait")
GROUPS = ("Source", "Head", "Body", "Detail", "Expression", "Motion")


def shot_list(scope):
    shots = []
    head = ["head-front"]
    body = head + ["body-front"]

    def add(key, group, guide, references):
        shots.append(dict(id=key, group=group, guide=guide, references=references))

    add("head-front", "Head", "Front, neutral jaw, level eyes, straight gaze. Read both ears, hairline and chin.", [])
    if scope != "portrait":
        add("body-front", "Body", "Front, balanced low A stance, relaxed separate fingers, level hips and both soles flat.", head)

    for side in ("right", "left"):
        if scope == "study" and side == "left":
            continue
        direction = f"Camera on the character's {side}. Nose points toward screen {side}."
        if scope != "study":
            add(f"head-three-quarter-{side}", "Head",
                f"{direction} Turn 45 degrees from front. Keep both eyes visible. Show cheek projection.", head)
        add(f"head-profile-{side}", "Head",
            f"{direction} Strict 90 degree profile. One eye visible. Read brow, lips, jaw and back of skull.", head)
    if scope == "portrait":
        return shots

    if scope == "full":
        add("head-back", "Head", "Straight rear view. Show ears, hair mass, nape and collar transition.", body)
    for side in ("right", "left"):
        if scope == "study" and side == "left":
            continue
        add(f"body-profile-{side}", "Body",
            f"Strict {side}-side profile. Nose and toes point screen {side}. Match neutral stance and head level.",
            body + [f"head-profile-{side}"])
    add("body-back", "Body", "Straight rear, same low A, same heel spacing. Show seams, fasteners and heel shapes.", body)
    if scope == "full":
        add("body-three-quarter", "Body", "Front three-quarter, camera 45 degrees to subject's right. Same low A. Show volumes.", body)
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
    "Head": "Head and tops of shoulders. Frame the complete crown, chin, ears and nape. Eye-level lens.",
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
    lines = [
        f'{brief["name"]}. {brief["description"]}',
        medium + " " + style["direction"],
        "Keep fixed: " + " / ".join(brief["identity"]),
        f"Attached in order: {refs}. Preserve identity and all visible construction." if refs else "",
        shot["guide"], shot.get("framing", FRAMING[shot["group"]]),
        "One high-resolution view. Restrained perspective, diffuse even light and a plain contrasting backdrop. "
        "One subject from one angle, without a caption or watermark. Keep markings on their anatomical sides.",
    ]
    return "\n".join(line for line in lines if line)
