"""Keep a local production record for one asset. Decisions refer to the exact files shown."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

STEPS = ("directions","drawings","model","import","world","final")
LEADS = ("Astra artist","Astra artist","Claude Opus 5.6 in Blender CLI","Codex","Codex","Codex")
IMAGES = {".png",".jpg",".jpeg",".webp",".svg",".exr"}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def hash_file(path):
    h = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda:file.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def current(book):
    return [book["history"][i] for i in book["active"]]


def verify(folder, rows):
    for row in rows:
        for name, digest in row["files"].items():
            path = folder / name
            need(path.is_file() and hash_file(path)==digest, f'{row["id"]} changed or went missing. Reopen {row["stage"]} before continuing.')


def waiting(rows):
    return rows and rows[-1]["stage"] in STEPS[:3] and not rows[-1].get("decision")


def submit(args, folder, book, rows):
    i = len(rows)
    need(not waiting(rows),"Wait for the user's decision on the current revision.")
    need(i < len(STEPS) and args.stage == STEPS[i],"Use status to see the current step.")
    need(args.agent.strip() and args.note.strip(),"Record the actual maker and Astra's checks.")
    files = {}
    for src in args.files:
        p = src.resolve(strict=True)
        need(p.is_file() and p.stat().st_size and p != folder/"production.json", "Supply actual nonempty work files.")
        try:
            key = Path(os.path.relpath(p, folder)).as_posix()
        except ValueError:
            key = p.as_posix()
        files[key] = hash_file(p)
    need(len(files) == len(args.files), "Duplicate input path.")
    suffixes = {Path(n).suffix.lower() for n in files}
    if i==0:
        need(2 <= len(files) <= 3 and len(set(files.values()))==len(files), "Supply two or three different directions in letter order.")
    else:
        need(suffixes & IMAGES,"Include actual drawings or captures.")
    if i==2:
        need(".blend" in suffixes,"Include the editable Blender master.")
        need(all(r["agent"].casefold()!=args.agent.strip().casefold() for r in rows),"The modeller must differ from the artist.")
    if i in (3,4,5):
        need(rows[2]["agent"].casefold()!=args.agent.strip().casefold(),
             "Codex implements and tests in the engine. The Blender modeler cannot own this step.")
    revision = f"{args.stage}-{len(book['history'])+1}"
    book["active"].append(len(book["history"]))
    book["history"].append(dict(id=revision,stage=args.stage,role=LEADS[i],agent=args.agent.strip(),
                                checks=args.note.strip(),files=files,based_on=[r["id"] for r in rows]))


def decide(args, book, rows):
    need(waiting(rows) and rows[-1]["id"]==args.revision, "This exact revision is not awaiting a decision.")
    row = rows[-1]
    reply = args.reply.strip()
    need(reply and not any(r.get("decision")==reply for r in book["history"]), "Use a unique reference to the actual user reply.")
    if row["stage"]=="directions":
        letters = "ABC"[:len(row["files"])]
        need(args.choice in list(letters), "Record the chosen letter.")
        row["choice"] = args.choice
        row["chosen_file"] = list(row["files"])[letters.index(args.choice)]
    else:
        need(args.choice is None, "A choice is only used for directions.")
    row["decision"] = reply


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path, help="One local production record directory per job")
    sub = cli.add_subparsers(dest="command",required=True)
    sub.add_parser("status")
    s = sub.add_parser("submit")
    s.add_argument("stage",choices=STEPS)
    s.add_argument("--agent",required=True)
    s.add_argument("--files",type=Path,nargs="+",required=True)
    s.add_argument("--note",required=True)
    s = sub.add_parser("decide")
    s.add_argument("revision")
    s.add_argument("--choice",choices=list("ABC"))
    s.add_argument("--reply",required=True,help="Actual owner reply reference, unique to this decision")
    s = sub.add_parser("reopen")
    s.add_argument("stage",choices=STEPS)
    s.add_argument("--reason",required=True)
    a = cli.parse_args()
    folder = a.work.resolve()
    target = folder/"production.json"
    need(not target.is_symlink(),"Use a regular local record.")
    old = target.read_bytes() if target.exists() else None
    book = json.loads(old.decode("utf8")) if old is not None else dict(version=1,history=[],active=[])
    rows = current(book)
    need(book["version"]==1 and tuple(r["stage"] for r in rows)==STEPS[:len(rows)],"Unrecognized production record.")
    if a.command=="reopen":
        i = STEPS.index(a.stage)
        need(i<len(rows) and a.reason.strip(),"Specify an existing stage and why it needs revision.")
        rows[i]["reopened"] = a.reason.strip()
        del book["active"][i:]
    verify(folder,current(book))
    if a.command=="submit":
        submit(a,folder,book,rows)
    elif a.command=="decide":
        decide(a,book,rows)
    if a.command!="status":
        folder.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile("w",dir=folder,encoding="utf8",delete=False) as f:
            tmp = Path(f.name)
            json.dump(book,f,indent=2,ensure_ascii=False)
        try:
            need(old==(target.read_bytes() if target.exists() else None),"Record changed. Check status.")
            tmp.replace(target)
        finally:
            tmp.unlink(missing_ok=True)
    rows = current(book)
    if rows:
        print("Current",rows[-1]["id"])
    if waiting(rows):
        print("Awaiting the user's choice" if len(rows)==1 else "Awaiting the user's approval")
    elif len(rows)==len(STEPS):
        print("Final Astra check recorded.")
    else:
        print("Next",STEPS[len(rows)],"—",LEADS[len(rows)])


if __name__=="__main__":
    try:
        run()
    except (ValueError,OSError,KeyError,IndexError,TypeError) as exc:
        sys.exit(f"Stopped: {exc}")
