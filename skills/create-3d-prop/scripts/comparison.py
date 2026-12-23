"""A local, read-only side-by-side comparison. Never duplicate source images."""

from html import escape
import os
from urllib.parse import quote


def relative_url(path, output):
    try:
        return quote(os.path.relpath(path, output).replace("\\", "/"), safe="/")
    except ValueError:  # A private source on a different Windows drive.
        return path.as_uri()


def write_gallery(output, source, report, root):
    title = escape(source["name"])
    rest = report["rest"]
    measurements = []
    for axis, value in rest["dimensions_cm"].items():
        target = source["dimensions_cm"].get(axis)
        delta = report["dimension_delta_cm"].get(axis)
        expected = f"target {target:g} cm · {delta:+g} cm" if target else "no target"
        measurements.append(f"<div><dt>{axis}</dt><dd>{value:g} cm</dd><small>{expected}</small></div>")

    def panel(url, caption, note):
        return (f'<figure><a href="{escape(url)}"><img src="{escape(url)}" alt="{escape(caption)}"></a>'
                f'<figcaption><strong>{escape(caption)}</strong> {escape(note)}</figcaption></figure>')

    rows = []
    for item in report["renders"]:
        title_id = item["id"].replace("-", " ").capitalize()
        az, el = item["camera_degrees"]
        ref = item.get("reference")
        cards = ""
        if ref:
            url = relative_url(root / ref["file"], output)
            tag = "Generated reference" if ref["kind"] == "generated" else ref["kind"].capitalize()
            cards += panel(url, tag, ref["note"])
        mode = "Clay" if report["clay"] else "Model"
        cards += panel(item["file"], f"{mode} · frame {item['frame']}", f"Az {az:+g}° · El {el:+g}°")
        rows.append(f'<section><h2>{title_id}</h2><div class="pair">{cards}</div></section>')
    findings = "".join(f'<li class="{field}">{escape(note)}</li>' for field in ("errors", "warnings")
                       for note in report[field])
    review = f"<ul>{findings}</ul>" if findings else ""
    header = "Fix before delivery" if report["errors"] else "Ready for visual review"
    basis = escape(source.get("dimension_basis", "Scale unconfirmed"))
    shade = "#8d3019" if report["errors"] else "#206051"
    style = """
*{box-sizing:border-box}body{margin:0 auto;background:#f7f6f0;color:#213331;font:16px/1.45 system-ui,sans-serif;
max-width:1400px;padding:2.8vw 4vw 5vw}header,dl,.pair{display:flex;gap:1.4rem;flex-wrap:wrap}
header{justify-content:space-between;font-size:14px}h1,h2{font:normal 3.5rem/1.05 Georgia,serif;letter-spacing:-.035em;
margin:1.7rem 0 .75rem;overflow-wrap:anywhere}h2{font-size:2rem;margin-top:.6rem}a{color:inherit}
dl{margin:1.5rem 0;gap:1.8rem 4em}dt{text-transform:uppercase;font-size:12px;letter-spacing:.1em}
dd{margin:.15em 0 0;font-size:1.4rem;font-variant-numeric:tabular-nums}small,figcaption,p{color:#4b605e}
section{border-top:1px solid #96aaa3;padding-top:1rem;margin-top:2rem;break-inside:avoid}
figure{margin:0;flex:1;min-width:0;max-width:44rem}img{display:block;width:100%;aspect-ratio:1;object-fit:contain;
background:#dddcd6;border-radius:4px}figcaption{font-size:14px;margin-top:.7rem;overflow-wrap:anywhere}
figcaption strong{display:block;color:#1b2e2b}ul{padding-left:1.3rem}.errors{color:#8d3019;font-weight:600}
@media(max-width:600px){body{padding:18px}h1{font-size:2.5rem}dl{gap:1rem 2rem}.pair{flex-direction:column}}
"""
    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · Model review</title><style>{style}</style></head>
<body><header><strong style="color:{shade}">{header}</strong><a href="review.json">Inspection record</a></header>
<main><h1>{title}</h1>
<div>{escape(report["master"])} · {len(rest["parts"])} parts · {rest["triangles"]:,} triangles at rest</div>
<dl>{''.join(measurements)}</dl><p>{basis}</p>{review}
<p>Check the silhouette, joins and contact points. Camera angles are nominal. Photos retain their original framing.
Open either image at full size to inspect details.</p>
{''.join(rows)}</main></body></html>
"""
    (output / "index.html").write_text(doc, encoding="utf-8", newline="\n")
