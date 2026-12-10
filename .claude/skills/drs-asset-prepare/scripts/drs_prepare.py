# Copyright (c) 2026 Steven Wright. Licensed under the MIT License.
"""Editor-side helpers for preparing a fetched asset in DrsXrTestContent.

Runs inside Unreal Editor's Python. Load it with:

    import sys, importlib
    sys.path.append("<project>/.claude/skills/drs-asset-prepare/scripts")
    import drs_prepare; importlib.reload(drs_prepare)

Every function works on one asset folder, /DrsXrTestContent/Props/<Asset>, and
leaves its assets saved.
"""
import unreal

CONTENT_ROOT = "/DrsXrTestContent"
MASTER_PATH = CONTENT_ROOT + "/Materials/M_Prop"
LOD_TRIANGLE_THRESHOLD = 2000  # Below this, LODs gain nothing.
QUEST_TEXTURE_MAX = 2048

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary


def asset_folder(asset_name):
    return f"{CONTENT_ROOT}/Props/{asset_name}"


def _import(tasks):
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)


def _task(filename, dest, name=None):
    t = unreal.AssetImportTask()
    t.filename = filename
    t.destination_path = dest
    if name:
        t.destination_name = name
    t.automated = True
    t.replace_existing = True
    t.save = False
    return t


def import_mesh(source_file, asset_name):
    """Import a glTF or FBX mesh as SM_<asset_name>, without Interchange's materials and textures.

    Interchange imports into a subfolder named after the file, with its own material and
    textures; the mesh is moved out and the rest deleted, since the asset gets an instance
    of the shared master instead. Nanite is turned off.
    """
    folder = asset_folder(asset_name)
    task = _task(source_file, folder)
    _import([task])
    meshes = [p for p in task.imported_object_paths if isinstance(unreal.load_asset(p), unreal.StaticMesh)]
    if len(meshes) != 1:
        raise RuntimeError(f"expected one static mesh, got {meshes}; combine the meshes in the source first")
    sm_path = f"{folder}/SM_{asset_name}"
    imported_mesh = meshes[0].split(".")[0]
    if EAL.does_asset_exist(sm_path):
        EAL.delete_asset(sm_path)
    EAL.rename_asset(imported_mesh, sm_path)
    for p in task.imported_object_paths:
        path = p.split(".")[0]
        if path != imported_mesh and EAL.does_asset_exist(path):
            EAL.delete_asset(path)
    # Interchange's subfolder, named after the file, is empty now.
    subfolder = f"{folder}/{imported_mesh[len(folder) + 1:].split('/')[0]}"
    if subfolder != folder and EAL.does_directory_exist(subfolder):
        EAL.delete_directory(subfolder)
    sm = unreal.load_asset(sm_path)
    _set_nanite(sm, False)
    EAL.save_loaded_asset(sm, False)
    return sm


def _set_nanite(sm, enabled):
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = enabled
    sm.set_editor_property("nanite_settings", ns)


def load_mesh(asset_name):
    return unreal.load_asset(f"{asset_folder(asset_name)}/SM_{asset_name}")


def vertex_heights(asset_name, places=1):
    """The mesh's distinct vertex heights in cm, to find where its parts start and end."""
    md = load_mesh(asset_name).get_static_mesh_description(0)
    return sorted({round(md.get_vertex_position(unreal.VertexID(i)).z, places) for i in range(md.get_vertex_count())})


