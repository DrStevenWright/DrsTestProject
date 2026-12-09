# Copyright (c) 2026 Steven Wright. Licensed under the MIT License.
"""Build the shortlist page from find_assets.py's JSON, ready to publish as a private artifact.

Before building, add to each candidate you keep:
  "note": one or two sentences on how it fits the brief (required),
  "tag":  a short label, such as "Pick", "Alternative" or "Style reference" (optional),
  "pick": true on the recommended one (optional).
Add "title" and "lead" at the top level: the finding as the title, and a lead naming the
pick and why. Candidates without a note are left off the page.

    python -I build_shortlist.py <candidates.json> <out folder>

Writes <out folder>/index.html with the thumbnails embedded (the artifact page can't load
remote images). A candidate's "thumbnail" may be a URL or a local PNG, JPG or WebP file,
such as an engine asset's editor capture.
"""
import base64
import html
import json
import pathlib
import sys
import urllib.request

USER_AGENT = {"User-Agent": "DrsXrTestContent-asset-tools/0.1"}
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def embed(thumb):
    if not thumb:
        return None
    path = pathlib.Path(thumb)
    if path.exists():
        return f"data:{MIME.get(path.suffix.lower(), 'image/png')};base64,{base64.b64encode(path.read_bytes()).decode()}"
    with urllib.request.urlopen(urllib.request.Request(thumb, headers=USER_AGENT)) as r:
        data, kind = r.read(), r.headers.get_content_type()
    return f"data:{kind};base64,{base64.b64encode(data).decode()}"


def esc(v):
    return html.escape(str(v), quote=True)


def card(c):
    rows = []
    if c.get("size_cm"):
        rows.append(("Size", " × ".join(f"{v:g}" for v in c["size_cm"]) + " cm"))
    if c.get("triangles") is not None:
        rows.append(("Triangles", f"{c['triangles']:,}"))
    if c.get("maps"):
        rows.append(("Maps", ", ".join(c["maps"])))
    rows.append(("Source", c["source"]))
    rows.append(("Licence", c.get("licence", "?")))
    if c.get("authors"):
        rows.append(("Author", ", ".join(c["authors"])))
    rows.append(("Fit", f"{c['score']:.2f}"))
    dl = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in rows)
    flags = "".join(f"<li>{esc(f)}</li>" for f in c.get("flags", []))
    img = f'<img alt="{esc(c["name"])} preview" src="{c["_img"]}">' if c.get("_img") else '<span class="noimg">No preview</span>'
    tag = f'<span class="tag{"" if c.get("pick") else " alt"}">{esc(c["tag"])}</span>' if c.get("tag") else ""
    return (f'<article class="card{" pick" if c.get("pick") else ""}"><div class="ph">{img}</div><div class="body">'
            f'<div class="top"><h2><a href="{esc(c["page"])}">{esc(c["name"])}</a></h2>{tag}</div>'
            f'<dl>{dl}</dl><p class="fit">{esc(c["note"])}</p>'
            f'{f"<ul class=flags>{flags}</ul>" if flags else ""}</div></article>')


def elevation(cands, want):
    """A to-scale side view of the models' heights, with the wanted height as a band."""
    sized = [c for c in cands if c.get("size_cm")]
    if len(sized) < 2:
        return ""
    top = max([c["size_cm"][2] for c in sized] + ([want[2]] if want else [])) * 1.15
    width = sum(max(c["size_cm"][0], 20) for c in sized)
    gap = width * 0.06
    total = width + gap * (len(sized) - 1)
    vb_w, vb_h, base = 1000, 300, 250
    k = min((vb_w - 40) / total, (base - 30) / top)
    x = (vb_w - total * k) / 2
    parts = []
    if want:
        y = base - want[2] * k
        parts.append(f'<rect x="20" y="{y - 4:.1f}" width="{vb_w - 40}" height="8" class="band"/>'
                     f'<text x="{vb_w - 20}" y="{y - 10:.1f}" text-anchor="end" class="bandt">Wanted height {want[2]:g} cm</text>')
    parts.append(f'<line x1="20" x2="{vb_w - 20}" y1="{base}" y2="{base}" class="floor"/>')
    for c in sized:
        w, h = max(c["size_cm"][0], 20) * k, c["size_cm"][2] * k
        cls = "shape pick" if c.get("pick") else "shape"
        parts.append(f'<rect x="{x:.1f}" y="{base - h:.1f}" width="{w:.1f}" height="{h:.1f}" rx="2" class="{cls}"/>'
                     f'<text x="{x + w / 2:.1f}" y="{base + 18}" text-anchor="middle" class="lab">{esc(c["name"])}</text>'
                     f'<text x="{x + w / 2:.1f}" y="{base + 34}" text-anchor="middle" class="sub">{c["size_cm"][2]:g} cm</text>')
        x += w + gap * k
    return (f'<div class="elev"><div class="scroll"><svg viewBox="0 0 {vb_w} {vb_h}" role="img" aria-label="Heights to scale">{"".join(parts)}</svg></div>'
            '<p class="note">Bounding boxes to scale, width by height.</p></div>')


