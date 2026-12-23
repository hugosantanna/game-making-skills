"""Original enemy starting forms and a transparent, deterministic melee timing model."""
import copy
import math
import re

FORMS = {
    "stalker": dict(role="Ambusher", height=1.8, weak="throat", hp=120, speed=5.8,
                    shape="Lean four-legged hunter with swept horns, a taut spine and a long counterbalancing tail.",
                    rhythm="Wait behind cover, break into a straight rush and expose the throat while braking.",
                    colors=["#284D4C","#96B493","#F98248"],
                    moves=[("rush","Reed rush",.98,.18,.95,3.8,36,28,.30,2.8,
                            "Horns flatten and both forefeet press down", "Sidestep after the horns lock"),
                           ("rake","Hook rake",.84,.24,1.05,2.0,102,18,.22,1.55,
                            "One shoulder rises above the other", "Back away, then enter under the raised chin")]),
    "brute": dict(role="Space controller", height=3.3, weak="chest", hp=245, speed=2.7,
                  shape="Heavy upright biped. A short neck sits between high shoulders and long load-bearing arms.",
                  rhythm="Hold the crossing. Commit weight to a slam, then brace on the ground to stand again.",
                  colors=["#654438","#C9AC74","#56D6C2"],
                  moves=[("pound","Bank breaker",1.36,.22,1.45,3.2,78,42,.55,2.6,
                          "Both hands come together above the head", "Leave the centre and return as the hands land"),
                         ("sweep","Low sweep",1.16,.39,1.12,2.65,165,25,.32,2.0,
                          "The far hand trails along the floor", "Retreat past the arm, then punish the chest")]),
    "skitter": dict(role="Flanker", height=1.24, weak="back", hp=92, speed=4.6,
                    shape="A low, wide carapace spans six jointed legs. A pair of unequal pincers frames the mouth.",
                    rhythm="Circle the target. Snap in tandem, then leave the back plate unguarded while turning.",
                    colors=["#343D58","#788AB5","#FFB34D"],
                    moves=[("clamp","Twin clamp",.81,.16,.81,2.1,54,18,.19,1.64,
                            "Pincers spread and click twice", "Move sideways on the second click"),
                           ("scuttle","Cross cut",1.05,.27,1.00,2.5,116,22,.29,2.05,
                            "Legs bunch on one side and the shell lifts", "Back out, then move behind the high plate")])
}


def form(base, body):
    spec = copy.deepcopy(base)
    f = FORMS[body]
    spec.update(body=body, role=f["role"], anatomy=f["shape"], behavior=f["rhythm"], height_m=f["height"],
                weak_point=f["weak"], palette=f["colors"][:], hp=f["hp"], speed_mps=f["speed"])
    keys = ("id","name","windup_s","active_s","recovery_s","reach_m","arc_deg","damage",
            "lock_s","test_distance_m","tell","counter")
    spec["attacks"] = [dict(zip(keys, move),cooldown_s=round(sum(move[2:5])+1.2,3)) for move in f["moves"]]
    return spec


def starter(name, seed):
    return form(dict(version=1, name=name, seed=seed, habitat="A reed-choked ferry crossing below a broken tide gate",
                     motif="Weathered shell ridges, dark hide and a bright exposed breathing sac",
                     behavior_range_m={"notice":14,"leash":23}, reward="Opens the shallow crossing",
                     player={"hp":100,"radius_m":.34,"reaction_s":.30,"move_mps":4.1,"punish_s":.55},
                     weak_multiplier=1.65, frame_rate=30), "stalker")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def checked(data, key, low, high, integer=False):
    n = data[key]
    need((type(n) is int if integer else type(n) in (int,float)) and low <= n <= high,
         f"{key} must be {'an integer ' if integer else ''}between {low} and {high}.")
    return n


def words(data, fields):
    for k in fields.split():
        s = data[k]
        need(isinstance(s,str) and s.strip() and s.isprintable() and len(s) <= 600, f"Describe {k} in one line.")


