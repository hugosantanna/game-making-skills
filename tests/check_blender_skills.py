import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import os
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(blender, output, names, repeat=False):
    output.mkdir(parents=True, exist_ok=False)
    scripts = ROOT / "skills"
    with tempfile.TemporaryDirectory(prefix="skills-test-", ignore_cleanup_errors=True) as raw:
        home = Path(raw)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", BLENDER_USER_CONFIG=str(home/"config"),
                   BLENDER_USER_SCRIPTS=str(home/"scripts"), BLENDER_USER_DATAFILES=str(home/"data"))
        def py(skill, *args):
            script = {"create-city":"city", "create-street-life":"street", "create-character-reference":"encounters/enemy"}[skill]
            subprocess.run([sys.executable,"-B","-X","utf8",str(scripts/skill/"scripts"/(script+".py")),*map(str,args)],
                           cwd=output, env=env, check=True)
        def measurements(result):
            result.check_returncode()
            report = json.loads(next(line.removeprefix("ENEMY_REPORT ") for line in result.stdout.splitlines()
                                     if line.startswith("ENEMY_REPORT ")))
            for key in ("blend", "render"):
                report.pop(key, None)
            return report
        def model(skill, family, source, label, *args):
            script = scripts / skill / "scripts" / ("blender_"+family+".py")
            if family == "enemy":
                script = script.parent / "creatures" / script.name
            target = output / (label+".blend")
            cmd = [str(blender),"-b","--factory-startup","--disable-autoexec","--offline-mode","-t","3",
                   "--python-exit-code","1","-P",str(script),"--",str(source),str(target),*args]
            result = subprocess.run(cmd,cwd=output,env=env,encoding="utf8",errors="replace",capture_output=True)
            print(result.stdout[-1400:],result.stderr[-1400:],flush=True)
            result.check_returncode()
            if not target.is_file() or target.stat().st_size < 1024:
                raise ValueError(f"No usable {target.name}")
            if family == "enemy":
                report = measurements(result)
                if repeat:
                    again = [*cmd[:-1], str(home/(label+".blend"))]
                    second = subprocess.run(again,cwd=output,env=env,encoding="utf8",errors="replace",capture_output=True)
                    if measurements(second) != report:
                        raise ValueError(f"Inconsistent same-seed measurements for {label}")
                    print("Matching measurements on second build:",label,flush=True)
                timing = json.loads((source.parent/"timing.json").read_text(encoding="utf8"))
                expected = {m["id"]:{w["phase"]:w["last_frame"]-w["first_frame"]+1 for w in m["windows"]}
                            for m in timing["moves"]}
                actual = {a["id"]:a["frames"] for a in report["attacks"]}
                if report["fps"] != timing["frame_rate"] or actual != expected:
                    raise ValueError(f"Attack frames differ from the simulated moves for {label}")
                (source.parent/"blender-report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
                motion = source.parent / "motion-report.json"
                digest = hashlib.sha256(target.read_bytes()).digest()
                inspect = cmd[:cmd.index("-P")+1] + [str(script.with_name("check_motion.py")), "--", str(target), str(motion)]
                subprocess.run(inspect, cwd=output, env=env, check=True)
                stats = json.loads(motion.read_text(encoding="utf8"))
                if not stats["passed"] or stats["body"] != label or stats["fps"] != timing["frame_rate"]:
                    raise ValueError(f"Motion check did not match the saved {label} rig")
                end = max(a["start_frame"] + sum(a["frames"].values()) for a in report["attacks"])
                if stats["first_frame"] != 1 or stats["last_frame"] != end or stats["frames_checked"] != end:
                    raise ValueError(f"Incomplete motion check for {label}")
                if digest != hashlib.sha256(target.read_bytes()).digest():
                    raise ValueError(f"Inspection changed the master file for {label}")
        if "city" in names:
            py("create-city","build",ROOT/"examples/lantern-quay/brief.json",output/"city")
            model("create-city","city",output/"city/plan.json","district")
        if "street" in names:
            py("create-street-life","build",ROOT/"examples/dyers-row/brief.json",output/"street")
            for phase in ("delivery","market","night"):
                model("create-street-life","street",output/"street/staging.json",phase,"--phase",phase)
        if "enemy" in names:
            py("create-character-reference","concepts",ROOT/"examples/reedmaw/brief.json",output/"choices")
            for path in sorted((output/"choices").glob("?-*.json")):
                body = json.loads(path.read_text(encoding="utf8"))["body"]
                py("create-character-reference","build",path,output/body)
                model("create-3d-character","enemy",output/body/"monster.json",body)
    print("Saved and reopened",len(list(output.glob("*.blend"))),"Blender files in",output)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description="Optional Blender smoke test using the included fictional briefs.")
    cli.add_argument("blender",help="Blender executable name or absolute path")
    cli.add_argument("output",type=Path,help="New folder for the prototype files")
    cli.add_argument("--only",choices=["city","street","enemy"])
    cli.add_argument("--repeat", action="store_true", help="Regenerate each monster in another Blender process and compare measurements")
    a=cli.parse_args()
    run(a.blender,a.output.resolve(),[a.only] if a.only else ["city","street","enemy"],a.repeat)