def footprints(asset_name, below_cm=1.0):
    """The x/y extent of the vertices below a height, per quadrant: where legs or feet stand."""
    md = load_mesh(asset_name).get_static_mesh_description(0)
    pts = [md.get_vertex_position(unreal.VertexID(i)) for i in range(md.get_vertex_count())]
    out = {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = [p for p in pts if p.z < below_cm and p.x * sx > 0 and p.y * sy > 0]
            if q:
                out[(sx, sy)] = (min(p.x for p in q), max(p.x for p in q), min(p.y for p in q), max(p.y for p in q))
    return out


def raise_above(asset_name, above_cm, by_cm):
    """Move every vertex above a height up, stretching what crosses it, such as a table's legs.

    Changes the source model, so a rebuild keeps it. Returns the new bounds.
    """
    sm = load_mesh(asset_name)
    md = sm.get_static_mesh_description(0)
    for i in range(md.get_vertex_count()):
        vid = unreal.VertexID(i)
        if md.is_vertex_valid(vid):
            p = md.get_vertex_position(vid)
            if p.z > above_cm:
                md.set_vertex_position(vid, unreal.Vector(p.x, p.y, p.z + by_cm))
    sm.build_from_static_mesh_descriptions([md])
    EAL.save_loaded_asset(sm, False)
    return bounds(asset_name)


def bounds(asset_name):
    b = load_mesh(asset_name).get_bounding_box()
    return [round(v, 2) for v in (b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z)]


def set_box_collision(asset_name, boxes):
    """Replace the mesh's simple collision with aligned boxes, each ((cx, cy, cz), (sx, sy, sz)) in cm."""
    sm = load_mesh(asset_name)
    dm = unreal.DynamicMesh()
    po = unreal.GeometryScriptPrimitiveOptions()
    for (cx, cy, cz), (sx, sy, sz) in boxes:
        unreal.GeometryScript_Primitives.append_box(
            dm, po, unreal.Transform(location=unreal.Vector(cx, cy, cz - sz / 2)), sx, sy, sz, 0, 0, 0,
            unreal.GeometryScriptPrimitiveOriginMode.BASE)
    opts = unreal.GeometryScriptCollisionFromMeshOptions()
    opts.method = unreal.GeometryScriptCollisionGenerationMethod.ALIGNED_BOXES
    opts.max_shape_count = len(boxes)
    col = unreal.GeometryScript_Collision.generate_collision_from_mesh(dm, opts)
    unreal.GeometryScript_Collision.set_simple_collision_of_static_mesh(col, sm, unreal.GeometryScriptSetSimpleCollisionOptions())
    EAL.save_loaded_asset(sm, False)
    return unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_simple_collision_count(sm)


def material_folder(material_name):
    return f"{CONTENT_ROOT}/Materials/{material_name}"


def _home(asset_name, material):
    """(folder, name) for a material's assets: a shared material's own folder, or the object's."""
    return (material_folder(material), material) if material else (asset_folder(asset_name), asset_name)


def import_textures(asset_name, base_color=None, normal=None, arm=None, material=None):
    """Import T_<name>_D, _N and _ARM with the settings Quest needs. Pass the files that exist.

    The normal map must use DirectX green. ARM packs ambient occlusion, roughness and metallic
    into R, G and B, so it is linear with Masks compression. For a shared, tiling material,
    pass material, named for the surface (such as "WoodFineBrown"): the textures then go in
    Materials/<material>/ as T_<material>_D and so on. Without it they are the object's own,
    in Props/<asset>/ as T_<asset>_D.
    """
    folder, name = _home(asset_name, material)
    spec = [("_D", base_color), ("_N", normal), ("_ARM", arm)]
    _import([_task(f, folder, f"T_{name}{s}") for s, f in spec if f])
    out = {}
    for suffix, f in spec:
        if not f:
            continue
        t = unreal.load_asset(f"{folder}/T_{name}{suffix}")
        if suffix == "_N":
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property("srgb", False)
            t.set_editor_property("flip_green_channel", False)
        elif suffix == "_ARM":
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            t.set_editor_property("srgb", False)
        t.set_editor_property("max_texture_size", QUEST_TEXTURE_MAX)
        EAL.save_loaded_asset(t, False)
        out[suffix] = t
    return out


def ensure_master():
    """The shared master for props, M_Prop: BaseColor, Normal and ARM texture parameters, one-sided."""
    if EAL.does_asset_exist(MASTER_PATH):
        return unreal.load_asset(MASTER_PATH)
    raise RuntimeError(
        f"{MASTER_PATH} is missing. It was made by hand for the pilot; restore it from git "
        "rather than rebuilding it, so instances keep their parent.")


def make_instance(asset_name, textures, material=None, slots=None, tile_size=None):
    """An instance of M_Prop with the textures, assigned to the mesh's slots.

    Without material it is MI_<asset>, the object's own, on every slot. With material it is the
    shared MI_<material> in Materials/<material>/, on the named slots (all if none are named).
    tile_size is the real-world size of one texture tile in metres, as the source publishes it;
    it sets M_Prop's TileSize, for meshes with 1 UV unit per metre.
    """
    folder, base = _home(asset_name, material)
    name = f"MI_{base}"
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, ensure_master())
    for param, suffix in (("BaseColor", "_D"), ("Normal", "_N"), ("ARM", "_ARM")):
        if suffix in textures:
            MEL.set_material_instance_texture_parameter_value(mi, param, textures[suffix])
    if tile_size:
        MEL.set_material_instance_scalar_parameter_value(mi, "TileSize", tile_size)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi, False)
    sm = load_mesh(asset_name)
    names = [str(m.material_slot_name) for m in sm.static_materials]
    if slots:
        missing = [s for s in slots if s not in names]
        if missing:
            raise RuntimeError(f"no material slots {missing}; the mesh has {names}")
    for i, slot in enumerate(names):
        if not slots or slot in slots:
            sm.set_material(i, mi)
    EAL.save_loaded_asset(sm, False)
    return mi


