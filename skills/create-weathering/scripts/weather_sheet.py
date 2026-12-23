"""Local design inspector with the same masks the renderers consume."""
from html import escape as esc
import json


def sheet(p):
    d=p["street"]
    length,width=d["length_m"],d["width_m"]
    ink={"manure":"#b98336","grate":"#27898d","leaves":"#e59e39","weeds":"#759c59","bones":"#b65c49"}
    def circle(i):
        text=f"{i['kind'].title()} · {i['source']} · {i['x']:.2f} m along, {i['y']:+.2f} m across"
        return (f'<circle cx="{i["x"]}" cy="{width/2-i["y"]}" r="{i["radius_m"]}" '
                f'fill="{ink.get(i["kind"],"#c5b387")}" stroke="#f7f4e9" stroke-width=".035" tabindex="0" '
                f'aria-label="{esc(text)}"><title>{esc(text)}</title></circle>')
    marks="".join(circle(i) for i in p["details"])
    lines="".join(f'<path d="M0 {width/2+sign*d["clear_m"]/2}h{length}" stroke="#fff" stroke-dasharray=".27 .2" stroke-width=".026"/>' for sign in (-1,1))
    def trace(shop):
        item=next((s for s in p["spills"] if s["source"]==shop["id"]),None)
        if not item:
            return "—"
        label=esc(item["kind"])
        if item.get("anchor"):
            label+=f'<br><small>{esc(item["anchor"])} · {item["x"]:.2f} m'
            if item.get("residual"):
                label+=" · earlier shift"
            label+="</small>"
        if shop.get("wear"):
            label+="<br><small>"+esc(shop["wear"])+"</small>"
        return label
    shops="".join(f'<tr><td>{esc(s["id"])}</td><td>{esc(s["trade"])}</td><td>{s["side"]} · {s["door"]:g} m</td><td>{trace(s)}</td></tr>' for s in d["shops"])
    omitted="".join(f'<li>{i["kind"].capitalize()} · {esc(i["source"])} · {esc(i["reason"])}</li>' for i in p["omitted"])
    init="rain" if "rain" in p["states"] else p["states"][0]
    buttons="".join(f'<button data-state="{s}" aria-pressed="{str(s==init).lower()}">{s.title()}</button>' for s in p["states"])
    stats=json.dumps(p["snapshots"])
    info=json.dumps(p["textures"]["channels"])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(d["name"])} · Street weathering</title>
