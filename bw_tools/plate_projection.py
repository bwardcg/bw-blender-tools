import bpy

MATERIAL_NAME = "Plate_Projection"


def find_plate(scene):
    """(image, image_user) of the active camera's background plate.

    Prefers the first visible background image, else the first one that has an image at all.
    """
    camera = scene.camera
    if camera is None or camera.type != 'CAMERA':
        raise ValueError("The scene has no active camera.")
    plates = [bg for bg in camera.data.background_images if bg.source == 'IMAGE' and bg.image]
    if not plates:
        raise ValueError(f"{camera.name} has no background image to project. Add the plate in the camera's "
                         "Background Images first.")
    plate = next((bg for bg in plates if bg.show_background_image), plates[0])
    return plate.image, plate.image_user


def build_material(scene, lines):
    """Emission material that shows the camera's plate through the camera's own view."""
    image, plate_user = find_plate(scene)
    material = bpy.data.materials.new(MATERIAL_NAME)
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()

    coord = tree.nodes.new("ShaderNodeTexCoord")
    coord.location = (-700, 0)
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-450, 0)
    tex.image = image
    tex.extension = 'EXTEND'
    tex.interpolation = 'Linear'
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.location = (-100, 0)
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    out.location = (150, 0)

    # Same frame mapping as the camera's background image, so the sequence lines up with the shot.
    user = tex.image_user
    user.frame_start = plate_user.frame_start
    user.frame_offset = plate_user.frame_offset
    user.frame_duration = plate_user.frame_duration
    user.use_cyclic = plate_user.use_cyclic
    user.use_auto_refresh = True

    tree.links.new(coord.outputs["Window"], tex.inputs["Vector"])
    tree.links.new(tex.outputs["Color"], emission.inputs["Color"])
    tree.links.new(emission.outputs["Emission"], out.inputs["Surface"])
    lines.append(f"material: created {material.name} from {scene.camera.name} plate {image.name}")
    return material


def project_plate(scene, objects):
    """Assign a Plate_Projection material to `objects`, creating it on first use. Returns the report lines."""
    targets = [o for o in objects if o.type == 'MESH' and o.library is None]
    if not targets:
        raise ValueError("Select at least one mesh object to project the plate onto.")

    lines = []
    material = bpy.data.materials.get(MATERIAL_NAME)
    if material is None:
        material = build_material(scene, lines)
    else:
        lines.append(f"material: using {MATERIAL_NAME} already in this file")

    for obj in targets:
        if not obj.material_slots:
            obj.data.materials.append(material)
            lines.append(f"{obj.name}: assigned {material.name}")
            continue
        slot = obj.material_slots[obj.active_material_index]
        before = slot.material.name if slot.material else "empty slot"
        slot.material = material
        lines.append(f"{obj.name}: assigned {material.name} (replaced {before})")
    return lines
