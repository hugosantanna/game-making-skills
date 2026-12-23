"""Test street weathering contracts without Blender, Unreal or external assets."""
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import hashlib
import json
import math
import struct
import sys
import unittest
import zlib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills/create-weathering/scripts"))
import weather
from weather_plan import SEASONS, KINDS, validate, plan, starter, from_street, world, fits, reserves
from unreal_study import prepare

HAS_NUMPY=importlib.util.find_spec("numpy") is not None
if HAS_NUMPY:
    import numpy as np
    from weather_maps import bake
    from weather_surface import Grid, allowed, basins, rain, relief, standing_water, resize, tracks, ruts


class StreetPlan(unittest.TestCase):
    def test_example_and_coverage(self):
        self.assertEqual(starter(),weather.read(ROOT/"examples/tanners-bend/brief.json"))
        p=plan(starter())
        self.assertEqual({o["kind"] for o in p["details"]},set(KINDS))
        self.assertEqual({o["kind"] for o in p["spills"]},
                         {"blood","muck","effluent","ash","clay","grease","grain","dye"})

    def test_clearances(self):
        for season in SEASONS:
            for seed in range(6):
                d=starter(seed=seed+12)
                d.update(season=season,protected=[[1,4,-3.5,1.8]],quiet=[[15,16]],
                         occupied=[[20,23,1.41,2.33]])
                p=plan(d)
                self.assertEqual(plan(d),p)
                placed=[]
                for o in p["details"]:
                    self.assertTrue(fits(d,o["x"],o["y"],o["radius_m"],placed),o)
                    placed.append(o)
                self.assertEqual(len(placed),len({o["id"] for o in placed}))
                for s in p["spills"]:
                    for x0,x1,y0,y1 in reserves(d):
                        self.assertFalse(x0<=s["x"]<=x1 and y0<=s["y"]<=y1)

    def test_no_space_reports_omissions(self):
        d=dict(starter(),protected=[[0,26,-3.5,3.5]])
        p=plan(d)
        self.assertFalse(p["spills"] or p["details"] or p["drains"])
        self.assertGreater(len(p["omitted"]),10)

    def test_no_horses_no_manure(self):
        p=plan(dict(starter(),horses=0))
        self.assertFalse(any(i["kind"]=="manure" for i in p["details"]))
        self.assertFalse(any(i["kind"]=="muck" for i in p["spills"]))

    def test_upkeep(self):
        a,b,c=[plan(weather.address(starter(),s)) for s in ("alley","avenue","court")]
        self.assertGreater(len(a["details"]),len(b["details"]))
        self.assertFalse(c["details"] or c["spills"])
        self.assertFalse(c["street"]["carts"] or c["street"]["horses"])

    def test_compatible_street(self):
        d=weather.read(ROOT/"examples/dyers-row/brief.json")
        a=from_street(d)
        self.assertEqual(a["name"],d["name"])
        self.assertEqual(len(a["shops"]),len(d["shops"]))
        staged=dict(d,frontages=d["shops"],phases={"market":[
            {"x":14.2,"y":-2.13,"width_m":1.2,"depth_m":.78}]})
        b=from_street(staged)
        self.assertEqual(len(b["occupied"]),1)
        self.assertFalse(fits(b,14.4,-2.,.1,[]))
        with self.assertRaises(ValueError):
            from_street(staged,"missing")

    def test_adapt_a_measured_street(self):
        d=dict(starter(),occupied=[[4.,6.,1.81,2.31]],slope_pct=1.4,
               crown_cm=2.5,gutter_depth_cm=0.,drains=[])
        p=from_street(d)
        for k in ("occupied","gutter_depth_cm","slope_pct","crown_cm","drains"):
            self.assertEqual(p[k],d[k])
        self.assertFalse(plan(p)["drains"])
        d["drains"]=[dict(x=20.,side="right",flow=.1)]
        self.assertEqual(from_street(d)["drains"],d["drains"])
        p=from_street(dict(d,phases={"market":[dict(x=6.6,y=2.9,width_m=.7,depth_m=.4)]}))
        self.assertEqual(len(p["occupied"]),2)
        self.assertEqual(len(d["occupied"]),1)
        with self.assertRaises(ValueError):
            from_street(dict(d,phases={"market":[dict(x=4.,y=2.,width_m=-.1,depth_m=.2)]}))

    def test_anchored_residue(self):
        site=starter()
        shop=site["shops"][2]
        shop["span"]=[6.,11.]
        site["shops"]=[shop]
        site["cues"]=[dict(shop="dye",wear="Drying cloth",active=["market"])]
        site["phases"]={"market":[dict(id="dyer-cloth",shop="dye",x=6.7,y=2.7,
                                      kind="cloth",width_m=.55,depth_m=.6)],"night":[]}
        for phase in ("market","night"):
            d=from_street(site,phase)
            src=d["shops"][0]["anchor"]
            self.assertEqual(src["id"],"dyer-cloth")
            self.assertEqual(d["shops"][0]["wear"],"Drying cloth")
            s,=plan(d)["spills"]
            self.assertEqual(s["anchor"],src["id"])
            self.assertEqual(s["residual"],phase=="night")
            self.assertLess(s["x"],shop["door"])
            self.assertLessEqual(math.hypot(s["x"]-src["x"],s["y"]-src["y"]),1.2001)
            d["protected"]=[[5.,8.,1.3,3.5]]
            self.assertFalse(plan(d)["spills"])
        shop["anchor"]={"id":"cloth","x":2.7,"y":1.7}
        with self.assertRaises(ValueError):
            validate(site)

    def test_duplicates_and_non_finite(self):
        for key,value in [("rain_mm",float("nan")),("heading_deg",float("inf")),
                          ("seed",True),("clear_m",6.4),("door_width_m",-1),
                          ("drains",[{"side":"left","flow":2,"x":1}]),
                          ("protected",[[3,2,0,1]]),("crossings",[[0,2],[1,2.1]]),
                          ("upkeep",1.1),("origin_m",[0,0]),("season","thaw"),
                          ("gutter_depth_cm",.1e8)]:
            d=starter()
            d[key]=value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(d)
        d=starter()
        d["shops"][2]["door"]=d["shops"][0]["door"]
        with self.assertRaises(ValueError):
            validate(d)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"bad.json"
            path.write_text('{"name":"one","name":"other"}')
            with self.assertRaises(ValueError):
                weather.read(path)

    def test_seed_changes_even_if_address_is_same(self):
        self.assertNotEqual(plan(starter())["details"],plan(starter(seed=84))["details"])

    def test_transform(self):
        d=dict(starter(),heading_deg=90,origin_m=[2,-10,3])
        self.assertEqual(world(d,3,1,.25),[100,700,325])
        self.assertEqual(world(starter(),3,2,-.02),[300,-200,-2])

    def test_private_inspection_stays_separate(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)/"export"
            folder.mkdir()
            assets={}
            for name in ("Ground.fbx","albedo.png","normal.png","physical.png"):
                (folder/name).write_bytes(name.encode())
                assets[name]=hashlib.sha256(name.encode()).hexdigest()
            data=dict(format="street-weathering-inspection/1",street="Study",state="dry",
                      source="a"*64,length_m=10,width_m=4,detail_count=0,sha256=assets,
                      cameras={k:dict(eye_m=[x,0,1.62],target_m=[5.,0.,0.],hfov=65)
                               for k,x in [("player",1.),("reverse",9.)]})
            (folder/"inspection.json").write_text(json.dumps(data),encoding="utf8")
            p=Path(tmp)
            with self.assertRaisesRegex(ValueError,"separate"):
                prepare(folder,folder/"new")
            game=p/"Game"
            game.mkdir()
            (game/"First.uproject").write_text("{}")
            with self.assertRaisesRegex(ValueError,"outside the game"):
                prepare(folder,game/"Content"/"test")
            self.assertFalse((game/"Content").exists())
            fresh=prepare(folder,p/"local")
            self.assertTrue(fresh.is_file())
            self.assertFalse(list((fresh.parent/"Content").iterdir()))
            with self.assertRaisesRegex(ValueError,"empty project"):
                prepare(folder,p/"local")
            (folder/"albedo.png").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"changed albedo"):
                prepare(folder,p/"another")
            self.assertFalse((p/"another").exists())

    def test_mock_project_guard(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            with self.assertRaises(OSError):
                prepare(p,p/"must-not-exist")
            (p/"inspection.json").write_text(json.dumps(dict(
                format="street-weathering-inspection/1",length_m=9,width_m=3,
                sha256={"../../unsafe":"bogus"},state="rain")),encoding="utf8")
            with self.assertRaises(ValueError):
                prepare(p,p/"must-not-exist")
            self.assertFalse((p/"must-not-exist").exists())


def pixels(data):
    """Check unfiltered RGB PNGs without depending on an image library."""
    assert data[:8]==b"\x89PNG\r\n\x1a\n"
    i=8
    blocks=[]
    while i<len(data):
        n,tag=struct.unpack(">I4s",data[i:i+8])
        blob=data[i+8:i+8+n]
        assert zlib.crc32(tag+blob)==struct.unpack(">I",data[i+8+n:i+12+n])[0]
        i+=n+12
        if tag==b"IHDR":
            w,h,depth,mode,compression,filt,interlace=struct.unpack(">IIBBBBB",blob)
            assert (depth,mode,compression,filt,interlace)==(8,2,0,0,0)
        elif tag==b"IDAT":
            blocks.append(blob)
    rows=np.frombuffer(zlib.decompress(b"".join(blocks)),dtype="u1").reshape(h,3*w+1)
    assert not rows[:,0].any()
    return rows[:,1:].reshape(h,w,3)


@unittest.skipUnless(HAS_NUMPY,"NumPy is needed to bake and inspect textures.")
class StreetMaterials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=dict(starter(),protected=[[2,3,-1,1]],name="Dry & wet <lane>")
        cls.p=plan(cls.d)
        cls.files=dict(bake(cls.p,22))

    def test_endpoints(self):
        src=np.array([[1,2],[3,4]],dtype="f4")
        np.testing.assert_allclose(resize(src,3,3),[[1,1.5,2],[2,2.5,3],[3,3.5,4]])
        g=Grid(self.d,6)
        expanded=resize(src,g.rows,g.cols)
        for x,y,z in ((0,3.5,1),(0,-3.5,3),(26,-3.5,4),(13,0,2.5)):
            self.assertAlmostEqual(g.at(expanded,x,y),z,places=5)

    def test_rain_and_drying(self):
        for season in SEASONS:
            d=dict(self.d,season=season)
            g=Grid(d,11)
            p=plan(d)
            z,outlets=relief(p,g)
            dry,wet,later=(standing_water(p,g,z,outlets,state) for state in ("dry","rain","drying"))
            self.assertFalse(dry.any())
            self.assertTrue((wet>=later).all() and (later>=0).all())
            self.assertGreater(float(wet.sum()),float(later.sum()))
            self.assertLessEqual(float(wet.max()),d["rain_mm"]*.0014+1e-6)
        winter=rain(dict(self.d,season="winter"),"drying")
        summer=rain(dict(self.d,season="summer"),"drying")
        self.assertGreater(winter[0],summer[0])
        self.assertEqual(rain(dict(self.d,rain_mm=0),"rain"),(0.,0.))

    def test_grade_under_supports(self):
        d=dict(starter(),slope_pct=2.,occupied=[[18,22,-3,-1.5]])
        g=Grid(d,20)
        z,_=relief(plan(d),g)
        self.assertAlmostEqual(g.at(z,20,-2.2),.40,places=5)
        self.assertLess(np.max(np.abs(np.diff(z,axis=1))),.08)

    def test_no_time_passed(self):
        d=dict(starter(),drying_hours=0)
        files=dict(bake(plan(d),18,["rain","drying"]))
        for name in ("physical.png","albedo.png","normal.png","traces.png","depth.f32","wetness.u8"):
            self.assertEqual(hashlib.sha256(files["rain/"+name]).digest(),
                             hashlib.sha256(files["drying/"+name]).digest(),name)

    def test_outlet_controls_a_known_bowl(self):
        z=np.full((7,9),.05,dtype="f4")
        z[1:-1,1:-1]=0
        self.assertAlmostEqual(float(basins(z,[])[3,4]),.05,6)
        self.assertAlmostEqual(float(basins(z,[(3,2,.02)])[3,4]),.02,6)
        self.assertFalse(basins(z,[(3,2,0.)])[1:-1,1:-1].any())

    def test_protection_and_channel_alignment(self):
        g=Grid(self.d,22)
        gate=allowed(g,self.d)
        reserve=allowed(g,self.d,"spill")
        access=pixels(self.files["access.png"])
        self.assertTrue(np.array_equal(access[:,:,0]==0,gate<=.00196))
        self.assertFalse(access[reserve==0,1].any())
        self.assertGreater(access[:,:,2].max(),0)
        for n,data in self.files.items():
            if n.endswith(".png"):
                self.assertEqual(pixels(data).shape,(g.rows,g.cols,3),n)
        for state in ("dry","rain","drying"):
            traces=pixels(self.files[state+"/traces.png"])
            physical=pixels(self.files[state+"/physical.png"])
            normal=pixels(self.files[state+"/normal.png"])/127.5-1.
            self.assertFalse(traces[reserve==0,0].any())
            self.assertFalse(physical[gate==0,1:].any())
            self.assertLess(float(np.abs(np.linalg.norm(normal,axis=2)-1.).max()),.008)
            self.assertTrue((normal[:,:,2]>0).all())
            if state=="dry":
                self.assertFalse(physical[:,:,1:].any())
        self.assertTrue(pixels(self.files["tracks.png"]).max(axis=(0,1)).min()>0)
        self.assertGreater(pixels(self.files["rain/physical.png"])[:,:,2].max(),0)

    def test_placement_height(self):
        geom=self.p["geometry"]
        g=Grid(self.d,round(1/geom["pitch_m"][0]))
        z=np.frombuffer(self.files["elevation.f32"],dtype="<f4").reshape(g.rows,g.cols)
        for item in self.p["details"]:
            self.assertAlmostEqual(item["z_m"],g.at(z,item["x"],item["y"]),places=5)

    def test_no_traffic(self):
        d=dict(self.d,feet=0,horses=0,carts=0)
        g=Grid(d,12)
        self.assertFalse(any(v.any() for v in tracks(g,d)))
        self.assertFalse(ruts(g,d)[0].any())

    def test_artifacts_are_reproducible(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"pack"
            weather.build(self.d,p,19,["rain"])
            one=weather.verify(p)
            manifest=weather.read(p/"manifest.json")
            self.assertEqual(manifest["tool"],"create-weathering")
            manifest["tool"]="street-weathering"
            (p/"manifest.json").write_text(json.dumps(manifest),encoding="utf8")
            self.assertEqual(weather.verify(p),one)
            self.assertEqual(one["states"],["rain"])
            sheet=(p/"index.html").read_text(encoding="utf8")
            self.assertIn("Dry &amp; wet &lt;lane&gt;",sheet)
            self.assertNotIn("Dry & wet <lane>",sheet)
            self.assertNotIn('data-state="dry"',sheet)
            self.assertFalse((p/"dry").exists())
            with self.assertRaises(ValueError):
                weather.build(self.d,p,19,["rain"])
            (p/"rain/physical.png").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"changed"):
                weather.verify(p,quick=True)

    def test_short_segment_and_invalid_density(self):
        d=dict(starter(),length_m=3.,width_m=2.4,clear_m=.9,shops=[],crossings=[],drains=[])
        self.assertIn("rain/depth.f32",dict(bake(plan(d),16,["rain"])))
        with self.assertRaises(ValueError):
            dict(bake(plan(starter()),255))
        with self.assertRaises(ValueError):
            dict(bake(plan(dict(starter(),length_m=240)),100))


if __name__=="__main__":
    unittest.main()
