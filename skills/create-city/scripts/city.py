"""Turn a measured graph into an editable, self-contained city proposal."""
import math
from collections import Counter
from layout import generate, starter
from pack import run, encode
from sheet import page, esc, DETAIL

COLORS = ["#457772", "#ac6246", "#607590", "#997943", "#866588", "#466255"]


def map_sheet(d, plan):
    districts = {k: COLORS[i % len(COLORS)] for i, k in enumerate(d["districts"])}
    walk = plan["walk"]
    nodes = plan["nodes"]
    pts = [p for item in plan["roads"] + plan["plots"] + plan["sites"] for p in item["ring"]]
    xa, xb = min(x for x,y in pts), max(x for x,y in pts)
    ya, yb = min(y for x,y in pts), max(y for x,y in pts)
    width, height = xb-xa, yb-ya
    unit = max(width/135, height/105, .1)
    m = 7*unit
    grid = 10 ** math.floor(math.log10(max(width,height)/5))
    if max(width,height)/grid > 25:
        grid *= 5
    line = lambda points: " ".join(f"{x:.4f},{-y:.4f}" for x,y in points)
    svg = [f'<svg viewBox="{xa-m} {-yb-m} {width+2*m} {height+2*m}" aria-label="Site plan, north up">',
           f'<defs><pattern id="grid" width="{grid}" height="{grid}" patternUnits="userSpaceOnUse"><path d="M0 {grid}V0H{grid}" fill="none" stroke="#e1e2d8" stroke-width="{.11*unit}"/></pattern>',
           f'<pattern id="keep" width="{unit}" height="{unit}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path stroke="#a53c24" stroke-width="{.24*unit}" d="M0 0V{unit}"/></pattern></defs>',
           f'<rect x="{xa-m}" y="{-yb-m}" width="{width+2*m}" height="{height+2*m}" fill="url(#grid)"/>']
    for r in plan["roads"]:
        coords = line([nodes[r["a"]],nodes[r["b"]]])
        svg.append(f'<polyline points="{coords}" stroke="#e4dcc8" stroke-width="{r["width"]}" stroke-linecap="butt"/>')
    for s in plan["sites"]:
        color = {"square":"#e5c999","reserve":"url(#keep)","landmark":"#283c3a"}[s["kind"]]
        x,y = s["xy"]
        svg.append(f'<polygon points="{line(s["ring"])}" stroke="#785832" stroke-width="{.14*unit}" fill="{color}"/>')
        svg.append(f'<text x="{x}" y="{-y-1}" text-anchor="middle" font-size="{1.6*unit}" paint-order="stroke" stroke="#fffdf6" stroke-width="{.56*unit}">{esc(s["name"])}</text>')
    svg.append('<g id="lots">')
    for lot in plan["plots"]:
        info = esc(f'{lot["id"]} · {lot["use"]} · {lot["district"]} · {lot["width"]:.1f} × {lot["depth"]:.1f} m · {lot["floors"]} storeys · {lot["roof"]} roof')
        x,y,z = lot["entrance"]
        svg.append(f'<polygon points="{line(lot["ring"])}" fill="{districts[lot["district"]]}" fill-opacity=".88" stroke="#fffdf6" stroke-width=".12" tabindex="0" aria-label="{info}" data-detail="{info}"><title>{info}</title></polygon>')
        svg.append(f'<circle cx="{x}" cy="{-y}" r=".32" fill="#ffdf87" stroke="#273d37" stroke-width=".10"/>')
    svg.append('</g><g id="walk">')
    svg.append(f'<polyline points="{line([nodes[k] for k in walk["nodes"]])}" fill="none" stroke="#963b21" stroke-width="{.40*unit}" stroke-dasharray="{1.1*unit} {.36*unit}"/>')
    used = set()
    for stop in walk["stops"]:
        x,y,z = stop["xyz_m"]
        if (x,y) in used:
            continue
        used.add((x,y))
        svg.append(f'<circle cx="{x}" cy="{-y}" r="{1.38*unit}" fill="#fffdf6" stroke="#963b21" stroke-width="{.24*unit}"/>')
        svg.append(f'<text fill="#963b21" font-weight="bold" text-anchor="middle" font-size="{1.27*unit}" x="{x}" y="{-y+.44*unit}">{stop["id"][1:]}</text>')
    svg.append(f'</g><path stroke="#1d3031" stroke-width="{.36*unit}" d="M{xa} {-ya+3*unit}h{grid}"/>')
    svg.append(f'<text x="{xa+grid+unit}" y="{-ya+3.6*unit}" font-size="{1.7*unit}">{grid:g} m</text>')
    svg.append(f'<text x="{xb}" y="{-yb-2*unit}" font-size="{1.9*unit}">N ↑</text></svg>')
    chips = " &nbsp; ".join(f'<span style="color:{v}">● {esc(k)}</span>' for k,v in districts.items())
    body = f"""<div class="line"><p>{esc(d['story'])}</p><span class="tag">{len(plan['plots'])} plots · {walk['length_m']:.1f} m walk</span></div>
<nav><button aria-pressed="true" data-layer="lots">Plots</button><button aria-pressed="true" data-layer="walk">Walk</button> &nbsp; {chips}</nav>
<figure><div class="zoom"><button data-zoom="out" aria-label="Zoom out">−</button><button data-zoom="reset">Fit map</button><button data-zoom="in" aria-label="Zoom in">+</button></div>
<div class="viewport" tabindex="0" aria-label="Pan site plan">{''.join(svg)}</div><figcaption id="info" aria-live="polite">Select a plot for its use and dimensions. Gold dots mark entrances. Hatching marks reserved ground.</figcaption></figure>
<h2>The walk</h2><p>Start with the first {walk['pilot_m']:.1f} m. Revisit the same stops in both directions and at a different hour.</p>
<div class="scroll"><table><thead><tr><th>Stop</th><th>Along route</th><th>Look toward</th><th>Height above datum</th><th>Heading</th></tr></thead><tbody>"""
    for stop in walk["stops"]:
        body += f'<tr><td>{stop["id"]}</td><td>{stop["at_m"]:.1f} m</td><td>{esc(stop["target"])}</td><td>{stop["xyz_m"][2]:.2f} m</td><td>{stop["yaw_deg"]:.1f}°</td></tr>'
    body += f'</tbody></table></div><h2>Site evidence</h2><p>{esc(d["evidence"])}</p><a href="plan.json">Plot geometry</a> &nbsp; · &nbsp; <a href="walk.json">Camera transforms</a>'
    return page(d["name"], "Urban layout", body, DETAIL + """
document.querySelectorAll('[data-layer]').forEach(b=>b.onclick=()=>{
 const on=b.getAttribute('aria-pressed')!=='true';
 b.setAttribute('aria-pressed',String(on));
 document.getElementById(b.dataset.layer).style.display=on?'':'none';
})""")


