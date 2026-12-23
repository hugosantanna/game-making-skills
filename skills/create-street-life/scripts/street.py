"""Stage a working street from a measured brief, with time-of-day variants."""
from collections import Counter
import csv
import io
from pack import run, encode
from sheet import page, esc, DETAIL
from staging import starter, generate, HOURS


def item_csv(result):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["phase","id","kind","trade","role","width_m","depth_m","height_m","ue_x_cm","ue_y_cm","ue_z_cm","ue_yaw_deg","color"])
    def plain(s):
        return "'"+s if s.lstrip().startswith(("=","+","-","@")) else s
    for phase, items in result["phases"].items():
        for row in items:
            writer.writerow([phase,row["id"],row["kind"],plain(row["trade"]),plain(row["role"]),
                             row["width_m"],row["depth_m"],row["height_m"],*row["unreal_cm"],row["unreal_yaw_deg"],row["color"]])
    return out.getvalue()


def scene(d, result, phase):
    length, width, clear = d["length_m"], d["width_m"], d["clear_m"]
    scale = max(length/78,.35)
    pad = 3*scale
    svg = [f'<svg viewBox="{-scale} {-width/2-pad} {length+2*scale} {width+2*pad}" aria-label="{phase} placements">',
           f'<rect x="0" y="{-width/2}" width="{length}" height="{width}" fill="#e8e1d4"/>',
           f'<rect x="0" y="{-clear/2}" width="{length}" height="{clear}" fill="#d4e5df"/>']
    for a,b in d["quiet"]:
        svg.append(f'<rect x="{a}" y="{-width/2}" width="{b-a}" height="{width}" fill="#f7f3e8" opacity=".84"/>')
    for a,b in d["crossings"]:
        svg.append(f'<rect x="{a}" y="{-width/2}" width="{b-a}" height="{width}" fill="#d4e5df"/>')
    for s in d["shops"]:
        a,b = s["span"]
        sign = -1 if s["side"]=="left" else 1
        svg.append(f'<path d="M{a} {sign*width/2}H{b}" stroke="{s["color"]}" stroke-width=".2"/>')
        svg.append(f'<text text-anchor="middle" font-size="{min(scale,(b-a)*1.5/len(s["trade"]))}" y="{sign*(width/2+1.2*scale)+.25*scale}" x="{(a+b)/2}">{esc(s["trade"])}</text>')
        svg.append(f'<rect x="{s["door"]-d["door_width_m"]/2}" y="{-width/2-.1 if sign<0 else clear/2}" width="{d["door_width_m"]}" height="{(width-clear)/2+.1}" fill="#d4e5df"/>')
    svg.append(f'<path d="M0 0H{length}" stroke="#62847a" stroke-dasharray=".7 .4" stroke-width=".08"/>')
    items = result["phases"][phase]
    for i in items:
        x,y,w,h = i["x"],-i["y"],i["width_m"],i["depth_m"]
        info = esc(f'{i["trade"]} · {i["kind"]} · {i["role"]} · {x:.2f} m from the start')
        attrs = f'fill="{i["color"]}" stroke="#1d3031" stroke-width=".055" tabindex="0" aria-label="{info}" data-detail="{info}"'
        if i["kind"]=="person":
            svg.append(f'<circle cx="{x}" cy="{y}" r="{w/2}" {attrs}><title>{info}</title></circle>')
        elif i["kind"]=="lamp":
            svg.append(f'<circle cx="{x}" cy="{y}" r="{w}" fill="#f8bd4c" stroke="#ba6a16" stroke-width=".1" data-detail="{info}" tabindex="0"><title>{info}</title></circle>')
        else:
            svg.append(f'<rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx=".075" {attrs}><title>{info}</title></rect>')
    svg.append('</svg>')
    return ''.join(svg)


