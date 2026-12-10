# Copyright (c) 2026 Steven Wright. Licensed under the MIT License.
"""Download an ambientCG asset into DrsAssets and unpack the maps Unreal needs.

Materials go to Materials/ambientCG/<id>/, decals to Textures, HDRIs to HDRIs and models
to Meshes. The zip is checked against the size the API lists (ambientCG publishes no
hash), unpacked by file name only, and deleted. The OpenGL normal map is skipped, since
Unreal expects DirectX green. info.json records the source for the Record skill.

For materials, the ambient occlusion, roughness and metalness maps are packed into one
<id>_<res>_ARM.png (R, G and B), the layout DrsXrTestContent's masters read. A missing
map is filled with a plain value: AO white, metalness black. The unpacked maps stay as
they came. Packing needs Pillow (pip install --user Pillow).

    python -I fetch_ambientcg.py <asset id> [--res 2K] [--assets <DrsAssets folder>]
"""
import argparse
import datetime
import io
import json
import os
import pathlib
import site
import sys
import urllib.parse
import urllib.request
import zipfile

API = "https://ambientcg.com/api/v3/assets"
USER_AGENT = {"User-Agent": "DrsXrTestContent-asset-tools/0.1"}
KIND_FOLDERS = {"material": "Materials", "decal": "Textures", "hdri": "HDRIs", "3d-model": "Meshes"}
SKIP_SUFFIXES = ("_NormalGL.jpg", "_NormalGL.png", ".usda", ".usdc", ".mtlx", ".blend", ".tres")
# Map name in ambientCG's file names, and the value used when a set has no such map.
ARM_CHANNELS = (("AmbientOcclusion", 255), ("Roughness", 128), ("Metalness", 0))


def load_pillow():
    """Pillow from the user's packages, which -I hides; only that folder is added, never the cwd."""
    user_site = site.getusersitepackages()
    if user_site not in sys.path:
        sys.path.append(user_site)
    try:
        from PIL import Image
    except ImportError:
        raise SystemExit("packing ARM needs Pillow: python -m pip install --user Pillow")
    return Image


def pack_arm(folder, asset_id, res):
    """Pack AO, roughness and metalness into one ARM PNG. Returns its name and the maps it found."""
    Image = load_pillow()
    found, size = {}, None
    for name, _ in ARM_CHANNELS:
        matches = [p for p in folder.iterdir() if p.stem.endswith(f"_{name}")]
        if matches:
            found[name] = Image.open(matches[0]).convert("L")
            size = size or found[name].size
    if not found:
        return None, []
    channels = []
    for name, fill in ARM_CHANNELS:
        img = found.get(name)
        channels.append(img.resize(size) if img and img.size != size else img or Image.new("L", size, fill))
    out = f"{asset_id}_{res}_ARM.png"
    Image.merge("RGB", channels).save(folder / out)
    return out, sorted(found)


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=USER_AGENT)) as r:
        return json.load(r)


def find_assets_root(explicit):
    if explicit:
        return pathlib.Path(explicit)
    if os.environ.get("DRS_ASSETS"):
        return pathlib.Path(os.environ["DRS_ASSETS"])
    return pathlib.Path(__file__).resolve().parents[4].parent / "DrsAssets"


def choose_download(downloads, res):
    """The JPG zip at the resolution, else the nearest lower, else any at that resolution.

    HDRIs are listed by resolution alone ("4K"), their zip holding the HDR itself."""
    order = ["8K", "4K", "2K", "1K"]
    for r in order[order.index(res):] if res in order else [res]:
        for name in (f"{r}-JPG", f"{r}-PNG", f"{r}-HDR", f"{r}-EXR", r):
            for d in downloads:
                if d["attributes"] == name:
                    return d
    raise SystemExit(f"no download at {res} or below: {[d['attributes'] for d in downloads]}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("asset_id")
    parser.add_argument("--res", default="2K")
    parser.add_argument("--assets")
    args = parser.parse_args()

    query = urllib.parse.urlencode({"id": args.asset_id, "include": "title,tags,type,maps,downloads,dimensions,url"})
    found = get_json(f"{API}?{query}")["assets"]
    if not found:
        raise SystemExit(f"no ambientCG asset {args.asset_id}")
    asset = found[0]
    folder = find_assets_root(args.assets) / KIND_FOLDERS.get(asset["type"], "Materials") / "ambientCG" / asset["id"]

    dl = choose_download(asset["downloads"], args.res)
    info_path = folder / "info.json"
    if info_path.exists() and json.loads(info_path.read_text(encoding="utf-8"))["drs"].get("download") == dl["attributes"]:
        status = "present"
    else:
        with urllib.request.urlopen(urllib.request.Request(dl["url"], headers=USER_AGENT)) as r:
            data = r.read()
        if len(data) != dl["size"]:
            raise SystemExit(f"size mismatch: got {len(data)}, expected {dl['size']}")
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for member in z.infolist():
                name = pathlib.PurePosixPath(member.filename).name  # never a path from the zip
                if member.is_dir() or not name or name.endswith(SKIP_SUFFIXES):
                    continue
                (folder / name).write_bytes(z.read(member))
        status = "downloaded"

    arm, packed_from = None, []
    if asset["type"] in ("material", "decal"):
        res = dl["attributes"].split("-")[0]
        arm = f"{asset['id']}_{res}_ARM.png"
        if status == "downloaded" or not (folder / arm).exists():
            arm, packed_from = pack_arm(folder, asset["id"], res)

    record = dict(asset)
    record.pop("downloads", None)
    record["drs"] = {
        "source": "ambientCG",
        "page": asset.get("url", f"https://ambientcg.com/a/{asset['id']}"),
        "licence": "CC0",
        "downloaded": datetime.date.today().isoformat(),
        "download": dl["attributes"],
        "files": sorted(p.name for p in folder.iterdir() if p.name != "info.json"),
    }
    record["name"] = asset.get("title", asset["id"])
    record["authors"] = {"ambientCG": "All"}
    info_path.write_text(json.dumps(record, indent=1), encoding="utf-8")

    json.dump({"folder": str(folder), "status": status, "download": dl["attributes"],
               "arm": arm, "arm_packed_from": packed_from or "already packed",
               "files": record["drs"]["files"], "maps": asset.get("maps"),
               "dimensions": asset.get("dimensions")}, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
