import os

import bpy

VIEW_LAYER_NAME = "Utility"
MATERIAL_NAME = "Dirt_Override"
LIBRARY_PARTS = ("ASSETS_Blender", "Materials", "Utility_Pass_Materials.blend")
# Studio library, used when no ASSETS_Blender folder sits above the open .blend.
FALLBACK_LIBRARY = os.path.join(r"V:\BRIAN_stuff\_Projects\Meta-Insight_Global", *LIBRARY_PARTS)


def find_library():
    """Path of Utility_Pass_Materials.blend: the nearest ASSETS_Blender above the open file, else the studio one."""
    if bpy.data.filepath:
        folder = os.path.dirname(os.path.abspath(bpy.data.filepath))
        while True:
            candidate = os.path.join(folder, *LIBRARY_PARTS)
            if os.path.isfile(candidate):
                return candidate
            parent = os.path.dirname(folder)
            if parent == folder:
                break
            folder = parent
    if os.path.isfile(FALLBACK_LIBRARY):
        return FALLBACK_LIBRARY
    raise ValueError(f"Utility pass library not found: {FALLBACK_LIBRARY}")


def _get_material(lines):
    """Dirt_Override from this file, appended from the library on first use."""
    material = bpy.data.materials.get(MATERIAL_NAME)
    if material is not None:
        lines.append(f"material: using {MATERIAL_NAME} already in this file")
        return material
    library = find_library()
    # Relative texture paths only make sense once the file has a location to be relative to.
    with bpy.data.libraries.load(library, link=False, relative=bool(bpy.data.filepath)) as (src, dst):
        if MATERIAL_NAME not in src.materials:
            raise ValueError(f"{MATERIAL_NAME} not found in {library}")
        dst.materials = [MATERIAL_NAME]
    material = bpy.data.materials[MATERIAL_NAME]
    # Only the override uses it, so a fake user keeps it through a save.
    material.use_fake_user = True
    lines.append(f"material: appended {MATERIAL_NAME} from {library}")
    return material


def add_utility_pass(scene):
    """Add a Utility view layer to `scene` that overrides every material with Dirt_Override.

    Dirt_Override writes the dirt mask (red), speckle (green) and stain (blue) channels.
    An existing Utility layer is kept and its override is re-applied. Returns the report lines.
    """
    lines = []
    material = _get_material(lines)

    view_layer = scene.view_layers.get(VIEW_LAYER_NAME)
    if view_layer is None:
        view_layer = scene.view_layers.new(VIEW_LAYER_NAME)
        lines.append(f"view layer: created {VIEW_LAYER_NAME}")
    else:
        lines.append(f"view layer: {VIEW_LAYER_NAME} already exists")
    view_layer.use = True
    view_layer.material_override = material
    lines.append(f"override: {VIEW_LAYER_NAME} -> {material.name}")
    return lines