def validate(d):
    need(type(d["version"]) is int and d["version"]==1 and type(d["seed"]) is int and abs(d["seed"])<=2**63,
         "Expected version 1 and a 64-bit integer seed.")
    words(d,"name role anatomy habitat behavior motif reward")
    need(len(d["name"])<=80,"Keep the name within 80 characters for Blender.")
    need(d["body"] in FORMS and d["weak_point"] in ("throat","back","chest"),"Check the body and weak point.")
    need(isinstance(d["palette"],list) and len(d["palette"])==3 and all(re.fullmatch("#[0-9a-fA-F]{6}",c) for c in d["palette"]),
         "Specify three hex colours for hide, plate and signal.")
    checked(d,"height_m",.35,15)
    checked(d,"hp",1,1000000,True)
    checked(d,"speed_mps",.1,60)
    checked(d,"weak_multiplier",1,10)
    checked(d,"frame_rate",12,240,True)
    r = d["behavior_range_m"]
    checked(r,"notice",.5,500)
    checked(r,"leash",r["notice"],5000)
    p = d["player"]
    checked(p,"hp",1,1000000,True)
    checked(p,"radius_m",.04,5)
    checked(p,"reaction_s",0,5)
    checked(p,"move_mps",.1,60)
    checked(p,"punish_s",0,5)
    ids = set()
    need(isinstance(d["attacks"],list) and 1 <= len(d["attacks"]) <= 12, "Supply 1 to 12 moves.")
    for a in d["attacks"]:
        words(a,"id name tell counter")
        need(re.fullmatch("[a-z][a-z0-9_-]{0,30}", a["id"]) and a["id"] not in ids, "Each attack needs a unique lowercase ID.")
        ids.add(a["id"])
        for key in ("windup_s","active_s","recovery_s"):
            checked(a,key,1/d["frame_rate"],20)
        checked(a,"reach_m",.1,r["notice"])
        checked(a,"arc_deg",1,360)
        checked(a,"damage",1,1000000,True)
        checked(a,"lock_s",0,a["windup_s"])
        checked(a,"test_distance_m",.05,a["reach_m"])
        checked(a,"cooldown_s",0,300)


def hit(x, y, radius, attack):
    """Disk against a closed circular sector aimed along positive X."""
    half = math.radians(attack["arc_deg"]/2)
    reach = attack["reach_m"]
    if abs(math.atan2(y,x)) <= half:
        return math.hypot(x,y) <= reach+radius
    dx,dy = math.cos(half),math.sin(half)
    nearest = max(0,min(reach,x*dx+abs(y)*dy))
    return math.hypot(x-nearest*dx,abs(y)-nearest*dy) <= radius


def escape_required(p, a, sideways):
    lo,hi = 0,a["reach_m"]+p["radius_m"]+.01
    for _ in range(35):
        m = (lo+hi)/2
        x = a["test_distance_m"]+(0 if sideways else m)
        if hit(x,m if sideways else 0,p["radius_m"],a):
            lo=m
        else:
            hi=m
    return hi


def simulate(d):
    validate(d)
    p, fps = d["player"], d["frame_rate"]
    result = {"model":"Fixed attack sector. Player moves at constant speed after reaction and tracking lock. No obstacles.",
              "frame_rate":fps,"moves":[],"warnings":[]}
    for a in d["attacks"]:
        start = max(a["lock_s"],p["reaction_s"])
        available = max(0,a["windup_s"]-start) * p["move_mps"]
        ways = {mode:escape_required(p,a,side) for mode,side in (("sidestep",True),("retreat",False))}
        safe = [k for k,v in ways.items() if v <= available]
        windows = []
        t, last_frame = 0, 0
        for key in ("windup","active","recovery"):
            end = t+a[key+"_s"]
            next_frame = max(last_frame+1, round(end*fps))
            windows.append(dict(phase=key,first_frame=last_frame+1,last_frame=next_frame,
                                start_s=round(t,6),end_s=round(end,6)))
            t, last_frame = end, next_frame
        problems = []
        if not safe:
            problems.append("No walking escape at the test distance")
        if a["damage"] >= p["hp"]:
            problems.append("A single hit defeats a full-health player")
        if a["recovery_s"] < p["punish_s"]:
            problems.append("Recovery is shorter than the player's response attack")
        result["warnings"].extend(f'{a["id"]} — {msg}' for msg in problems)
        result["moves"].append(dict(id=a["id"],windows=windows,available_m=round(available,4),
            required_m={k:round(x,4) for k,x in ways.items()},walking_exits=safe,
            hits_to_defeat=math.ceil(p["hp"]/a["damage"]),earliest_repeat_s=round(max(last_frame,math.ceil(a["cooldown_s"]*fps))/fps,6),
            damage_rule="Hit each target at most once during the active window",warnings=problems))
    return result
