"""Isolated replay of the pinned forum loop with a witness at the profile extruder."""
import ast
import json
from pathlib import Path
import sys


def main():
    root=Path.cwd()
    tools=root/"District/Tools"
    sys.path.insert(0,str(tools))
    import arcades as lib
    if lib.ROOT.resolve() != tools.parent.resolve():
        raise ValueError("Incorrect export directory")
    lib.surfaces.update(json.loads((root/"materials.json").read_bytes()))
    recorded={}
    profile=lib.Frame.profile

    def witness(frame, material, path, y, depth, *args, **kwargs):
        if (frame.mesh.name in {"Stoa_"+str(k) for k in range(4)} and abs(y)<.65
                and material in ("Mortar","OldBrick","RedBrick","Limestone")
                and min(z for x,z in path)>5.46):
            recorded.setdefault(frame.mesh.name,[]).append([material,y,depth,path])
        return profile(frame,material,path,y,depth,*args,**kwargs)

    lib.Frame.profile=witness
    tree=ast.parse((tools/"forum.py").read_bytes())
    loops=[node for node in ast.walk(tree) if isinstance(node,ast.For)
           and any(isinstance(n,ast.Constant) and n.value=="Stoa_" for n in ast.walk(node))]
    if len(loops)!=1:
        raise ValueError("Cannot isolate the forum porticoes")
    exec(compile(ast.Module(body=loops,type_ignores=[]), "forum.py", "exec"),dict(vars(lib)))
    meta=dict(meshes=lib.mesh_records,actors=lib.chunks,lights=lib.lights,sections=recorded)
    (root/"export.json").write_text(json.dumps(meta,allow_nan=False,sort_keys=True),encoding="utf8")


if __name__=="__main__":
    main()
