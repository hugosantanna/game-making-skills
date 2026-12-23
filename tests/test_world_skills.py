"""Self-contained pack and workflow tests. Python 3.10+ standard library."""
import contextlib
import csv
import importlib
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = {"create-city":"city", "create-street-life":"street", "create-character-reference":"enemy"}


@contextlib.contextmanager
def isolated(name, location=None):
    src = (location or ROOT/"skills"/name)/"scripts"
    if name == "create-character-reference":
        src = src/"encounters"
    names = [p.stem for p in src.glob("*.py")]
    saved = {key:sys.modules.pop(key) for key in names if key in sys.modules}
    sys.path.insert(0,str(src))
    try:
        yield importlib.import_module(TOOLS[name])
    finally:
        sys.path.remove(str(src))
        for mod in names:
            sys.modules.pop(mod,None)
        sys.modules.update(saved)


class City(unittest.TestCase):
    def test_lots_are_clear_and_route_matches(self):
        with isolated("create-city") as tool:
            from layout import overlaps, height
            for seed in (0,23,601):
                d = tool.starter("Quay",seed)
                result = tool.generate(d)
                self.assertGreater(len(result["plots"]),20)
                self.assertEqual(result, tool.generate(d))
                occupied = [r["ring"] for r in result["roads"]+result["sites"]]
                for lot in result["plots"]:
                    self.assertFalse(any(overlaps(lot["ring"],r) for r in occupied),lot["id"])
                    occupied.append(lot["ring"])
                    p = lot["entrance"]
                    self.assertAlmostEqual(p[2],height(d["grade"],p),places=5)
                views = result["walk"]["stops"]
                self.assertEqual(views[-2]["target"],"Cloth exchange")
                self.assertIn("return",views[-1]["target"])
                for stop in views:
                    self.assertAlmostEqual(stop["xyz_m"][1],-stop["unreal_local_cm"][1]/100,places=5)
                    self.assertEqual(stop["yaw_deg"],-stop["unreal_yaw_deg"])

    def test_dont_pave_over_a_reserve_or_invent_a_junction(self):
        with isolated("create-city") as tool:
            for case in ("reserve","disconnect","cross","invalid destination","bad camera"):
                d=tool.starter("Test",0)
                if case=="reserve":
                    d["sites"][-1]["xy"]=[14,-2]
                elif case=="disconnect":
                    d["nodes"]["Other"]=[110,-30]
                elif case=="cross":
                    d["streets"].append(["Kilns","Hall",4,"landing"])
                elif case=="invalid destination":
                    d["destinations"]["Hall"]="Not decided"
                else:
                    d["camera"]["eye"]=math.inf
                with self.assertRaises(ValueError,msg=case):
                    tool.generate(d)

    def test_seed_changes_parcels_without_moving_site(self):
        with isolated("create-city") as tool:
            a,b=[tool.generate(tool.starter("Site",i)) for i in (1,2)]
            self.assertEqual(a["walk"],b["walk"])
            self.assertEqual(a["sites"],b["sites"])
            self.assertNotEqual(a["plots"],b["plots"])


class Street(unittest.TestCase):
    def test_access_and_real_dimensions(self):
        with isolated("create-street-life") as tool:
            from staging import free_space
            d=tool.starter("Dyers",14)
            shops={s["id"]:s for s in d["shops"]}
            scene=tool.generate(d)
            for items in scene["phases"].values():
                self.assertEqual(len(items),len({s["id"] for s in items}))
                for i,item in enumerate(items):
                    self.assertTrue(free_space(item,shops[item["shop"]],d,items[:i]))
            self.assertTrue(any(k["kind"]=="cart" for k in scene["phases"]["delivery"]))
            self.assertTrue(any(k["kind"]=="lamp" for k in scene["phases"]["night"]))
            self.assertFalse(scene["omitted"])
            self.assertFalse(any(k["shop"]=="kiln" for k in scene["phases"]["night"]))

    def test_omit_when_blocked(self):
        with isolated("create-street-life") as tool:
            d=tool.starter("Market",9)
            d["quiet"]+=[[0,18]]
            out=tool.generate(d)
            self.assertTrue(out["omitted"])
            self.assertFalse(any(item["x"]<=18 for item in out["phases"]["market"]))
            d["quiet"]=[[0,68]]
            with self.assertRaisesRegex(ValueError,"No space"):
                tool.generate(d)
            d=tool.starter("Market",9)
            d["crossings"].append([7,10])
            with self.assertRaisesRegex(ValueError,"side passage"):
                tool.generate(d)

    def test_frame_conversion_and_import(self):
        with isolated("create-street-life") as tool:
            d=tool.starter("Town",8)
            d.update(origin_m=[10,20,3],heading_deg=90)
            d["shops"][0]["trade"]="=untrusted()"
            out=tool.generate(d)
            a=out["phases"]["delivery"][0]
            self.assertAlmostEqual(a["unreal_cm"][0],100*(10-a["y"]),places=2)
            self.assertAlmostEqual(a["unreal_cm"][1],-100*(20+a["x"]),places=2)
            rows=list(csv.DictReader(io.StringIO(tool.item_csv(out))))
            self.assertEqual(len(rows),sum(map(len,out["phases"].values())))
            self.assertEqual(rows[0]["trade"],"'=untrusted()")