def build(d):
    plan = generate(d)
    walk = plan["walk"]
    spots = "\n".join(f'- {s["name"]} ({s["kind"]}) at {s["xy"]} m' for s in plan["sites"]) or "- No reserved sites supplied"
    mix = Counter(p["use"] for p in plan["plots"])
    tasks = "\n".join(f"- {use} × {count}" for use,count in mix.items()) or "- No plots fit the supplied site. Resolve the constraints first."
    notes = f"""# {d['name']}

{d['story']}

{d['evidence']}

## Astra · Plan

Walk {' → '.join(d['walk'])}. Test the first {walk['pilot_m']:.1f} m at player height. Keep the two or three design choices separate until the user chooses one. Check the measured design with the user before production.

{spots}

## Claude · Blockout and kit

Use the plot IDs, entrances and grade in plan.json. Look for the cause of variation in each frontage. Preserve open space and sightlines. The proposed mix is

{tasks}

## Astra · Verify

Compare the reopened Blender scene against the plan and return failed dimensions to Claude. Obtain approval before importing. Repeat the {len(walk['stops'])} camera stops in walk.json at the same lens and hour. Check clearances, slope, sightlines and frame times in the game. The walk covers {walk['length_m']:.1f} horizontal metres. Z uses a planar approximation. Unreal coordinates are local centimetres and require the project's origin and orientation.

This pack records a proposal. No choices, engine tests or approvals are implied.
"""
    return {"plan.json":encode(plan), "walk.json":encode(walk), "index.html":map_sheet(d,plan), "HANDOFF.md":notes}


if __name__ == "__main__":
    run("Create City", starter, build, "Lantern Quay")
