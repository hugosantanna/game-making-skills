"""Create original monster candidates or a measured combat prototype pack."""
from pathlib import Path
from pack import encode, read, write_new, run, pack_files
from sheet import page, esc
from encounter import FORMS, starter, form, simulate, validate
from brain import trials

TITLE = "Create Enemy"
STYLE = """
.creature{display:block;width:100%;min-height:130px;min-width:0;background:radial-gradient(ellipse,#f8f5e9,#eeeadc);border-radius:3px}
.swatch{display:inline-block;width:26px;height:12px;margin-right:3px;border-radius:2px}
.sign{font:600 12px ui-monospace,monospace;text-transform:uppercase;letter-spacing:.08em;color:#116b65}
.intro{display:grid;grid-template-columns:1.2fr 1fr;gap:24px;align-items:center}
.stats{margin:1rem 0;display:flex;gap:.75rem;flex-wrap:wrap}
.stats div{padding:6px 14px;border-left:2px solid #c9cfc2}
.stats b{display:block;font:normal 24px Georgia,serif}
.beats{height:12px;display:flex;border-radius:2px;overflow:hidden;margin:.8rem 0}.beats i{display:block}
label{display:flex;align-items:center;gap:12px;font-size:14px;margin:.7rem 0}input[type=range]{flex:1;min-width:55px;accent-color:var(--teal)}
.warning{border-left:3px solid #a53c24;padding-left:12px;color:#833620}
@media(max-width:740px){.intro{grid-template-columns:1fr}}
"""


def picture(d):
    from silhouettes import illustration
    return '<div class="creature">'+illustration(d)+'</div>'


def palette(d):
    return ''.join(f'<i class="swatch" title="{c}" style="background:{c}"></i>' for c in d["palette"])


def choices(d):
    from silhouettes import illustration
    validate(d)
    files = {}
    html = f'<p>{esc(d["habitat"])}. {esc(d["motif"])}.</p><h2>Choose a silhouette</h2><div class="grid">'
    for letter, kind in zip("ABC",FORMS):
        row = d if kind==d["body"] else form(d,kind)
        validate(row)
        name = f"{letter}-{kind}.json"
        files[name] = encode(row)
        sketch = f"{letter}-{kind}.svg"
        files[sketch] = illustration(row) + "\n"
        html += f"""<article><div class="line"><span class="tag">Direction {letter}</span><span>{palette(row)}</span></div>
<h3>{kind.capitalize()}</h3><div class="creature">{files[sketch]}</div>
<p class="sign">{esc(row['role'])} · {row['height_m']:g} m</p>
<p>{esc(row['behavior'])}</p>
<p class="small">Weak point &nbsp; {row['weak_point']}<br>{len(row['attacks'])} attacks · {row['hp']} HP</p>
<a href="{sketch}">Drawing {letter}</a> &nbsp; · &nbsp; <a href="{name}">Editable design</a></article>"""
    html += '</div><p>These are shape studies. Choose one or ask for a revision before development. Preserve the selected file and work in a new revision.</p>'
    files["index.html"] = page(d["name"],"Monster silhouettes",html,style=STYLE+" .creature svg{width:100%;display:block;height:auto}")
    files["HANDOFF.md"] = ("# "+d["name"]+"\n\nAstra presents A, B and C. Record the user’s actual choice, then develop the selected JSON into consistent measured views. The editable alternatives contain example values. No choice or approval is recorded by this pack.\n")
    return files


def direction_pack(args):
    files = pack_files(read(args.brief), choices, TITLE+" directions")
    args.folder.mkdir(parents=True,exist_ok=False)
    for name,content in files.items():
        write_new(args.folder/name,content)
    print("Three candidates in",args.folder.resolve())


def add_options(commands):
    c = commands.add_parser("concepts",help="Offer three distinct illustrated body plans")
    c.add_argument("brief",type=Path)
    c.add_argument("folder",type=Path)
    c.set_defaults(action=direction_pack)


def move_card(a, stats, d):
    spans = stats["windows"]
    bands = ''.join(f'<i style="background:{color};flex:{s["last_frame"]-s["first_frame"]+1}"></i>'
                    for s,color in zip(spans,("#dbab56","#ad462a","#427d72")))
    labels = " &nbsp; · &nbsp; ".join(f'{s["phase"].capitalize()} {s["first_frame"]}–{s["last_frame"]}' for s in spans)
    name = esc(a["name"])
    warning = ''.join(f'<p class="warning">{esc(s)}</p>' for s in stats["warnings"])
    return f"""<article data-wind="{spans[0]['last_frame']}" data-end="{spans[1]['last_frame']}">
<div class="line"><span class="tag">{a['damage']} damage · {a['reach_m']:g} m · {a['arc_deg']:g}°</span><span class="small">{stats['hits_to_defeat']} hits to defeat</span></div>
<h3>{name}</h3><p>{esc(a['tell'])}. {esc(a['counter'])}.</p>
<div class="beats">{bands}</div><small>{labels}</small>
<label>Frame <input type="range" aria-label="Scrub {name}" min="1" max="{spans[-1]['last_frame']}" value="1"><output>1 · Windup</output></label>
<p class="small">Available movement {stats['available_m']:.2f} m. Sidestep needs {stats['required_m']['sidestep']:.2f} m, retreat needs {stats['required_m']['retreat']:.2f} m.</p>{warning}</article>"""


