# Copyright (c) 2026 Steven Wright. Licensed under the MIT License.
"""Editor-side licence tags and the licence check for DrsXrTestContent.

Runs inside Unreal Editor's Python; load it as drs_prepare is loaded (see SKILL.md).
"""
import json
import unreal

CONTENT_ROOT = "/DrsXrTestContent"
# Classes made from third-party files. Materials, instances, maps and Blueprints are made here.
SOURCED_CLASSES = (unreal.StaticMesh, unreal.SkeletalMesh, unreal.Texture, unreal.SoundWave)
EAL = unreal.EditorAssetLibrary


def tag_folder(asset_name, info_path, material=False, sky=False):
    """Set Source, Author and Licence tags on every sourced asset in Props/<asset_name>.

    For a prop, asset_name is "<Group>/<Asset>", such as "Plants/PottedPlant01".

    With material=True the folder is the shared material's, Materials/<asset_name>; with
    sky=True it is the sky's, Skies/<asset_name>.
    """
    with open(info_path, encoding="utf-8") as f:
        info = json.load(f)
    tags = {
        "Source": info["drs"]["page"],
        # ambientCG names no authors, so the source stands in.
        "Author": ", ".join(info.get("authors", {})) or info["drs"]["source"],
        "Licence": info["drs"]["licence"],
    }
    tagged = []
    kind = "Materials" if material else "Skies" if sky else "Props"
    folder = f"{CONTENT_ROOT}/{kind}/{asset_name}"
    for path in EAL.list_assets(folder, True, False):
        o = EAL.load_asset(path)
        if isinstance(o, SOURCED_CLASSES):
            for k, v in tags.items():
                EAL.set_metadata_tag(o, k, v)
            EAL.save_loaded_asset(o, False)
            tagged.append(o.get_name())
    return tagged


def mark_own(asset_path, source=None):
    """Mark an asset made for this plugin, such as a mesh built in step 3.

    source says how it was made, such as "Generated: Geometry Script, build_work_table_ue.py".
    """
    o = EAL.load_asset(asset_path)
    EAL.set_metadata_tag(o, "Licence", "Own (MIT)")
    EAL.set_metadata_tag(o, "Author", "DrsXrTestContent")
    if source:
        EAL.set_metadata_tag(o, "Source", source)
    EAL.save_loaded_asset(o, False)


def check():
    """Sourced assets in the plugin with no Licence tag."""
    missing = []
    for path in EAL.list_assets(CONTENT_ROOT, True, False):
        o = EAL.load_asset(path)
        if isinstance(o, SOURCED_CLASSES) and not EAL.get_metadata_tag(o, "Licence"):
            missing.append(path.split(".")[0])
    return missing
