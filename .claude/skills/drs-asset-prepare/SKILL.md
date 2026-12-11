---
name: drs-asset-prepare
description: Import a fetched asset from DrsAssets into the DrsXrTestContent plugin and make it Quest-ready in the open Unreal editor - names, size, textures, a shared master material instance, collision and the budget check - then show it to the user for approval. Use after drs-asset-fetch, or when the user asks to import, prepare or set up an asset for a DrsXr test or showroom map. Then run drs-asset-record.
---

# Prepare an asset in DrsXrTestContent

Runs in the open editor. If it is closed, ask the user to open it. Editor Python runs through `mcp__rider__ue_execute_python` (Rider's link to the editor); the Unreal MCP tools (`mcp__plugin_unreal-mcp_unreal-mcp__*`) give thumbnails, viewport captures and static mesh tools. Their glTF import doesn't work (FBX and OBJ only), so imports go through the module below.

Profiling and optimisation on the headset are a separate, later phase. Here the budget check uses editor counts only.

## The module

[`scripts/drs_prepare.py`](scripts/drs_prepare.py) does each step and saves what it changes. Load it at the start of every Python call:

```python
import sys, importlib, unreal
sys.dont_write_bytecode = True  # no __pycache__ in the repo
p = "<project root>/.claude/skills/drs-asset-prepare/scripts"
if p not in sys.path: sys.path.append(p)
import drs_prepare as d; importlib.reload(d)
```

## Layout and names

The rules are under Layout and Tiling in `Plugins/DrsXrTestContent/CLAUDE.md`. In short:

- Each asset's mesh goes in `/DrsXrTestContent/Props/<Group>/<Asset>/`, in one of the groups the plugin's `CLAUDE.md` lists, where `<Asset>` is the source's name in PascalCase, without a number the source adds only to tell its own variants apart (`wooden_table_02` → `WoodenTable`). Keep the number if another asset here already has the name.
- A material made for that object's own UVs goes there too, named for the object: `MI_<Asset>`, `T_<Asset>_D`, `_N`, `_ARM`.
- A tiling material is shared: it goes in `/DrsXrTestContent/Materials/<Material>/`, named for the surface (`WoodFineBrown`), as `MI_<Material>` and `T_<Material>_D` and so on. Before importing one, check `Materials/` for a shared material that already fits.
- Shared masters live in `/DrsXrTestContent/Materials/`. `M_Prop` takes `BaseColor`, `Normal` and `ARM` texture parameters (AO, roughness and metallic in R, G and B) and is one-sided. Use it for props with that texture set. `M_Foliage` is the same plus an `Opacity` texture, masked and two-sided, for leaves. A new kind of surface (glass, emissive) needs a new master, so ask first.
- A sky goes in `/DrsXrTestContent/Skies/<Sky>/`, named for what it shows (`CountrysideDay`), as `T_<Sky>_Cube` and `MI_<Sky>` of `M_Sky`, the unlit sky master (`Cubemap`, `Rotation` in turns about Z, `Intensity`, and `HighlightStart`, where highlights start to fade to white on Quest, whose display without HDR would otherwise clip them).

## Steps

Every call below takes the asset as `"<Group>/<Asset>"` (such as `"Plants/PottedPlant01"`); the assets are named for `<Asset>` alone.

1. **Import:** `d.import_mesh(<glTF or FBX>, "<Group>/<Asset>")`. It drops Interchange's own material and textures and turns Nanite off. A file with several meshes is refused; ask before combining them.
2. **Check the size:** `d.bounds("<Asset>")` against the `dimensions_cm` Fetch printed. A mismatch of 10× or 100× is a unit error in the import.
3. **Adapt to the brief:** a size the brief asks for, such as a table's standing height of about 95 cm.
   - Use `d.vertex_heights` to find where parts start and end, then `d.raise_above(<Asset>, above_cm, by_cm)` to stretch the parts that cross a height. This keeps the top's proportions, unlike scaling.
   - Scale uniformly only when the whole object should be bigger.
   - Stretching stretches the texture along it too. Say so, and look at the result.
4. **Textures:** `d.import_textures("<Asset>", base_color, normal, arm)` with the DirectX normal map (Poly Haven's `nor_dx`, ambientCG's `NormalDX`) and the ARM texture (ambientCG's is the packed `_ARM.png` Fetch made). It sets Normal compression on `_N`, Masks with sRGB off on `_ARM`, and caps them at 2K.
5. **Material:** `d.make_instance("<Asset>", textures)` makes `MI_<Asset>` of `M_Prop` and puts it on every slot.
   - For a shared material, pass `material="<Material>"` to both `import_textures` and `make_instance`, with `slots=[<slot names>]` and `tile_size=<metres>` on `make_instance`. The tile size is the one the source publishes (ambientCG's `dimensions` from Fetch, in cm); it sets `M_Prop`'s `TileSize`.
   - An existing shared material needs only `make_instance` with `material` and `slots`: it reuses the instance and its textures.
   - A model with several materials (a plant's pot and leaves): name the slots by part with `d.rename_slots`, then pass `part="<Part>"` to both calls and `slots=["<Part>"]` to `make_instance`. Leaves add `opacity=<alpha map>` to `import_textures` and `master=d.FOLIAGE_MASTER_PATH` to `make_instance`; an OpenGL-only normal map adds `flip_green=True`.
   - A source in several pieces, or with several variants side by side, is joined first in Blender with `DrsAssets/Meshes/PolyHaven/combine_plant_blender.py`, into a new `.glb` beside the download.
6. **Collision:**
   - Simple boxes, `d.set_box_collision("<Asset>", [((cx, cy, cz), (sx, sy, sz)), …])` in cm. Use one per solid part, found from `d.vertex_heights` and `d.footprints`.
   - Use convex hulls (`generate_convex_collisions` in the MCP StaticMeshTools) only for rounded shapes boxes fit badly.
   - The hands pass through static meshes, so collision is for pushed objects landing and bouncing, and for traces such as the laser.
7. **Lightmap:** a source without lightmap UVs (most foliage) gets `d.generate_lightmap("<Asset>", 64)`. Lighting it from the volumetric lightmap alone leaves it too dark.
8. **LODs:** only when `report` says `lods_needed` (2,000 triangles or more). Then use `generate_lods` in the MCP StaticMeshTools, for example `[0.5, 0.25]`.
9. **Budget check:** `d.report("<Asset>")` gives the size, triangles, LODs, material slots, Nanite, collision shapes and textures.
   - Compare them with the plugin's budget (`Plugins/DrsXrTestContent/CLAUDE.md`).
   - Flag anything over it, but don't simplify unasked: that is the user's call.
10. **Show it:** take a thumbnail with `CaptureAssetImage` from the MCP EditorAppToolset.
   - The image comes back as base64 in a saved result file. Decode it to a PNG in the scratchpad, look at it, and tell the user what it shows.
   - Ask the user to approve the asset before Record.

## Skies

An HDRI from Fetch becomes a sky, not a prop:

1. `cube = d.import_sky(<EXR or HDR>, "<Sky>")` imports it as the cube texture `T_<Sky>_Cube`, with the Skybox texture group.
2. `d.make_sky_instance("<Sky>", cube)` makes `MI_<Sky>`.
3. In the map, put `MI_<Sky>` on `/Engine/EngineSky/SM_SkySphere` at scale 10, with no shadow, no collision and a lightmap resolution override of 4, and add a static SkyLight that captures the scene.
4. Aim the static sun at the HDRI's sun: capture views around the horizon to find it, then point the light the opposite way. `Rotation` on the instance turns the sky instead, when the sun must come from a set side.

## Placing it

Only when the user names a map: spawn the mesh with `EditorActorSubsystem.spawn_actor_from_object`. Give it a label that says what it is, with no brand prefix (`WorkTable`, not `DrsWorkTable`), and Static mobility, keep it clear of what is there, and save the level. Report its location.

## After a change to a step

If a fix works on an asset, change the module too, so the next asset gets it.
