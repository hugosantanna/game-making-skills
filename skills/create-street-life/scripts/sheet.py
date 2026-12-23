"""Tiny offline document shell. Callers escape all user-supplied text."""
from html import escape as esc

STYLE = """
*{box-sizing:border-box}
:root{--paper:#f6f3e9;--ink:#1d3031;--muted:#526964;--fine:#c9cfc2;--accent:#a53c24;--teal:#116b65;--card:#fffdf6}
body{margin:auto;max-width:1350px;padding:clamp(16px,4vw,60px);font:16px/1.48 system-ui,sans-serif;color:var(--ink);background:var(--paper)}
header,footer,.line,nav{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:.8rem}
header,footer{border-top:2px solid var(--ink);padding:.9rem 0;font-size:12px;color:var(--muted)}
header,.tag,button{font:600 12px/1.4 ui-monospace,monospace;letter-spacing:.08em;text-transform:uppercase}
.tag{color:var(--accent)}
h1,h2,h3{font:normal clamp(36px,5vw,70px)/1.05 Georgia,serif;margin:1.3rem 0 .75rem;letter-spacing:-.035em;overflow-wrap:anywhere}
h2{font-size:clamp(24px,3vw,38px)}h3{font-size:23px;margin:.5rem 0}
p{margin:.4rem 0 1rem;max-width:80ch;overflow-wrap:anywhere}a{color:var(--teal);text-underline-offset:4px}
nav{justify-content:flex-start;gap:6px;margin-block:1.25rem .65rem}
button{padding:9px 14px;border:1px solid var(--fine);background:none;color:var(--ink);border-radius:3px;cursor:pointer}
button[aria-pressed=true],button:hover{background:var(--ink);color:var(--card)}
figure,article{margin:0;border:1px solid var(--fine);background:var(--card);border-radius:4px;overflow:hidden}
.zoom{display:flex;justify-content:end;padding:7px;gap:5px;border-bottom:1px solid var(--fine)}
.viewport{overflow:auto;max-height:78vh;overscroll-behavior:contain}.zoom button{min-width:42px}
.viewport svg{width:var(--zoom,100%)}
article{padding:1.2rem}figure svg{display:block;width:100%;height:auto}
figcaption{border-top:1px solid var(--fine);padding:13px 18px;min-height:3em}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));margin:1rem 0 2rem}
.small,small{font-size:.85rem;color:var(--muted)}
footer{margin-top:2.5rem;border-top:1px solid var(--fine)}
svg text{font-family:ui-monospace,monospace;pointer-events:none} svg a:focus{outline:none}
[data-detail]{cursor:pointer;outline:none}[data-detail]:hover,[data-detail]:focus{stroke:#cb411b;stroke-width:.55}
table{border-collapse:collapse;width:100%;text-align:left}td,th{padding:.7rem .55rem;border-bottom:1px solid var(--fine);vertical-align:top}th{font-size:12px;letter-spacing:.06em;text-transform:uppercase}.scroll{overflow:auto}
[hidden]{display:none!important}
@media print{body{padding:0}nav{display:none}article,figure{break-inside:avoid}}
"""


def page(title, section, body, script="", style=""):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · {esc(section)}</title><style>{STYLE}{style}</style></head>
<body><header><span>Game Making Skills &nbsp; / &nbsp; {esc(section)}</span><span>Design study &nbsp; · &nbsp; Local file</span></header>
<main><h1>{esc(title)}</h1>{body}</main>
<footer><span>Editable inputs in <a href="brief.json">brief.json</a></span><span><a href="HANDOFF.md">Production brief</a> &nbsp; / &nbsp; <a href="manifest.json">File record</a></span></footer>
<script>{script}</script></body></html>
"""


DETAIL = """
const frame=document.querySelector('.viewport');
let zoom=1;
function changeZoom(action){
 const next=action==='reset'?1:Math.max(1,Math.min(8,zoom*(action==='in'?2:.5)));
 const x=(frame.scrollLeft+frame.clientWidth/2)*next/zoom;
 const y=(frame.scrollTop+frame.clientHeight/2)*next/zoom;
 zoom=next;
 frame.style.setProperty('--zoom',zoom*100+'%');
 frame.scrollLeft=x-frame.clientWidth/2;frame.scrollTop=y-frame.clientHeight/2;
 document.querySelector('[data-zoom=out]').disabled=zoom===1;
 document.querySelector('[data-zoom=in]').disabled=zoom===8;
}
document.querySelectorAll('[data-zoom]').forEach(el=>el.onclick=()=>changeZoom(el.dataset.zoom));
changeZoom('reset');
document.querySelectorAll('[data-detail]').forEach(item=>{
  const show=()=>{document.getElementById('info').textContent=item.dataset.detail};
  ['click','focus','pointerenter'].forEach(kind=>item.addEventListener(kind,show))
})
"""