SKY_MASTER_PATH = CONTENT_ROOT + "/Materials/M_Sky"


def sky_folder(sky_name):
    return f"{CONTENT_ROOT}/Skies/{sky_name}"


def import_sky(hdri_file, sky_name):
    """Import an HDRI (EXR or HDR, long-lat) as the cube texture T_<sky>_Cube in Skies/<sky>/.

    Interchange turns only .hdr into a cube by default, so the import widens that to .exr. A
    re-import deletes the old cube first, since Interchange names the new one after the file;
    make_sky_instance then points MI_<sky> at the new one.
    """
    folder = sky_folder(sky_name)
    path = f"{folder}/T_{sky_name}_Cube"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    pipeline = unreal.InterchangeGenericTexturePipeline()
    pipeline.set_editor_property("file_extensions_to_import_as_long_lat_cubemap", ["hdr", "exr"])
    params = unreal.ImportAssetParameters()
    params.is_automated = True
    params.replace_existing = True
    params.set_editor_property("override_pipelines", [unreal.SoftObjectPath(pipeline.get_path_name())])
    source = unreal.InterchangeManager.create_source_data(hdri_file)
    imported = unreal.InterchangeManager.get_interchange_manager_scripted().import_asset(folder, source, params)
    if not imported:
        raise RuntimeError(f"could not import {hdri_file}")
    first = imported[0].get_path_name().split(".")[0]
    if first != path:
        EAL.rename_asset(first, path)
    cube = unreal.load_asset(path)
    if not isinstance(cube, unreal.TextureCube):
        raise RuntimeError(f"{path} imported as {type(cube).__name__}, not a cube")
    cube.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_SKYBOX)
    cube.set_editor_property("max_texture_size", QUEST_TEXTURE_MAX)  # per cube face
    EAL.save_loaded_asset(cube, False)
    return cube


def make_sky_instance(sky_name, cube, rotation=0.0, intensity=1.0):
    """MI_<sky> of M_Sky, the unlit sky master: Cubemap, Rotation (turns about Z) and Intensity.

    M_Sky was made once in the editor; like M_Prop, restore it from git if it goes missing.
    """
    if not EAL.does_asset_exist(SKY_MASTER_PATH):
        raise RuntimeError(f"{SKY_MASTER_PATH} is missing; restore it from git.")
    folder, name = sky_folder(sky_name), f"MI_{sky_name}"
    path = f"{folder}/{name}"
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools(
        ).create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, unreal.load_asset(SKY_MASTER_PATH))
    MEL.set_material_instance_texture_parameter_value(mi, "Cubemap", cube)
    MEL.set_material_instance_scalar_parameter_value(mi, "Rotation", rotation)
    MEL.set_material_instance_scalar_parameter_value(mi, "Intensity", intensity)
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi, False)
    return mi


def report(asset_name):
    """Editor counts for the budget check: size, triangles, LODs, sections, collision, textures."""
    sm = load_mesh(asset_name)
    b = bounds(asset_name)
    # The textures the mesh's materials use, wherever they live (shared materials are elsewhere).
    tex, seen = [], set()
    for m in sm.static_materials:
        mi = m.material_interface
        if not isinstance(mi, unreal.MaterialInstanceConstant):
            continue
        for param in MEL.get_texture_parameter_names(mi.get_base_material()):
            o = MEL.get_material_instance_texture_parameter_value(mi, param)
            if o and o.get_path_name() not in seen:
                seen.add(o.get_path_name())
                tex.append((o.get_name(), o.blueprint_get_size_x(), o.blueprint_get_size_y(), str(o.get_editor_property("compression_settings"))))
    return {
        "size_cm": [round(b[3] - b[0], 1), round(b[4] - b[1], 1), round(b[5] - b[2], 1)],
        "triangles_lod0": sm.get_num_triangles(0),
        "lods": sm.get_num_lods(),
        "lods_needed": sm.get_num_triangles(0) >= LOD_TRIANGLE_THRESHOLD,
        "material_slots": len(sm.static_materials),
        "nanite": sm.get_editor_property("nanite_settings").enabled,
        "simple_collision_shapes": unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_simple_collision_count(sm),
        "materials": {str(m.material_slot_name): m.material_interface.get_path_name() if m.material_interface else None
                      for m in sm.static_materials},
        "textures": tex,
    }