def board(d, result):
    tabs, layers = [], []
    for phase,items in result["phases"].items():
        current = phase=="market"
        tabs.append(f'<button data-name="{phase}" aria-pressed="{str(current).lower()}">{phase} · {len(items)}</button>')
        layers.append(f'<div data-phase="{phase}" {"" if current else "hidden"}>{scene(d,result,phase)}</div>')
    body = f"""<p>{esc(d['story'])}</p>
<div class="line"><nav>{''.join(tabs)}</nav><span class="tag">{d['length_m']:g} m street · {d['clear_m']:g} m clear</span></div>
<figure><div class="zoom"><button data-zoom="out" aria-label="Zoom out">−</button><button data-zoom="reset">Fit map</button><button data-zoom="in" aria-label="Zoom in">+</button></div>
<div class="viewport" tabindex="0" aria-label="Pan street plan">{''.join(layers)}</div><figcaption id="info" aria-live="polite">Select an item to see its role. Circles are people, gold marks lamps and green marks clear passage.</figcaption></figure>
<h2>Work on the street</h2><div class="grid">"""
    for s in d["shops"]:
        body += f"""<article><span class="tag">{esc(s['side'])} · {s['door']:g} m</span><h3>{esc(s['trade'].capitalize())}</h3>
<p>{esc(s['job'])}</p><p class="small">{esc(s['sound'])}. {esc(s['wear'])}.</p><b>After dusk &nbsp; {esc(s['night'])}</b></article>"""
    body += f'</div><h2>Placement notes</h2><p>{len(result["omitted"])} items left out for clearance.</p>'
    for miss in result["omitted"]:
        body += f'<p>{esc(miss["shop"])} · {miss["phase"]} · {miss["kind"]} · {esc(miss["role"])}</p>'
    body += '<a href="placements.csv">Placement table</a> &nbsp; · &nbsp; <a href="staging.json">Scene data</a>'
    return page(d["name"], "Street life", body, DETAIL + """
document.querySelectorAll('[data-name]').forEach(b=>b.onclick=()=>{
 document.querySelectorAll('[data-name]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));
 document.querySelectorAll('[data-phase]').forEach(x=>x.hidden=x.dataset.phase!==b.dataset.name);
 document.getElementById('info').textContent=b.textContent+' placements. Select any item to inspect its job.';
})""")


def build(d):
    result = generate(d)
    lines = [f'# {d["name"]}', d["story"], '## Astra · Street direction',
             f'Keep the {d["clear_m"]:g} m central route, doors and crossings clear. Preserve the quiet intervals and the entrances below.']
    for s in d["shops"]:
        lines.append(f'- {s["trade"]}, {s["side"]} at {s["door"]} m. {s["job"]}. {s["sound"]}. {s["wear"]}.')
    lines += ['## Claude · Stage the work', 'Use staging.json for local geometry. Match each item ID to an existing asset or an editable prototype. The three times of day are alternative scenes.']
    for phase in HOURS:
        counts = Counter(p["kind"] for p in result["phases"][phase])
        lines.append(f'- {phase.capitalize()} — '+(", ".join(f'{k} × {v}' for k,v in counts.items()) or "street closed"))
    lines += ['## Astra · Test the handoff',
              ('Resolve the omissions below before committing to new assets. ' if result["omitted"] else 'All requested footprints fit. ') +
              'Compare approved models at player height, then walk both ways and verify routes, collision and frame time in the engine.']
    lines += [f'- {m["phase"]} · {m["shop"]} · {m["kind"]} · {m["role"]}' for m in result["omitted"]]
    lines.append("Coordinates in placements.csv use centimetres, reflected Y and yaw for Unreal. Check the level origin. These are proposed positions and static snapshots. Live behaviour, sound and performance require engine work.")
    return {"staging.json":encode(result), "placements.csv":item_csv(result), "index.html":board(d,result),
            "HANDOFF.md":"\n\n".join(lines)+"\n"}


if __name__ == "__main__":
    run("Create Street Life",starter,build,"Dyers’ Row")
