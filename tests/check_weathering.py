"""Generate, save and independently reopen a weather study with stock Blender."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SCRIPTS=ROOT/"skills/create-weathering/scripts"
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPTS))


def reopen(source, report):
    import bpy
    import numpy as np
    from blender_weather import lookup
    from weather import verify
    from weather_plan import fits

    scene=bpy.context.scene
    p=verify(source,quick=True)
    assert p==json.loads(bpy.data.texts["SW_weather.json"].as_string())
    manifest=json.loads(bpy.data.texts["SW_manifest.json"].as_string())
    d=p["street"]
    state=scene["weather_state"]
    assert state in p["states"]
    g=p["geometry"]
    shape=g["rows"],g["cols"]
    z=np.fromfile(source/"elevation.f32","<f4").reshape(shape)
    pool=np.fromfile(source/state/"depth.f32","<f4").reshape(shape)
    height=lookup(z,d["length_m"],d["width_m"])
    ground=scene.objects["SW_Ground"]
    mesh=ground.data
    assert len(mesh.vertices)==z.size
    assert len(mesh.polygons)==(shape[0]-1)*(shape[1]-1)
    assert not mesh.validate(verbose=False)
    co=np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get("co",co.ravel())
    assert np.allclose(co[:,2].reshape(shape),z+pool,atol=1e-6)
    assert np.allclose(co.min(axis=0)[:2],(0,-d["width_m"]/2))
    assert np.allclose(co.max(axis=0)[:2],(d["length_m"],d["width_m"]/2))
    normals=np.empty((len(mesh.polygons),3),np.float32)
    mesh.polygons.foreach_get("normal",normals.ravel())
    assert np.all(normals[:,2]>0)
    uv=np.empty((len(mesh.loops),2),np.float32)
    vi=np.empty(len(mesh.loops),np.int32)
    mesh.uv_layers.active.data.foreach_get("uv",uv.ravel())
    mesh.loops.foreach_get("vertex_index",vi)
    assert np.allclose(uv[:,0],co[vi,0]/d["length_m"],atol=1e-6)
    assert np.allclose(uv[:,1],co[vi,1]/d["width_m"]+.5,atol=1e-6)
    packed=0
    for node in ground.data.materials[0].node_tree.nodes:
        if node.type=="TEX_IMAGE":
            assert node.image.packed_file
            path=state+"/"+node.label+".png"
            assert hashlib.sha256(node.image.packed_file.data).hexdigest()==manifest["sha256"][path]
            assert (node.image.colorspace_settings.name=="sRGB")==(node.label=="albedo")
            packed+=1
    assert packed==3
    done=[]
    triangle_count=0
    kinds={}
    h=hashlib.sha256()
    for item in p["details"]:
        obj=scene.objects[item["id"]]
        assert fits(d,item["x"],item["y"],item["radius_m"],done)
        done.append(item)
        assert obj.name==item["id"] and obj["weather_kind"]==item["kind"]
        assert np.allclose(obj.location,(item["x"],item["y"],height(item["x"],item["y"])),atol=1e-5)
        assert np.allclose(obj.scale,(1,1,1)) and np.allclose(obj.rotation_euler,(0,0,0))
        assert len(obj.data.materials)>0 and len(obj.data.uv_layers)>0
        assert not obj.data.validate(verbose=False)
        verts=np.empty((len(obj.data.vertices),3),"f4")
        obj.data.vertices.foreach_get("co",verts.ravel())
        assert np.isfinite(verts).all() and len(verts)>2
        assert np.max(np.linalg.norm(verts[:,:2],axis=1))<=item["radius_m"]+.00001
        assert verts[:,2].min()<.055
        h.update(verts.tobytes())
        triangle_count+=len(obj.data.loop_triangles)
        kinds[item["kind"]]=kinds.get(item["kind"],0)+1
    assert len(done)==len(bpy.data.collections["SW_Details"].objects)
    for key in ("player","low","reverse","plan"):
        assert "SW_"+key in scene.objects
    for key in ("player","reverse"):
        x,y,eye=scene.objects["SW_"+key].location
        assert abs(eye-height(x,y)-1.62)<.0001
    result=dict(blender=bpy.app.version_string,name=d["name"],state=state,packed_maps=packed,
                details=len(done),detail_triangles=triangle_count,kinds=kinds,
                ground_triangles=len(mesh.loop_triangles),mesh_fingerprint=h.hexdigest(),
                cameras=[s.name for s in scene.objects if s.type=="CAMERA" and s.name.startswith("SW_")])
    with report.open("x",encoding="utf8") as f:
        json.dump(result,f,indent=2)
    print("WEATHER_REOPENED",json.dumps(result,ensure_ascii=True))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("blender")
    ap.add_argument("output",type=Path)
    ap.add_argument("--ppm",type=int,default=36)
    ap.add_argument("--render",action="store_true")
    ap.add_argument("--repeat",action="store_true")
    ap.add_argument("--exchange",action="store_true")
    args=ap.parse_args()
    dest=args.output.resolve()
    dest.mkdir(parents=True,exist_ok=False)
    source=dest/"street"
    flags=[args.blender,"-b","--factory-startup","--disable-autoexec","--offline-mode","-t","4","--python-exit-code","1"]
    def run(script,*cli,master=None):
        cmd=flags+([master] if master else [])+["-P",script,"--",*cli]
        subprocess.run([str(v) for v in cmd],check=True)
    run(SCRIPTS/"weather.py","build",ROOT/"examples/tanners-bend/brief.json",source,
        "--ppm",args.ppm,"--only","rain")
    run(SCRIPTS/"weather.py","verify",source)
    fingerprints=[]
    for i in range(1+int(args.repeat)):
        master=dest/f"wet-{i}.blend"
        report=dest/f"reopened-{i}.json"
        opts=["--render",dest/"player.png","--width",896,"--samples",6] if args.render and i==0 else []
        run(SCRIPTS/"blender_weather.py",source,master,*opts)
        run(Path(__file__).resolve(),"reopen",source,report,master=master)
        fingerprints.append(json.loads(report.read_text(encoding="utf8"))["mesh_fingerprint"])
        if args.exchange and i==0:
            run(SCRIPTS/"blender_exchange.py",master,dest/"exchange")
            from unreal_study import inspect
            assert inspect(dest/"exchange")["detail_count"]>0
    assert len(set(fingerprints))==1, "Geometry changed on repeat"
    print("WEATHER_OK",dest)


if __name__=="__main__":
    if "--" in sys.argv and sys.argv[sys.argv.index("--")+1:][:1]==["reopen"]:
        reopen(Path(sys.argv[-2]),Path(sys.argv[-1]))
    else:
        main()
