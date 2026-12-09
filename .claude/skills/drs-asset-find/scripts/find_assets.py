# Copyright (c) 2026 Steven Wright. Licensed under the MIT License.
"""Search Poly Haven, ambientCG and Kenney for a brief, and rank what they return.

Nothing is dropped for cost: every match is ranked by relevance, size fit and Quest
cost together, and flagged with what it would need. Engine content is searched in the
editor instead (see SKILL.md) and can be added to the output by hand.

    python -I find_assets.py "<query>" --type model|material|hdri [--size W D H] [--limit 8] [--sources polyhaven,ambientcg,kenney]

--size is the wanted size in cm (width, depth, height), for models. Prints JSON: a list
of candidates, best first, in the shape build_shortlist.py reads.
"""
import argparse
import json
import os
import pathlib
import re
import sys
import urllib.parse
import urllib.request

USER_AGENT = {"User-Agent": "DrsXrTestContent-asset-tools/0.1"}
# One prop's share of the ~1.55M-triangle frame budget, for ranking only.
PROP_TRIANGLES_GOOD = 10_000
PROP_TRIANGLES_HEAVY = 100_000
WEIGHTS = {"relevance": 0.5, "size": 0.3, "cost": 0.2}


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=USER_AGENT)) as r:
        return json.load(r)


def get_text(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=USER_AGENT)) as r:
        return r.read().decode("utf-8", "replace")


def assets_root():
    if os.environ.get("DRS_ASSETS"):
        return pathlib.Path(os.environ["DRS_ASSETS"])
    return pathlib.Path(__file__).resolve().parents[4].parent / "DrsAssets"


def size_fit(have, want):
    """1 when the sizes match, falling to 0 at 50% average difference. Footprint order is ignored."""
    if not have or not want:
        return None
    h_fp, w_fp = sorted(have[:2]), sorted(want[:2])
    pairs = list(zip(h_fp, w_fp)) + [(have[2], want[2])]
    err = sum(abs(a - b) / max(b, 1) for a, b in pairs) / len(pairs)
    return max(0.0, 1 - err / 0.5)


def cost_fit(tris):
    if tris is None:
        return None
    if tris <= PROP_TRIANGLES_GOOD:
        return 1.0
    return max(0.0, 1 - (tris - PROP_TRIANGLES_GOOD) / (PROP_TRIANGLES_HEAVY - PROP_TRIANGLES_GOOD))


def rank(c, want):
    parts = {"relevance": c["relevance"], "size": size_fit(c.get("size_cm"), want), "cost": cost_fit(c.get("triangles"))}
    used = {k: v for k, v in parts.items() if v is not None}
    total = sum(WEIGHTS[k] for k in used)
    c["score"] = round(sum(WEIGHTS[k] * v for k, v in used.items()) / total, 3)
    c["fit"] = {k: (round(v, 2) if v is not None else None) for k, v in parts.items()}

    flags = []
    t = c.get("triangles")
    if t and t > PROP_TRIANGLES_GOOD:
        flags.append(f"{t:,} triangles: above the {PROP_TRIANGLES_GOOD:,} guide for one prop; needs LODs, and simplifying if used often")
    elif t and t >= 2000:
        flags.append("needs LODs")
    if want and c.get("size_cm"):
        dz = c["size_cm"][2] - want[2]
        if abs(dz) / max(want[2], 1) > 0.1:
            flags.append(f"height {c['size_cm'][2]:.0f} cm against {want[2]:.0f} cm wanted: adjust in Prepare")
    if c.get("licence") != "CC0":
        flags.append(f"licence {c.get('licence')}: needs a credit, and the user's OK")
    c["flags"] = flags
    return c


def poly_haven(query, kind, limit):
    ph_type = {"model": "models", "material": "textures", "hdri": "hdris"}[kind]
    hits = get_json(f"https://api.polyhaven.com/search?{urllib.parse.urlencode({'q': query, 'type': ph_type})}")["results"][: limit * 2]
    if not hits:
        return []
    every = get_json(f"https://api.polyhaven.com/assets?type={ph_type}")
    top = max(h["score"] for h in hits)
    out = []
    for h in hits:
        i = every.get(h["slug"])
        if not i:
            continue
        dims = i.get("dimensions")
        out.append({
            "id": h["slug"], "name": i["name"], "source": "Poly Haven",
            "page": f"https://polyhaven.com/a/{h['slug']}",
            "thumbnail": f"https://cdn.polyhaven.com/asset_img/primary/{h['slug']}.png?width=640&format=webp",
            "licence": "CC0", "authors": list(i.get("authors", {})),
            "relevance": h["score"] / top,
            "size_cm": [round(d / 10, 1) for d in dims] if dims else None,
            "triangles": i.get("polycount"),
            "max_texture": (i.get("max_resolution") or [None])[0],
            "category": i.get("category"), "tags": i.get("tags", [])[:8],
            "fetch": f"fetch_polyhaven.py {h['slug']}",
        })
    return out