PAGE = """<!DOCTYPE html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title_short}</title>
<meta name="claude:search" content="A shortlist of free CC0 assets compared for a VR showroom map, ranked by fit. Cards show a preview, size, polygon count, licence and notes for each, with a to-scale height comparison for models. Works like a product comparison sheet.">
<link href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;500;700&display=swap" rel="stylesheet">
<style>
/* VOICE work: a decision sheet  IDEA a planning office's option board  PICTURE the options' previews, and heights to scale
   COLOUR stone ground, black ink, brick for the pick  TYPE Schibsted Grotesk  LAYOUT title and lead, elevation, card grid */
:root{{color-scheme:light dark;--bg:light-dark(#e7e4df,#171513);--ink:light-dark(#141210,#ece8e2);--soft:light-dark(#5d5750,#a9a199);--panel:light-dark(#fff,#221f1c);--rule:light-dark(#c9c3bb,#3a3531);--brick:light-dark(#c8371e,#ef6a4f);--shape:light-dark(#4a443e,#c9c2b9)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}html,body{{margin:0}}
body{{background:var(--bg);color:var(--ink);font:16px/1.55 "Schibsted Grotesk",system-ui,sans-serif;overflow-x:clip}}
.band{{padding:clamp(24px,3.5vw,52px) max(5vw,16px)}}.wrap{{max-width:1240px;margin:0 auto}}
h1{{font-size:clamp(30px,4.2vw,46px);line-height:1.05;letter-spacing:-.02em;margin:0 0 12px;text-wrap:balance}}
.lead{{font-size:17px;max-width:68ch;margin:0}}.note{{color:var(--soft);font-size:14px;margin:8px 0 0}}
.elev{{background:var(--panel);border-top:3px solid var(--ink);margin-top:22px;padding:10px 12px}}
.elev .scroll{{overflow-x:auto}}.elev svg{{width:100%;min-width:640px;height:auto;display:block}}.floor{{stroke:var(--ink);stroke-width:2}}
.band rect.band{{fill:color-mix(in srgb,var(--brick) 18%,transparent)}}.bandt{{fill:var(--brick);font-size:14px}}
.shape{{fill:var(--shape)}}.shape.pick{{fill:var(--brick)}}.lab{{fill:var(--ink);font-size:13px}}.sub{{fill:var(--soft);font-size:12px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:16px}}
.card{{background:var(--panel);border-top:3px solid var(--rule);display:grid;grid-template-rows:auto 1fr}}.card.pick{{border-top-color:var(--brick)}}
.ph{{background:#f4f2ef;aspect-ratio:16/10;display:grid;place-items:center;overflow:hidden}}.ph img{{max-width:100%;max-height:100%;object-fit:contain}}
.noimg{{color:#6b645c;font-size:14px}}.body{{padding:16px 18px 18px;display:grid;gap:10px;align-content:start}}
.top{{display:flex;justify-content:space-between;align-items:baseline;gap:10px;flex-wrap:wrap}}
h2{{font-size:20px;line-height:1.2;margin:0}}h2 a{{color:inherit;text-underline-offset:3px}}
.tag{{font-size:13px;font-weight:700;color:var(--brick);white-space:nowrap}}.tag.alt{{color:var(--soft)}}
dl{{display:grid;grid-template-columns:max-content 1fr;gap:2px 14px;margin:0;font-size:14px}}dt{{color:var(--soft)}}dd{{margin:0}}
.fit{{margin:0;font-size:15px}}.flags{{margin:0;padding-left:18px;font-size:14px;color:var(--soft)}}
.src{{font-size:13px;color:var(--soft);margin-top:22px}}
</style></head><body>
<header class="band"><div class="wrap"><h1>{title}</h1><p class="lead">{lead}</p>
<p class="note">Sizes, polygon counts and licences are the sources' own figures. Nothing is left out for cost; flags say what each option would need.</p>
{elevation}</div></header>
<main class="band" style="padding-top:0"><div class="wrap"><div class="cards">{cards}</div>
<p class="src">Reply in the chat with the one you want, or ask for another round. Previews from each source, shown for comparison.</p></div></main>
</body></html>"""


def main():
    data = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = pathlib.Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    cands = [c for c in data["candidates"] if c.get("note")]
    if not cands:
        raise SystemExit("no candidate has a note; add one to each candidate to show")
    for c in cands:
        try:
            c["_img"] = embed(c.get("thumbnail"))
        except Exception as e:  # a missing preview shouldn't stop the page
            print(f"no preview for {c['name']}: {e}", file=sys.stderr)
            c["_img"] = None
    title = data.get("title") or f"Shortlist: {data['query']}"
    page = PAGE.format(
        title_short=esc(f"Shortlist: {data['query']}"[:60]), title=esc(title), lead=esc(data.get("lead", "")),
        elevation=elevation(cands, data.get("size_cm")) if data.get("type") == "model" else "",
        cards="".join(card(c) for c in cands))
    (out / "index.html").write_text(page, encoding="utf-8")
    print(out / "index.html", len(page))


if __name__ == "__main__":
    main()
