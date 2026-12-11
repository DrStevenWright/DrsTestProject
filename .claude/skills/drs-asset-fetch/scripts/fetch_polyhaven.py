# Copyright (c) 2026 Steven Wright. Licensed under the MIT License.
"""Download a Poly Haven asset's source files into DrsAssets, checking each file's md5.

Models come as glTF (with the DirectX normal map added, since Unreal expects it),
texture sets as JPGs, HDRIs as .hdr. The /info response is saved as info.json beside
the files, with the download date, for the Record skill. Files already present with
the right md5 are not downloaded again.

    python -I fetch_polyhaven.py <asset id> [--res 2k] [--assets <DrsAssets folder>]

Prints a JSON summary: the folder, the files and the facts Record needs.
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import sys
import urllib.request

API = "https://api.polyhaven.com"
USER_AGENT = {"User-Agent": "DrsXrTestContent-asset-tools/0.1"}
KIND_FOLDERS = {0: "HDRIs", 1: "Materials", 2: "Meshes"}
TEXTURE_MAPS = ("Diffuse", "nor_dx", "arm", "Displacement")


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=USER_AGENT)) as r:
        return json.load(r)


def find_assets_root(explicit):
    if explicit:
        return pathlib.Path(explicit)
    if os.environ.get("DRS_ASSETS"):
        return pathlib.Path(os.environ["DRS_ASSETS"])
    # The project root is four levels up: <root>/.claude/skills/drs-asset-fetch/scripts.
    project_root = pathlib.Path(__file__).resolve().parents[4]
    return project_root.parent / "DrsAssets"


def pick(entry, res, fmt):
    """The file entry for a resolution, falling back to the nearest lower one."""
    order = ["8k", "4k", "2k", "1k"]
    for r in order[order.index(res):] if res in order else [res]:
        if r in entry and fmt in entry[r]:
            return r, entry[r][fmt]
    return None, None


def download(url, md5, path):
    if path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == md5:
        return "present"
    with urllib.request.urlopen(urllib.request.Request(url, headers=USER_AGENT)) as r:
        data = r.read()
    if hashlib.md5(data).hexdigest() != md5:
        raise SystemExit(f"md5 mismatch for {url}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return "downloaded"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("asset_id")
    parser.add_argument("--res", default="2k")
    parser.add_argument("--assets")
    args = parser.parse_args()

    info = get_json(f"{API}/info/{args.asset_id}")
    files = get_json(f"{API}/files/{args.asset_id}")
    kind = KIND_FOLDERS[info["type"]]
    folder = find_assets_root(args.assets) / kind / "PolyHaven" / args.asset_id

    wanted = {}  # relative path -> file entry
    if info["type"] == 2:
        res, gltf = pick(files["gltf"], args.res, "gltf")
        wanted[f"{args.asset_id}_{res}.gltf"] = gltf
        wanted.update(gltf["include"])
        # The glTF's own maps miss what Unreal needs: the DirectX normal, the packed ARM and, for
        # foliage, the alpha mask. A model with several materials names each map by its part
        # (leaves_nor_dx, pot_arm).
        for key in files:
            if key.lower().rsplit("_", 1)[-1] in ("dx", "arm", "alpha") or key in ("nor_dx", "arm", "Alpha"):
                _, entry = pick(files[key], res, "jpg")
                if entry:
                    wanted[f"textures/{args.asset_id}_{key}_{res}.jpg"] = entry
    elif info["type"] == 1:
        for name in TEXTURE_MAPS:
            res, entry = pick(files.get(name, {}), args.res, "jpg")
            if entry:
                wanted[f"{args.asset_id}_{name}_{res}.jpg"] = entry
    else:
        res, entry = pick(files["hdri"], args.res, "hdr")
        wanted[f"{args.asset_id}_{res}.hdr"] = entry

    results = {rel: download(e["url"], e["md5"], folder / rel) for rel, e in wanted.items()}

    record = dict(info)
    record["drs"] = {
        "source": "Poly Haven",
        "page": f"https://polyhaven.com/a/{args.asset_id}",
        "licence": "CC0",
        "downloaded": datetime.date.today().isoformat(),
        "files": sorted(wanted),
    }
    (folder / "info.json").write_text(json.dumps(record, indent=1), encoding="utf-8")

    json.dump({
        "folder": str(folder),
        "files": results,
        "name": info.get("name"),
        "authors": list(info.get("authors", {})),
        "polycount": info.get("polycount"),
        "dimensions_cm": [round(d / 10, 1) for d in info.get("dimensions", [])],
    }, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
