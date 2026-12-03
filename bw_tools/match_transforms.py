import bpy


def _rotation_path(item):
    """Name of the rotation property the item's rotation mode uses."""
    return {"QUATERNION": "rotation_quaternion",
            "AXIS_ANGLE": "rotation_axis_angle"}.get(item.rotation_mode, "rotation_euler")


def _locked_channels(item):
    """(property, index, value) for each locked channel, so it can be put back after the snap.

    Euler rotation locks are per axis. Quaternion and axis-angle rotation is kept only when it is
    fully locked, because restoring single components of those would give a different rotation.
    """
    locked = [("location", i, item.location[i]) for i, on in enumerate(item.lock_location) if on]
    locked += [("scale", i, item.scale[i]) for i, on in enumerate(item.lock_scale) if on]
    path = _rotation_path(item)
    if path == "rotation_euler":
        locked += [(path, i, item.rotation_euler[i]) for i, on in enumerate(item.lock_rotation) if on]
    elif all(item.lock_rotation) and (not item.lock_rotations_4d or item.lock_rotation_w):
        values = getattr(item, path)
        locked += [(path, i, values[i]) for i in range(4)]
    return locked


def _restore(item, locked):
    for path, index, value in locked:
        getattr(item, path)[index] = value


def _autokey(item, context, group=None):
    """Key the moved item's transform channels when auto-keying is on, like Blender's own snaps."""
    if not context.scene.tool_settings.use_keyframe_insert_auto:
        return
    for path in ("location", _rotation_path(item), "scale"):
        if group:
            item.keyframe_insert(path, group=group)
        else:
            item.keyframe_insert(path)


def _depth(obj):
    depth = 0
    while obj.parent:
        obj = obj.parent
        depth += 1
    return depth


def _match_objects(context):
    active = context.active_object
    if active is None:
        raise ValueError("No active object. Select the objects to move, then shift-select the source last.")
    targets = [obj for obj in context.selected_objects if obj != active]
    if not targets:
        raise ValueError("Select the objects to move, then shift-select the source object last.")

    context.view_layer.update()
    source_world = active.matrix_world.copy()
    # Parents first: a child's world position depends on where its parent ends up.
    for obj in sorted(targets, key=_depth):
        locked = _locked_channels(obj)
        obj.matrix_world = source_world
        _restore(obj, locked)
        _autokey(obj, context)
        context.view_layer.update()
    return f"Matched {len(targets)} object(s) to '{active.name}'"


def _match_bones(context):
    source = context.active_pose_bone
    if source is None:
        raise ValueError("No active bone. Select the bones to move, then shift-select the source bone last.")
    targets = [pb for pb in (context.selected_pose_bones or []) if pb != source]
    if not targets:
        raise ValueError("Select the bones to move, then shift-select the source bone last. "
                         "To snap across rigs, enter Pose Mode on both rigs together (Ctrl+Tab).")

    context.view_layer.update()
    source_rig = source.id_data
    source_world = source_rig.matrix_world @ source.matrix
    # Parents first, so each child is solved against its parent's new pose.
    for pb in sorted(targets, key=lambda pb: len(pb.parent_recursive)):
        rig = pb.id_data
        locked = _locked_channels(pb)
        # pose_bone.matrix is in armature space; Blender converts it back through the
        # parent and the bone's rest orientation into its loc/rot/scale channels.
        pb.matrix = rig.matrix_world.inverted() @ source_world
        _restore(pb, locked)
        _autokey(pb, context, group=pb.name)
        rig.data.update_tag()
        context.view_layer.update()

    rigs = sorted({pb.id_data.name for pb in targets})
    where = f" on {', '.join(rigs)}" if rigs != [source_rig.name] else ""
    return f"Matched {len(targets)} bone(s){where} to '{source_rig.name}: {source.name}'"


def match_transforms(context=None):
    """
    Moves the selected items onto the active one in world space (Selection to Active).

    Object Mode: objects match the active object. Pose Mode: bones match the active bone,
    including bones on another rig when both rigs are in Pose Mode together.
    Locked channels are left as they were. With auto-keying on, the moved items are keyed.
    Returns a short summary; raises ValueError with a message for the user when nothing can be done.
    """
    context = context or bpy.context
    if context.mode == "POSE":
        return _match_bones(context)
    if context.mode == "OBJECT":
        return _match_objects(context)
    raise ValueError("Match Transforms works in Object Mode or Pose Mode.")
