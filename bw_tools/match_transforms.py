import math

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


def _autokey(item, context, group=None, frame=None):
    """Key the moved item's transform channels when auto-keying is on, like Blender's own snaps.

    With a frame (All Keyframes), always key, at that frame.
    """
    if frame is None and not context.scene.tool_settings.use_keyframe_insert_auto:
        return
    kwargs = {}
    if group:
        kwargs["group"] = group
    if frame is not None:
        kwargs["frame"] = frame
    for path in ("location", _rotation_path(item), "scale"):
        item.keyframe_insert(path, **kwargs)


def _depth(obj):
    depth = 0
    while obj.parent:
        obj = obj.parent
        depth += 1
    return depth


def _match_objects(context, frame=None):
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
        _autokey(obj, context, frame=frame)
        context.view_layer.update()
    return f"Matched {len(targets)} object(s) to '{active.name}'"


def _match_bones(context, frame=None):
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
        _autokey(pb, context, group=pb.name, frame=frame)
        rig.data.update_tag()
        context.view_layer.update()

    rigs = sorted({pb.id_data.name for pb in targets})
    where = f" on {', '.join(rigs)}" if rigs != [source_rig.name] else ""
    return f"Matched {len(targets)} bone(s){where} to '{source_rig.name}: {source.name}'"


def _fcurves(id_data):
    """F-curves of the ID's assigned action (layered actions in Blender 4.4+, legacy before)."""
    anim = id_data.animation_data
    action = anim.action if anim else None
    if action is None:
        return []
    slot = getattr(anim, "action_slot", None)
    if slot is not None:
        from bpy_extras import anim_utils
        bag = anim_utils.action_get_channelbag_for_slot(action, slot)
        return list(bag.fcurves) if bag else []
    return list(action.fcurves)


def _source_frames(context):
    """Frames of the source's keyframes, the ticks the Timeline shows for it."""
    if context.mode == "POSE":
        source = context.active_pose_bone
        if source is None:
            raise ValueError("No active bone. Select the bones to move, then shift-select the source bone last.")
        prefix = f'pose.bones["{bpy.utils.escape_identifier(source.name)}"].'
        fcurves = [fc for fc in _fcurves(source.id_data) if fc.data_path.startswith(prefix)]
        name = source.name
    else:
        source = context.active_object
        if source is None:
            raise ValueError("No active object. Select the objects to move, then shift-select the source last.")
        fcurves = _fcurves(source)
        name = source.name
    frames = sorted({kp.co.x for fc in fcurves for kp in fc.keyframe_points})
    if not frames:
        raise ValueError(f"'{name}' has no keyframes. Turn off All Keyframes to match the current frame only.")
    return frames


def match_transforms(context=None, all_keyframes=False):
    """
    Moves the selected items onto the active one in world space (Selection to Active).

    Object Mode: objects match the active object. Pose Mode: bones match the active bone,
    including bones on another rig when both rigs are in Pose Mode together.
    Locked channels are left as they were. With auto-keying on, the moved items are keyed.
    all_keyframes: snap and key the moved items on every frame the source has a keyframe,
                   then return to the current frame.
    Returns a short summary; raises ValueError with a message for the user when nothing can be done.
    """
    context = context or bpy.context
    if context.mode == "POSE":
        match = _match_bones
    elif context.mode == "OBJECT":
        match = _match_objects
    else:
        raise ValueError("Match Transforms works in Object Mode or Pose Mode.")
    if not all_keyframes:
        return match(context)

    frames = _source_frames(context)
    scene = context.scene
    start = (scene.frame_current, scene.frame_subframe)
    try:
        for frame in frames:
            whole = math.floor(frame)
            scene.frame_set(whole, subframe=frame - whole)
            summary = match(context, frame=frame)
    finally:
        scene.frame_set(start[0], subframe=start[1])
    return f"{summary} on {len(frames)} keyframe(s)"
