# Copyright (c) 2026 Steven Wright. Licensed under the MIT License.
"""Unpack a Kenney kit zip into DrsAssets/Kits/Kenney/<kit>/ and record it.

Kenney's site gives download links only to a browser session, so the user downloads the
kit's zip from https://kenney.nl/assets/<kit> and this script takes it from there. It
checks the kit page says CC0, unpacks the zip (refusing paths that leave the kit folder),
and writes info.json with the kit's models, for Find's index and the Record skill.

    python -I fetch_kenney.py <kit> <zip file> [--assets <DrsAssets folder>]
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import sys
import urllib.request
import zipfile

USER_AGENT = {"User-Agent": "DrsXrTestContent-asset-tools/0.1"}
MODEL_SUFFIXES = (".glb", ".gltf", ".fbx", ".obj")


def find_assets_root(explicit):
    if explicit:
        return pathlib.Path(explicit)
    if os.environ.get("DRS_ASSETS"):
        return pathlib.Path(os.environ["DRS_ASSETS"])
    return pathlib.Path(__file__).resolve().parents[4].parent / "DrsAssets"


def kit_page(kit):
    url = f"https://kenney.nl/assets/{kit}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=USER_AGENT)) as r:
        html = r.read().decode("utf-8", "replace")
    title = re.search(r"<h1[^>]*>([^<]+)</h1>", html)
    tags = re.findall(r"assets/tag:([a-z0-9-]+)", html)
    return {
        "page": url,
        "name": title.group(1).strip() if title else kit,
        "cc0": "creativecommons.org/publicdomain/zero/1.0" in html,
        "tags": sorted(set(tags)),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kit", help="the kit's name in its page URL, such as furniture-kit")
    parser.add_argument("zip")
    parser.add_argument("--assets")
    args = parser.parse_args()

    page = kit_page(args.kit)
    if not page["cc0"]:
        raise SystemExit(f"{page['page']} doesn't show a CC0 licence; check it before using the kit")

    folder = find_assets_root(args.assets) / "Kits" / "Kenney" / args.kit
    root = folder.resolve()
    with zipfile.ZipFile(args.zip) as z:
        for member in z.infolist():
            if member.is_dir():
                continue
            target = (folder / member.filename).resolve()
            if root not in target.parents:
                raise SystemExit(f"refusing {member.filename}: it leaves the kit folder")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(member))

    models = sorted(str(p.relative_to(folder)).replace("\\", "/") for p in folder.rglob("*") if p.suffix.lower() in MODEL_SUFFIXES)
    record = {
        "name": page["name"],
        "tags": page["tags"],
        "authors": {"Kenney": "All"},
        "models": models,
        "drs": {
            "source": "Kenney",
            "page": page["page"],
            "licence": "CC0",
            "downloaded": datetime.date.today().isoformat(),
        },
    }
    (folder / "info.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    json.dump({"folder": str(folder), "name": page["name"], "models": len(models), "examples": models[:10]}, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