<style>
*{{box-sizing:border-box}}body{{max-width:1400px;margin:auto;padding:clamp(14px,3.5vw,50px);background:#f5f2e9;color:#203c39;font:16px/1.5 system-ui,sans-serif}}
a{{color:#006864;text-underline-offset:4px}}header,footer,nav,.row{{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}}
header,footer{{border-top:2px solid #203c39;padding:14px 0}}header,.mark{{font:600 12px/1.45 ui-monospace,monospace;letter-spacing:.07em;text-transform:uppercase}}
h1,h2{{font:normal clamp(41px,5vw,78px)/1.08 Georgia,serif;letter-spacing:-.04em;margin:.48em 0;overflow-wrap:anywhere}}
h2{{font-size:30px;margin-top:1.2em}}nav{{margin:22px 0 12px}}button,select{{font:inherit;font-size:14px;color:inherit;cursor:pointer;padding:8px 12px;border:1px solid #99aaa0;border-radius:5px;background:transparent}}
button[aria-pressed=true]{{background:#203c39;color:white;border-color:#203c39}}.tools{{display:flex;flex-wrap:wrap;gap:6px;align-items:center}}
.rail{{overflow:auto;position:relative;border-radius:5px;background:#313d39}}.map{{position:relative;width:100%}}img{{display:block;width:100%}}
svg{{position:absolute;inset:0;width:100%;height:100%}}circle{{cursor:pointer}}circle:focus,circle:hover{{fill:white;stroke:#c04219;outline:none;stroke-width:.082}}
[hidden]{{display:none!important}}.detail{{padding:10px 0;color:#49615c;min-height:40px;overflow-wrap:anywhere}}.numbers{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;border-block:1px solid #b4bdb2;margin-top:14px;padding:16px 0}}
b{{font:bold 25px Georgia,serif;display:block}}.numbers span{{font-size:14px}}td,th{{text-align:left;padding:8px 12px;border-bottom:1px solid #c6cbc0;overflow-wrap:anywhere}}table{{border-spacing:0;width:100%;font-size:14px}}
section{{display:grid;grid-template-columns:1.4fr 1fr;gap:4vw}}p{{max-width:72ch}}details{{margin:22px 0}}footer{{margin-top:23px}}summary{{cursor:pointer;color:#934322}}#key{{font-size:14px}}
@media(max-width:770px){{section{{display:block}}.numbers{{grid-template-columns:1fr 1fr}}td,th{{padding:6px 3px}}.map{{min-width:660px}}header{{font-size:11px}}}}
</style></head><body><header><span>Street weathering</span><span>{length:g} × {width:g} m · {d["surface"]} · {d["season"]}</span></header>
<h1>{esc(d["name"])}</h1>
<p>Follow the wheel marks, check the drains and compare one stretch of road as it dries. Rainfall is set to {d["rain_mm"]:g} mm with {d["drying_hours"]:g} hours of drying. The ground is shown from above with the left verge at the top.</p>
<nav><div class="tools">{buttons}</div><div class="tools"><select id="layer" aria-label="Texture">
<option value="albedo">Ground colour</option><option value="physical">Wetness and pools</option><option value="tracks">Traffic</option><option value="wear">Mud and moss</option><option value="traces">Spills and gutters</option><option value="access">Protection and polish</option><option value="normal">Surface normals</option></select>
<button id="items" aria-pressed="false">Details</button><button id="zoom" aria-pressed="false">Zoom in</button></div></nav>
<div class="rail"><div class="map"><img id="texture" src="{init}/albedo.png" alt="Street texture">
<svg viewBox="0 0 {length} {width}" preserveAspectRatio="none" role="group" aria-label="Detail footprints" id="dots" hidden>{lines}{marks}</svg></div></div>
<div class="row"><div class="detail" id="hint">Show details to inspect placements and the clear route.</div><a id="file" href="{init}/albedo.png">Open texture</a></div>
<div class="numbers"><div><b id="pool"></b><span>Pools over 1 mm</span></div><div><b id="deep"></b><span>Deepest water</span></div><div><b id="mud"></b><span>Wet earth</span></div><div><b>{len(p["details"])}</b><span>Physical details</span></div></div>
<section><div><h2>Along the street</h2><table><thead><tr><th>Shop</th><th>Trade</th><th>Door</th><th>Trace</th></tr></thead><tbody>{shops}</tbody></table></div>
<div><h2>Ground conditions</h2><p id="key"></p>
<p>The crown drops {d["crown_cm"]:g} cm towards the sides. The road grade is {d["slope_pct"]:+g}%. {len(p["drains"])} grates serve this stretch. Keep the {d["clear_m"]:g} m centre route free of solid clutter.</p>
<p>These are design estimates. Wet reflections, debris and height changes are visible in the Blender scene.</p>
<details><summary>{len(p["omitted"])} omitted details</summary><ul>{omitted}</ul></details></div></section>
<footer><a href="brief.json">Brief</a><a href="weather.json">Full plan</a><a href="placements.csv">Placements</a><a href="HANDOFF.md">Production notes</a></footer>
<script>
const states={stats}, labels={info}, get=id=>document.getElementById(id);
let state="{init}";
function update(){{
 const layer=get('layer').value, phase=states[state];
 const src=(['wear','tracks','access'].includes(layer)?'':state+'/')+layer+'.png';
 get('file').href=get('texture').src=src;
 get('key').textContent=labels[layer]+'.';
 get('pool').textContent=phase.pooled_m2.toFixed(1)+' m²';
 get('deep').textContent=phase.max_depth_mm.toFixed(1)+' mm';
 get('mud').textContent=phase.mud_m2.toFixed(1)+' m²';
 document.querySelectorAll('[data-state]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.state===state)));
}}
document.querySelectorAll('[data-state]').forEach(b=>b.onclick=()=>{{state=b.dataset.state;update()}});
get('layer').onchange=update;
get('items').onclick=function(){{
 const on=this.getAttribute('aria-pressed')!=='true';
 get('dots').toggleAttribute('hidden',!on);this.setAttribute('aria-pressed',on);
 get('hint').textContent=on?'Select a circle for its source. Dashed lines mark the walking route.':'Show details to inspect placements and the clear route.';
}};
get('zoom').onclick=function(){{
 const on=this.getAttribute('aria-pressed')!=='true';
 this.setAttribute('aria-pressed',on);this.textContent=on?'Fit width':'Zoom in';
 document.querySelector('.map').style.width=on?Math.max(get('texture').naturalWidth,document.querySelector('.rail').clientWidth*2)+'px':'100%';
}};
document.querySelectorAll('circle').forEach(el=>['focus','click','pointerenter'].forEach(ev=>el.addEventListener(ev,()=>get('hint').textContent=el.getAttribute('aria-label'))));
update();
</script></body></html>"""