def ambient_cg(query, kind, limit):
    acg_type = {"material": "material", "hdri": "hdri", "model": "3d-model"}[kind]

    def search(q):
        params = urllib.parse.urlencode({"q": q, "type": acg_type, "limit": limit * 2,
                                         "include": "title,tags,type,maps,thumbnails,url,dimensions"})
        return get_json(f"https://ambientcg.com/api/v3/assets?{params}")["assets"]

    # ambientCG matches only assets with every word, so also search each word, and rank
    # by how many words an asset's title and tags share with the query.
    words = [w for w in re.findall(r"[a-z]+", query.lower()) if len(w) > 2]
    found = {a["id"]: a for a in search(query)}
    if len(found) < limit and len(words) > 1:
        for w in words:
            for a in search(w):
                found.setdefault(a["id"], a)
    out = []
    for a in found.values():
        text = " ".join([a.get("title", "")] + a.get("tags", [])).lower()
        out.append({
            "id": a["id"], "name": a.get("title", a["id"]), "source": "ambientCG",
            "page": a.get("url", f"https://ambientcg.com/a/{a['id']}"),
            "thumbnail": (a.get("thumbnails") or {}).get("512-PNG"),
            "licence": "CC0", "authors": ["ambientCG"],
            "relevance": sum(w in text for w in words) / max(len(words), 1),
            "maps": a.get("maps"), "tags": a.get("tags", [])[:8],
            "fetch": f"fetch_ambientcg.py {a['id']}",
        })
    return sorted(out, key=lambda c: -c["relevance"])[: limit * 2]


def kenney(query, limit):
    """Kits already in DrsAssets, by their models' file names, then kits on Kenney's tag pages."""
    words = [w for w in re.findall(r"[a-z]+", query.lower()) if len(w) > 2]
    out = []
    for info_path in sorted((assets_root() / "Kits" / "Kenney").glob("*/info.json")):
        info = json.loads(info_path.read_text(encoding="utf-8"))
        for model in info.get("models", []):
            name = pathlib.PurePosixPath(model).stem.lower()
            hit = sum(w in name for w in words)
            if hit:
                out.append({
                    "id": f"{info_path.parent.name}/{model}", "name": f"{info['name']}: {pathlib.PurePosixPath(model).stem}",
                    "source": "Kenney (downloaded kit)", "page": info["drs"]["page"], "thumbnail": None,
                    "licence": "CC0", "authors": ["Kenney"], "relevance": hit / len(words),
                    "fetch": "already in DrsAssets",
                })
    seen = set()
    for w in words:
        try:
            html = get_text(f"https://kenney.nl/assets/tag:{w}")
        except Exception:
            continue
        for kit in re.findall(r"https://kenney\.nl/assets/([a-z0-9-]+)['\"]", html):
            if kit in seen or ":" in kit:
                continue
            seen.add(kit)
            out.append({
                "id": kit, "name": kit.replace("-", " ").title(), "source": "Kenney (kit)",
                "page": f"https://kenney.nl/assets/{kit}", "thumbnail": None, "licence": "CC0",
                "authors": ["Kenney"], "relevance": 0.4,
                "fetch": f"user downloads the zip, then fetch_kenney.py {kit} <zip>",
            })
    return out[: limit * 2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--type", choices=["model", "material", "hdri"], required=True)
    parser.add_argument("--size", nargs=3, type=float, metavar=("W", "D", "H"))
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--sources", default="polyhaven,ambientcg", help="add kenney only where a toy look is wanted")
    args = parser.parse_args()

    sources = args.sources.split(",")
    found = []
    if "polyhaven" in sources:
        found += poly_haven(args.query, args.type, args.limit)
    if "ambientcg" in sources and args.type != "model":
        found += ambient_cg(args.query, args.type, args.limit)
    if "kenney" in sources and args.type == "model":
        found += kenney(args.query, args.limit)

    ranked = sorted((rank(c, args.size) for c in found), key=lambda c: -c["score"])
    # Sources score relevance differently, so each gets a share of the list before the rest
    # is filled by score; otherwise one source can crowd out the others.
    by_source = {}
    for c in ranked:
        by_source.setdefault(c["source"], []).append(c)
    share = max(1, args.limit // max(len(by_source), 1))
    chosen = [c for cs in by_source.values() for c in cs[:share]]
    chosen += [c for c in ranked if c not in chosen][: args.limit - len(chosen)]
    chosen.sort(key=lambda c: -c["score"])
    json.dump({"query": args.query, "type": args.type, "size_cm": args.size, "candidates": chosen[: args.limit]},
              sys.stdout, indent=1)


if __name__ == "__main__":
    main()
