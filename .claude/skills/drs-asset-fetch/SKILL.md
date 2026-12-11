---
name: drs-asset-fetch
description: Download a chosen third-party asset's source files (Poly Haven models, texture sets or HDRIs; ambientCG materials; Kenney kits) into the local DrsAssets folder for DrsXrTestContent, checking them and saving their licence metadata. Use once the user has picked an asset for a DrsXr test or showroom map, or asks to download, fetch or get an asset from Poly Haven, ambientCG or Kenney. Then run drs-asset-prepare.
---

# Fetch an asset into DrsAssets

Source files never go into a repository. They live in a `DrsAssets` folder next to the project folder, or where the `DRS_ASSETS` environment variable points, laid out as `<Kind>/<Source>/<asset id>/`:

| Kind | Folder |
|---|---|
| Model, with its textures | `Meshes` |
| PBR texture set for one material | `Materials` |
| Single image, such as a decal | `Textures` |
| Skybox | `HDRIs` |
| Whole Kenney kit | `Kits/Kenney/<kit>` |

Fetch only what the user picked. Check the licence first: CC0 by preference, CC-BY only with a credit the user accepts, nothing that bans redistributing the asset (rules in `Plugins/DrsXrTestContent/CLAUDE.md`).

## Poly Haven

```
python -I .claude/skills/drs-asset-fetch/scripts/fetch_polyhaven.py <asset id> [--res 2k]
```

- Downloads 2K by default, so there is room to drop to 1K later without downloading again.
- Models come as glTF, plus the DirectX normal map (`nor_dx`), the packed ARM map and any alpha mask, since the glTF's own maps don't fit Unreal. A model with several materials names them by part (`leaves_nor_dx`, `pot_arm`, `leaves_alpha`). Where Poly Haven offers only `nor_gl` for a part, Prepare flips its green channel.
- Checks every file against Poly Haven's md5, and skips files already present.
- Saves the `/info` response as `info.json` beside the files, with a `drs` section (source, page, licence, download date) that drs-asset-record reads.
- Prints the folder, the files, the authors, the polycount and the size in cm.

Leave the downloaded files exactly as they are. All changes, such as resizing or recolouring, happen in the editor, so a fetch can be re-run.

## ambientCG

```
python -I .claude/skills/drs-asset-fetch/scripts/fetch_ambientcg.py <asset id> [--res 2K]
```

- Downloads the JPG zip, checks it against the size the API lists (ambientCG publishes no hash), unpacks the maps by file name only, and deletes the zip.
- Skips the OpenGL normal map and the files for other tools (USD, MaterialX, Blender, Godot).
- Packs ambient occlusion, roughness and metalness into `<id>_<res>_ARM.png` (R, G and B), the layout the plugin's masters read. A set without AO or metalness gets plain white or black there. The separate maps stay as they came.
- Packing needs Pillow (`python -m pip install --user Pillow`). The script finds it in the user's packages even under `-I`.
- An HDRI comes as an EXR, with a tone-mapped JPG preview beside it. Fetch skies at `--res 4K`, since a sky fills the view and 2K looks soft.
- Writes `info.json` with the same `drs` section as Poly Haven's.
- Re-running at the same resolution downloads nothing.

## Kenney

Kenney's site gives download links only to a browser session, so a kit can't be downloaded by script. Download only when one of the kit's models is picked, then:

1. Ask the user to download the kit's zip from `https://kenney.nl/assets/<kit>`, using the Download button, then "Continue without donating" if they don't want to donate.
2. Unpack and record it:

   ```
   python -I .claude/skills/drs-asset-fetch/scripts/fetch_kenney.py <kit> <zip file>
   ```

   It checks the kit page shows CC0, refuses zip entries that would land outside the kit folder, and writes `info.json` with the kit's tags and every model file. Find uses that to search the kits already downloaded.