class CharacterEncounters(unittest.TestCase):
    def test_shapes_choices_and_simulation(self):
        with isolated("create-character-reference") as tool:
            d=tool.starter("Shell",9)
            files=tool.choices(d)
            self.assertEqual(len([k for k in files if k.endswith(".json")]),3)
            shapes=set()
            sketches={k:v for k,v in files.items() if k.endswith(".svg")}
            self.assertEqual(len(sketches),3)
            for k,svg in sketches.items():
                self.assertIn(f'href="{k}"',files["index.html"])
                self.assertIn(svg,files["index.html"])
                ET.fromstring(svg)
                self.assertEqual(svg,tool.build(json.loads(files[k[:-3]+"json"]))["silhouette.svg"])
            for body in tool.FORMS:
                spec=tool.form(d,body)
                output=tool.build(spec)
                shapes.add(output["silhouette.svg"])
                ET.fromstring(output["silhouette.svg"])
                data=json.loads(output["timing.json"])
                self.assertFalse(data["warnings"])
                for trial in data["trials"]:
                    self.assertEqual(trial["damage"]>0,trial["response"]=="stand")
                    self.assertEqual([x["state"] for x in trial["events"]],["windup","active","recovery"])
                    self.assertLessEqual(sum(x["damage"]>0 for x in trial["events"]),1)
            self.assertEqual(len(shapes),3)

    def test_late_tell_one_hit_and_recovery_warnings(self):
        with isolated("create-character-reference") as tool:
            d=tool.starter("Rusher",0)
            d["attacks"][0].update(windup_s=.2,lock_s=.2,recovery_s=.1,damage=200)
            result=tool.simulate(d)
            self.assertEqual(len(result["warnings"]),3)
            self.assertFalse(result["moves"][0]["walking_exits"])
            self.assertTrue(all(r["damage"]==200 for r in tool.trials(d)[:3]))

    def test_ai_cancel_and_vulnerability(self):
        with isolated("create-character-reference") as tool:
            from brain import Enemy
            d=tool.starter("Beast",1)
            e=Enemy(d)
            self.assertEqual(e.step(40,0)["state"],"wait")
            self.assertEqual(e.step(7,0)["state"],"approach")
            self.assertEqual(e.step(1,0)["state"],"windup")
            self.assertFalse(any(e.step(1,0,sight=False)["damage"] for _ in range(100)))
            self.assertEqual(e.step(1,0,home_m=100)["state"],"return")
            self.assertEqual(e.hurt(10,d["weak_point"]),d["hp"]-10*d["weak_multiplier"])
            e.hurt(1000,"arm")
            self.assertEqual(e.step(1,0)["state"],"defeated")

    def test_sector_edge_cases(self):
        with isolated("create-character-reference") as tool:
            from encounter import hit
            a=tool.starter("Example",1)["attacks"][0]
            self.assertFalse(hit(-1,0,.2,a))
            self.assertTrue(hit(a["reach_m"]+.1,0,.2,a))
            a["arc_deg"]=360
            self.assertTrue(hit(-1,0,.2,a))
            a["windup_s"]=-1
            spec=tool.starter("Example",1)
            spec["attacks"]=[a]
            with self.assertRaises(ValueError):
                tool.simulate(spec)

    def test_rounded_phases_and_cooldown(self):
        with isolated("create-character-reference") as tool:
            from brain import Enemy
            d=tool.starter("Tide gate",7)
            d["attacks"]=d["attacks"][:1]
            a=d["attacks"][0]
            a.update(windup_s=.05,active_s=1/30,recovery_s=1/30,lock_s=.04,cooldown_s=.401)
            move=tool.simulate(d)["moves"][0]
            self.assertTrue(all(w["last_frame"]>=w["first_frame"] for w in move["windows"]))
            actor=Enemy(d)
            frames=[actor.step(1,0) for _ in range(30)]
            tells=[e["frame"] for e in frames if "tell" in e]
            self.assertEqual(tells[:2],[1,14])
            self.assertAlmostEqual(move["earliest_repeat_s"],13/30,places=5)