def detail(d, timing):
    stats = [(f'{d["height_m"]:g} m',"Height"),(d["hp"],"Health"),(f'{d["speed_mps"]:g} m/s',"Speed"),(d["weak_point"].title(),"Weak spot")]
    strip = ''.join(f'<div><b>{amount}</b><small>{label}</small></div>' for amount,label in stats)
    body = f"""<div class="intro">{picture(d)}<section><div class="line"><span class="tag">{esc(d['body'])} · {esc(d['role'])}</span><span>{palette(d)}</span></div>
<h2>{esc(d['habitat'])}</h2><p>{esc(d['anatomy'])}</p><p>{esc(d['behavior'])}</p><div class="stats">{strip}</div>
<p class="small">{esc(d['motif'])}</p></section></div><h2>Read the attack</h2>
<p>Scrub each attack at {d['frame_rate']} fps. The model assumes a {d['player']['reaction_s']:g} s reaction time and movement at {d['player']['move_mps']:g} m/s in an open arena.</p><div class="grid">"""
    body += ''.join(move_card(a,row,d) for a,row in zip(d["attacks"],timing["moves"]))
    body += '</div><h2>Simulated responses</h2><p>Damage taken when the player waits, retreats or steps sideways after tracking stops.</p><div class="scroll"><table><thead><tr><th>Move</th><th>Wait</th><th>Retreat</th><th>Sidestep</th></tr></thead><tbody>'
    for a in d["attacks"]:
        body += '<tr><td>'+esc(a["name"])+'</td>'+''.join(f'<td>{r["damage"]}</td>' for r in timing["trials"] if r["attack"]==a["id"])+'</tr>'
    body += '</tbody></table></div><p class="small">These are frame-based simulations. Engine animation, collision, terrain, navigation and actual player reactions still need testing.</p><a href="monster.json">Monster spec</a> &nbsp; · &nbsp; <a href="timing.json">Frame events</a>'
    return page(d["name"],"Enemy design",body,"""
document.querySelectorAll('article').forEach(el=>{
 const s=el.querySelector('input'), o=el.querySelector('output');
 s.oninput=()=>{const f=Number(s.value);o.value=f+' · '+(f<=Number(el.dataset.wind)?'Windup':f<=Number(el.dataset.end)?'Active':'Recovery')};
});""",STYLE+' .creature svg{display:block;width:100%;height:auto}')


def build(d):
    from silhouettes import illustration
    t = simulate(d)
    t["trials"] = trials(d)
    for row in t["moves"]:
        for r in t["trials"]:
            if r["attack"] == row["id"] and r["response"] in row["walking_exits"] and r["damage"]:
                msg = f'{r["response"]} fails at the actual frame rate'
                row["warnings"].append(msg)
                t["warnings"].append(row["id"]+" — "+msg)
    attacks = "\n".join(f'- {a["name"]} — {a["tell"]}. {a["counter"]}. Reach {a["reach_m"]} m, arc {a["arc_deg"]}°, lock {a["lock_s"]} s after the cue.' for a in d["attacks"])
    risks = "\n".join("- "+s for s in t["warnings"]) or "No warnings under the supplied assumptions. Test again in the game."
    text = f"""# {d['name']}

## Astra · Intent and drawings

{d['habitat']}. {d['motif']}. {d['anatomy']}
The role is {d['role']}. {d['behavior']}
Show the user the measured design including front, side, back, contact points, scale, reach and attack poses. Resolve the design before authorizing production.

## Claude · Blender

Work from the approved sheets. Use a standing height of {d['height_m']} m including ornaments. Mark the {d['weak_point']} weak point. Hide, plates and signal use {', '.join(d['palette'])}. Verify the poseable master, feet, deformations and attack poses at {d['frame_rate']} fps. Report any proxy limitations.

{attacks}

## Astra · Play test

Compare actual renders and dimensions with the approved design. Get the user's model approval before import. Give each attack one damage opportunity per target. Test line of sight, startup, lock, escape, impact, recovery, stagger, defeat and reset. The reward is {d['reward']}. Compare player-height footage with timing.json.

{risks}

This is a proposed design. It contains no approval, engine asset or live combat telemetry.
"""
    return {"monster.json":encode(d),"timing.json":encode(t),"silhouette.svg":illustration(d)+"\n",
            "index.html":detail(d,t),"HANDOFF.md":text}


if __name__ == "__main__":
    run(TITLE,starter,build,"Reedmaw",add_options,{TITLE+" directions":choices})
