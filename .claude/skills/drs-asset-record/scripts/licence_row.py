# Copyright (c) 2026 Steven Wright. Licensed under the MIT License.
"""Add or replace an asset's row in DrsXrTestContent's Licences.md, from Fetch's info.json.

    python -I licence_row.py <info.json> <Asset> [--licences <Licences.md>]

The row names the asset's folder and the UE assets in it, the source page, the authors,
the licence, the download date and, for CC-BY, the credit line. A row for the same
source page is replaced, so re-running is safe.
"""
import argparse
import json
import pathlib


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("info")
    parser.add_argument("asset")
    parser.add_argument("--licences")
    parser.add_argument("--assets", nargs="*", help="UE asset names; default SM_, T_ _D/_N/_ARM")
    parser.add_argument("--material", action="store_true",
                        help="a shared material: the folder is Materials/<Asset> and the default names are its textures")
    parser.add_argument("--sky", action="store_true",
                        help="a sky: the folder is Skies/<Asset> and the default name is its cube texture")
    args = parser.parse_args()

    info = json.loads(pathlib.Path(args.info).read_text(encoding="utf-8"))
    drs = info["drs"]
    project_root = pathlib.Path(__file__).resolve().parents[4]
    licences = pathlib.Path(args.licences) if args.licences else project_root / "Plugins/DrsXrTestContent/Licences.md"

    if args.sky:
        folder, default = f"Skies/{args.asset}", [f"T_{args.asset}_Cube"]
    elif args.material:
        folder, default = f"Materials/{args.asset}", [f"T_{args.asset}_D", "_N", "_ARM"]
    else:
        # A prop is "<Group>/<Asset>"; its assets are named for the last part.
        short = args.asset.split("/")[-1]
        folder, default = f"Props/{args.asset}", [f"SM_{short}", f"T_{short}_D", "_N", "_ARM"]
    names = args.assets or default
    ue_assets = f"`{folder}`: " + ", ".join(f"`{n}`" for n in names)
    # Poly Haven names its authors and the asset's "name"; ambientCG gives a "title" and no authors.
    title = info.get("name") or info.get("title")
    authors = ", ".join(info.get("authors", {})) or drs["source"]
    credit = "None needed" if drs["licence"] == "CC0" else f"\"{title}\" by {authors}, {drs['source']}, {drs['licence']}"
    row = f"| {ue_assets} | [{drs['source']}: {title}]({drs['page']}) | {authors} | {drs['licence']} | {drs['downloaded']} | {credit} |"

    lines = licences.read_text(encoding="utf-8").splitlines()
    kept = [l for l in lines if f"]({drs['page']})" not in l]
    kept.append(row)
    licences.write_text("\n".join(kept) + "\n", encoding="utf-8")
    print(row)


if __name__ == "__main__":
    main()