class Packages(unittest.TestCase):
    def test_standalone_installation_and_immutable_packs(self):
        sys.path.insert(0,str(ROOT))
        try:
            from install import install
        finally:
            sys.path.pop(0)
        for skill in TOOLS:
            with self.subTest(skill=skill), tempfile.TemporaryDirectory() as work:
                folder=Path(work)
                installed=install(skill,folder/"skills")
                self.assertTrue((installed/"LICENSE").exists())
                with self.assertRaises(FileExistsError):
                    install(skill,folder/"skills")
                with isolated(skill,installed) as tool:
                    from pack import run
                    source=folder/"demo.json"
                    target=folder/"out"
                    def invoke(*args):
                        with patch.object(sys,"argv",["tool",*map(str,args)]),contextlib.redirect_stdout(io.StringIO()):
                            run(skill,tool.starter,tool.build,"<b>Lab</b>")
                    invoke("init",source)
                    invoke("build",source,target)
                    invoke("verify",target)
                    page=(target/"index.html").read_text(encoding="utf8")
                    self.assertIn("&lt;b&gt;Lab",page)
                    self.assertNotIn("<b>Lab",page)
                    with self.assertRaises(SystemExit):
                        invoke("build",source,target)
                    (target/"index.html").write_text("changed",encoding="utf8")
                    with self.assertRaisesRegex(SystemExit,"Changed output"):
                        invoke("verify",target)

    def test_production_record(self):
        with isolated("create-city"),tempfile.TemporaryDirectory() as tmp:
            import handoff
            folder=Path(tmp)
            files=[]
            for name in ("a.svg","b.svg","plan.svg","prototype.blend","render.png","engine.png","blend.png","final.png"):
                f=folder/name
                f.write_text(name,encoding="utf8")
                files.append(str(f))
            def invoke(*args):
                with patch.object(sys,"argv",["tool",tmp,*args]),contextlib.redirect_stdout(io.StringIO()):
                    handoff.run()
            def submit(stage,agent,*ids):
                invoke("submit",stage,"--agent",agent,"--note","Synthetic fixture","--files",*(files[i] for i in ids))
            submit("directions","artist",0,1)
            with self.assertRaises(ValueError):
                submit("drawings","artist",2)
            with self.assertRaises(ValueError):
                invoke("decide","directions-1","--choice","C","--reply","choice")
            invoke("decide","directions-1","--choice","A","--reply","choice")
            submit("drawings","artist",2)
            with self.assertRaises(ValueError):
                submit("model","modeler",3,4)
            invoke("decide","drawings-2","--reply","drawing reply")
            with self.assertRaises(ValueError):
                submit("model","artist",3,4)
            submit("model","modeler",3,4)
            with self.assertRaises(ValueError):
                submit("import","director",5)
            Path(files[3]).write_text("modified",encoding="utf8")
            with self.assertRaisesRegex(ValueError,"changed"):
                invoke("decide","model-3","--reply","test")
            invoke("reopen","model","--reason","New geometry")
            submit("model","modeler",3,4)
            with self.assertRaises(ValueError):
                invoke("decide","model-3","--reply","old reply")
            invoke("decide","model-4","--reply","new reply")
            submit("import","director",5)
            with self.assertRaises(ValueError):
                submit("world","modeler",6)
            submit("world","director",6)
            submit("final","director",7)
            invoke("status")
            book=json.loads((folder/"production.json").read_text(encoding="utf8"))
            self.assertEqual(len(book["active"]),6)
            self.assertEqual(len(book["history"]),7)

    def test_city_and_street_use_the_same_handoffs(self):
        for path in ("scripts/handoff.py","references/production.md"):
            self.assertEqual(len({(ROOT/"skills"/name/path).read_bytes() for name in ("create-city","create-street-life")}),1)


if __name__=="__main__":
    unittest.main()
