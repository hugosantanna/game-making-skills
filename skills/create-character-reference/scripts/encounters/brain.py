"""One-target enemy behaviour reference with no engine dependencies. Each step advances one frame."""
from math import atan2, ceil, cos, sin, hypot
from encounter import hit, simulate


class Enemy:
    def __init__(self, spec):
        self.spec = spec
        self.attacks = spec["attacks"]
        self.windows = {row["id"]:row["windows"] for row in simulate(spec)["moves"]}
        self.fps = spec["frame_rate"]
        self.frame = 0
        self.hp = spec["hp"]
        self.ready = {}
        self.move = None
        self.next_attack = 0
        self.yaw = 0.
        self.state = "wait"

    def hurt(self, damage, location):
        if damage < 0:
            raise ValueError("Damage must be nonnegative.")
        scale = self.spec["weak_multiplier"] if location == self.spec["weak_point"] else 1
        self.hp = max(0, self.hp - damage*scale)
        return self.hp

    def step(self, x, y, *, sight=True, home_m=0):
        """Input is target minus enemy in a common, fixed XY frame in metres. Host moves the enemy."""
        self.frame += 1
        dist = hypot(x,y)
        r = self.spec["behavior_range_m"]
        event = dict(frame=self.frame, damage=0, speed_mps=0, move=None)
        if self.hp <= 0:
            self.state = "defeated"
            self.move = None
        elif home_m > r["leash"]:
            self.state = "return"
            self.move = None
        elif self.move is None and (not sight or dist > r["notice"]):
            self.state = "wait"
        else:
            if self.move is None:
                self.yaw = atan2(y,x)
                self.state = "approach"
                for i in range(len(self.attacks)):
                    idx = (self.next_attack+i) % len(self.attacks)
                    a = self.attacks[idx]
                    if self.frame >= self.ready.get(a["id"],0) and dist <= a["reach_m"]:
                        self.move = a
                        self.start = self.frame
                        self.struck = False
                        self.ready[a["id"]] = self.frame+ceil(a["cooldown_s"]*self.fps)
                        self.next_attack = (idx+1)%len(self.attacks)
                        event["tell"] = a["tell"]
                        break
                if self.move is None:
                    if dist <= min(a["reach_m"] for a in self.attacks):
                        self.state = "wait"
                    else:
                        event["speed_mps"] = self.spec["speed_mps"]
            if self.move is not None:
                a = self.move
                event["move"] = a["id"]
                frame = self.frame - self.start + 1
                windows = self.windows[a["id"]]
                self.state = next(w["phase"] for w in windows if frame <= w["last_frame"])
                if sight and self.state=="windup" and (frame-1)/self.fps < a["lock_s"]:
                    self.yaw = atan2(y,x)
                if sight and not self.struck and self.state == "active":
                    c,s = cos(self.yaw), sin(self.yaw)
                    if hit(x*c+y*s,y*c-x*s,self.spec["player"]["radius_m"],a):
                        event["damage"] = a["damage"]
                        self.struck = True
                if frame >= windows[-1]["last_frame"]:
                    self.move = None
        event.update(state=self.state, yaw_rad=round(self.yaw,6))
        return event


def trials(d):
    """Replay three deterministic responses at the actual tick rate for each attack."""
    rows = []
    for index,a in enumerate(d["attacks"]):
        for mode in ("stand","retreat","sidestep"):
            enemy = Enemy(d)
            enemy.next_attack = index
            p = d["player"]
            seconds = max(a["lock_s"],p["reaction_s"])
            trace = []
            damage = 0
            for f in range(enemy.windows[a["id"]][-1]["last_frame"]):
                travel = max(0,f/enemy.fps-seconds)*p["move_mps"]
                x = a["test_distance_m"]+(travel if mode=="retreat" else 0)
                y = travel if mode=="sidestep" else 0
                event = enemy.step(x,y)
                damage += event["damage"]
                if not trace or trace[-1]["state"] != event["state"] or event["damage"]:
                    trace.append({"frame":event["frame"],"state":event["state"],"damage":event["damage"]})
            rows.append({"attack":a["id"],"response":mode,"damage":damage,"events":trace})
    return rows
