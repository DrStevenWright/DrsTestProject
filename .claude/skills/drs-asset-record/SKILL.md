---
name: drs-asset-record
description: Record a prepared third-party asset's licence in DrsXrTestContent - its row in Licences.md and Source, Author and Licence metadata tags on its UE assets - and check the plugin for assets with no licence. Use after drs-asset-prepare once the user approves the asset, or when the user asks to record, credit or check asset licences in DrsXrTestContent.
---

# Record an asset's licence

Every third-party asset in DrsXrTestContent has its licence recorded in two places, so the record stays with the asset. Both come from the `info.json` that drs-asset-fetch saved beside the source files.

1. **Licences.md row** (run from the project root):

   ```
   python -I .claude/skills/drs-asset-record/scripts/licence_row.py <DrsAssets folder>/info.json <Group>/<Asset> [--assets SM_X T_X_D …]
   ```

   It adds one row per source asset, or replaces the row with the same source page. `--assets` lists the UE assets made from it; by default these are `SM_<Asset>` and its `_D`, `_N` and `_ARM` textures. CC-BY gets a credit line; CC0 needs none.
   - For a shared material, pass its name (`WoodFineBrown`) as `<Asset>` with `--material`: the row then names `Materials/<Material>` and its textures. For a sky, pass its name with `--sky`, for `Skies/<Sky>` and its cube texture.

2. **Metadata tags**, in the open editor through `mcp__rider__ue_execute_python`. Load [`scripts/drs_record.py`](scripts/drs_record.py) the way drs-asset-prepare loads its module (with `sys.dont_write_bytecode = True`, so no `__pycache__` lands in the repo), then:

   ```python
   r.tag_folder("<Group>/<Asset>", "<DrsAssets folder>/info.json")
   ```

   It tags the meshes, textures and sounds in `Props/<Group>/<Asset>/`, in `Materials/<Material>/` with `material=True`, or in `Skies/<Sky>/` with `sky=True`. Materials and instances are made here, so they get no tags.

3. **Generated assets** have no row. Mark each with `r.mark_own(<path>, "Generated: <tool> (route <n>), <script name>, <its DrsAssets folder>")`, which tags it `Own (MIT)` with that source. In a string sent through `ue_execute_python`, build the script's file name in pieces (`"name" + ".py"`): the runner takes text containing `.py ` as a file to run.

4. **Check:** `r.check()` lists sourced assets in the plugin with no `Licence` tag. Report any it finds. An asset we made ourselves is marked with `r.mark_own(<path>)`.

Leave the changes unstaged. The user reviews and commits them.
