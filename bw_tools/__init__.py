bl_info = {
    "name": "BW Tools",
    "author": "bwardcg",
    "version": (1, 5, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > BW Tools; Shader Editor > Sidebar > BW Tools",
    "description": "Studio tools: Playblast, Match Transforms, Snap Locators, Freeze Geo, Add Utility Pass and Connect Textures.",
    "category": "Object",
}

# On re-enable or Reload Scripts Blender reloads only this module; submodules stay cached
# in sys.modules, so reload them too or the old tool code keeps running.
if "bpy" in locals():
    import importlib
    import sys
    for _name in ("playblast", "match_transforms", "snap_locators", "freeze_geo", "connect_textures",
                  "utility_pass", "plate_projection"):
        _mod = sys.modules.get(f"{__name__}.{_name}")
        if _mod is not None:
            importlib.reload(_mod)

import bpy

from .playblast import run_playblast
from .match_transforms import match_transforms
from .snap_locators import snap_locators
from .freeze_geo import freeze_geo
from .connect_textures import connect_textures
from .utility_pass import add_utility_pass
from .plate_projection import project_plate


PLAY_WHEN_DONE_DESC = "Open the movie in the default video player once encoding finishes"


class BWTOOLS_PlayblastSettings(bpy.types.PropertyGroup):
    """Panel checkbox state for Playblast, saved with the scene"""
    play_when_done: bpy.props.BoolProperty(name="Play When Done", description=PLAY_WHEN_DONE_DESC,
                                           default=False)


class BWTOOLS_OT_playblast(bpy.types.Operator):
    """Render an OpenGL viewport playblast to an .mp4 next to the .blend file"""
    bl_idname = "bwtools.playblast"
    bl_label = "Playblast"
    bl_options = {'REGISTER'}

    # No update callback: the panel sets this from draw() on every redraw (see Snap Locators).
    play_when_done: bpy.props.BoolProperty(name="Play When Done", description=PLAY_WHEN_DONE_DESC,
                                           default=False)

    def execute(self, context):
        try:
            run_playblast(play_when_done=self.play_when_done)
        except Exception as e:
            self.report({'ERROR'}, f"Playblast error: {e}")
            return {'CANCELLED'}

        return {'FINISHED'}


ALL_KEYFRAMES_DESC = ("Snap and keyframe the moved items on every frame the source has a keyframe "
                      "(its ticks on the Timeline), then return to the current frame")


class BWTOOLS_MatchTransformsSettings(bpy.types.PropertyGroup):
    """Panel checkbox state for Match Transforms, saved with the scene"""
    all_keyframes: bpy.props.BoolProperty(name="All Keyframes", description=ALL_KEYFRAMES_DESC,
                                          default=False)


class BWTOOLS_OT_match_transforms(bpy.types.Operator):
    """Snap the selected objects onto the active object in world space. In Pose Mode, snap the selected bones onto the active bone, also across rigs (Ctrl+Tab both rigs into Pose Mode). Locked channels are kept"""
    bl_idname = "bwtools.match_transforms"
    bl_label = "Match Transforms"
    bl_options = {'REGISTER', 'UNDO'}

    # No update callback: the panel sets this from draw() on every redraw (see Snap Locators).
    all_keyframes: bpy.props.BoolProperty(name="All Keyframes", description=ALL_KEYFRAMES_DESC,
                                          default=False)

    def execute(self, context):
        try:
            summary = match_transforms(context, all_keyframes=self.all_keyframes)
        except ValueError as e:
            self.report({'WARNING'}, str(e))
            return {'CANCELLED'}
        except Exception as e:
            self.report({'ERROR'}, f"Match Transforms error: {e}")
            return {'CANCELLED'}

        self.report({'INFO'}, summary)
        return {'FINISHED'}


AS_PARENT_DESC = ("Parent each selected object under its new locator, with location, rotation, scale "
                  "and deltas zeroed. Turns Constrain off")
CONSTRAIN_DESC = ("Give each new locator a Copy Transforms constraint targeting its object. "
                  "Turns As Parent off")


def _exclusive(this, other):
    """Update callback that turns `other` off when `this` is turned on."""
    def update(self, _context):
        if getattr(self, this) and getattr(self, other):
            setattr(self, other, False)
    return update


class BWTOOLS_SnapLocatorsSettings(bpy.types.PropertyGroup):
    """Panel checkbox state for Snap Locators, saved with the scene"""
    as_parent: bpy.props.BoolProperty(name="As Parent", description=AS_PARENT_DESC, default=False,
                                      update=_exclusive("as_parent", "constrain"))
    constrain: bpy.props.BoolProperty(name="Constrain", description=CONSTRAIN_DESC, default=False,
                                      update=_exclusive("constrain", "as_parent"))


class BWTOOLS_OT_snap_locators(bpy.types.Operator):
    """Create an unparented "loc_" empty in the Scene Collection at the world transform of each selected object"""
    bl_idname = "bwtools.snap_locators"
    bl_label = "Snap Locators"
    bl_options = {'REGISTER', 'UNDO'}

    # No update callbacks here: the panel sets these from draw() on every redraw, and an
    # update callback firing from draw() left viewport gizmos unclickable while the panel showed.
    as_parent: bpy.props.BoolProperty(name="As Parent", description=AS_PARENT_DESC, default=False)
    constrain: bpy.props.BoolProperty(name="Constrain", description=CONSTRAIN_DESC, default=False)

    def execute(self, context):
        if self.as_parent and self.constrain:
            self.constrain = False
        try:
            created, warnings = snap_locators(as_parent=self.as_parent, constrain=self.constrain)
        except Exception as e:
            self.report({'ERROR'}, f"Snap Locators error: {e}")
            return {'CANCELLED'}

        message = f"Snapped {len(created)} locator(s)"
        if warnings:
            self.report({'WARNING'}, message + "\n" + "\n".join(warnings))
        else:
            self.report({'INFO'}, message)
        return {'FINISHED'}


APPLY_MODIFIERS_DESC = ("Bake the viewport modifier result into the mesh and clear the modifier stack "
                        "(viewport-disabled modifiers are dropped)")
FORCE_DESC = ("Freeze meshes even when modifiers must stay on the stack and may look different "
              "afterwards (shape keys, Geometry Nodes instances, Apply Modifiers off). "
              "Non-mesh objects are still skipped")


class BWTOOLS_FreezeGeoSettings(bpy.types.PropertyGroup):
    """Panel checkbox state for Freeze Geo, saved with the scene"""
    apply_modifiers: bpy.props.BoolProperty(name="Apply Modifiers", description=APPLY_MODIFIERS_DESC,
                                            default=True)
    force: bpy.props.BoolProperty(name="Force", description=FORCE_DESC, default=False)


class BWTOOLS_OT_freeze_geo(bpy.types.Operator):
    """Bake transforms, deltas and parent inverses of the selected meshes into their geometry. Non-mesh objects are skipped"""
    bl_idname = "bwtools.freeze_geo"
    bl_label = "Freeze Geo"
    bl_options = {'REGISTER', 'UNDO'}

    apply_modifiers: bpy.props.BoolProperty(name="Apply Modifiers", description=APPLY_MODIFIERS_DESC,
                                            default=True)
    force: bpy.props.BoolProperty(name="Force", description=FORCE_DESC, default=False)

    def execute(self, context):
        try:
            lines, has_warnings = freeze_geo(apply_modifiers=self.apply_modifiers, force=self.force)
        except Exception as e:
            self.report({'ERROR'}, f"Freeze Geo error: {e}")
            return {'CANCELLED'}

        # Full report lands in the Info editor; the popup shows it right away.
        self.report({'WARNING'} if has_warnings else {'INFO'}, "Freeze Geo:\n" + "\n".join(lines))
        if not bpy.app.background:
            def draw(menu, _context):
                for line in lines:
                    menu.layout.label(text=line, icon='ERROR' if "WARNING" in line else 'NONE')
            context.window_manager.popup_menu(draw, title="Freeze Geo", icon='FREEZE')

        return {'FINISHED'}


class BWTOOLS_OT_add_utility_pass(bpy.types.Operator):
    """Add a "Utility" view layer that overrides every material with Dirt_Override (R dirt, G speckle, B stain), appending the material from the ASSETS_Blender library if the file lacks it"""
    bl_idname = "bwtools.add_utility_pass"
    bl_label = "Add Utility Pass"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            lines = add_utility_pass(context.scene)
        except ValueError as e:
            self.report({'WARNING'}, str(e))
            return {'CANCELLED'}
        except Exception as e:
            self.report({'ERROR'}, f"Add Utility Pass error: {e}")
            return {'CANCELLED'}

        self.report({'INFO'}, "Add Utility Pass:\n" + "\n".join(lines))
        return {'FINISHED'}


class BWTOOLS_PT_panel(bpy.types.Panel):
    bl_label = "BW Tools"
    bl_idname = "BWTOOLS_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "BW Tools"

    def draw(self, context):
        layout = self.layout

        settings = context.scene.bwtools_playblast
        col = layout.column(align=True)
        col.scale_y = 1.8
        row = col.row(align=True)
        op = row.operator("bwtools.playblast", icon='RENDER_ANIMATION')
        op.play_when_done = settings.play_when_done
        row.prop(settings, "play_when_done", text="")

        layout.separator()

        col2 = layout.column(align=True)
        col2.scale_y = 1.5

        # Buttons plus their option checkboxes; hover a checkbox for its tooltip.
        settings = context.scene.bwtools_match_transforms
        row = col2.row(align=True)
        op = row.operator("bwtools.match_transforms", icon='CON_TRANSLIKE')
        op.all_keyframes = settings.all_keyframes
        row.prop(settings, "all_keyframes", text="")

        settings = context.scene.bwtools_snap_locators
        row = col2.row(align=True)
        op = row.operator("bwtools.snap_locators", icon='EMPTY_AXIS')
        op.as_parent = settings.as_parent
        op.constrain = settings.constrain
        row.prop(settings, "as_parent", text="")
        row.prop(settings, "constrain", text="")

        settings = context.scene.bwtools_freeze_geo
        row = col2.row(align=True)
        op = row.operator("bwtools.freeze_geo", icon='FREEZE')
        op.apply_modifiers = settings.apply_modifiers
        op.force = settings.force
        row.prop(settings, "apply_modifiers", text="")
        row.prop(settings, "force", text="")

        col2.operator("bwtools.add_utility_pass", icon='RENDERLAYERS')


OVERWRITE_DESC = "Replace links already going into the BSDF's inputs instead of skipping them"


class BWTOOLS_ConnectTexturesSettings(bpy.types.PropertyGroup):
    """Panel checkbox state for Connect Textures, saved with the scene"""
    overwrite: bpy.props.BoolProperty(name="Overwrite", description=OVERWRITE_DESC, default=False)


class BWTOOLS_OT_connect_textures(bpy.types.Operator):
    """Connect the selected Image Texture nodes to the selected BSDF, matching map types by image name. Textures with no recognised map name are skipped"""
    bl_idname = "bwtools.connect_textures"
    bl_label = "Connect Textures"
    bl_options = {'REGISTER', 'UNDO'}

    # No update callback: the panel sets this from draw() on every redraw (see CLAUDE.md).
    overwrite: bpy.props.BoolProperty(name="Overwrite", description=OVERWRITE_DESC, default=False)

    @classmethod
    def poll(cls, context):
        sd = context.space_data
        return (sd is not None and sd.type == 'NODE_EDITOR'
                and sd.tree_type == 'ShaderNodeTree' and sd.edit_tree is not None)

    def execute(self, context):
        try:
            lines, connected = connect_textures(context.space_data.edit_tree, overwrite=self.overwrite)
        except ValueError as e:
            self.report({'WARNING'}, str(e))
            return {'CANCELLED'}
        except Exception as e:
            self.report({'ERROR'}, f"Connect Textures error: {e}")
            return {'CANCELLED'}

        self.report({'INFO'} if connected else {'WARNING'}, "\n".join(lines))
        if not bpy.app.background:
            def draw(menu, _context):
                for line in lines:
                    menu.layout.label(text=line, icon='CHECKMARK' if "connected:" in line else 'NONE')
            context.window_manager.popup_menu(draw, title="Connect Textures", icon='NODE_TEXTURE')
        return {'FINISHED'}


class BWTOOLS_OT_project_plate(bpy.types.Operator):
    """Give the selected mesh objects an emissive material that shows the active camera's background plate through the camera's view (camera projection)"""
    bl_idname = "bwtools.project_plate"
    bl_label = "Project Plate"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            lines = project_plate(context.scene, context.selected_objects)
        except ValueError as e:
            self.report({'WARNING'}, str(e))
            return {'CANCELLED'}
        except Exception as e:
            self.report({'ERROR'}, f"Project Plate error: {e}")
            return {'CANCELLED'}
        self.report({'INFO'}, "\n".join(lines))
        return {'FINISHED'}


class BWTOOLS_PT_shader_panel(bpy.types.Panel):
    bl_label = "BW Tools"
    bl_idname = "BWTOOLS_PT_shader_panel"
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "BW Tools"

    @classmethod
    def poll(cls, context):
        return context.space_data.tree_type == 'ShaderNodeTree'

    def draw(self, context):
        settings = context.scene.bwtools_connect_textures
        col = self.layout.column(align=True)
        col.scale_y = 1.5
        row = col.row(align=True)
        op = row.operator("bwtools.connect_textures", icon='NODE_TEXTURE')
        op.overwrite = settings.overwrite
        row.prop(settings, "overwrite", text="")
        col.operator("bwtools.project_plate", icon='CAMERA_DATA')


classes = (
    BWTOOLS_PlayblastSettings,
    BWTOOLS_MatchTransformsSettings,
    BWTOOLS_FreezeGeoSettings,
    BWTOOLS_SnapLocatorsSettings,
    BWTOOLS_ConnectTexturesSettings,
    BWTOOLS_OT_playblast,
    BWTOOLS_OT_match_transforms,
    BWTOOLS_OT_snap_locators,
    BWTOOLS_OT_freeze_geo,
    BWTOOLS_OT_add_utility_pass,
    BWTOOLS_OT_connect_textures,
    BWTOOLS_OT_project_plate,
    BWTOOLS_PT_panel,
    BWTOOLS_PT_shader_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.bwtools_playblast = bpy.props.PointerProperty(type=BWTOOLS_PlayblastSettings)
    bpy.types.Scene.bwtools_freeze_geo = bpy.props.PointerProperty(type=BWTOOLS_FreezeGeoSettings)
    bpy.types.Scene.bwtools_match_transforms = bpy.props.PointerProperty(type=BWTOOLS_MatchTransformsSettings)
    bpy.types.Scene.bwtools_snap_locators = bpy.props.PointerProperty(type=BWTOOLS_SnapLocatorsSettings)
    bpy.types.Scene.bwtools_connect_textures = bpy.props.PointerProperty(
        type=BWTOOLS_ConnectTexturesSettings)


def unregister():
    del bpy.types.Scene.bwtools_connect_textures
    del bpy.types.Scene.bwtools_snap_locators
    del bpy.types.Scene.bwtools_match_transforms
    del bpy.types.Scene.bwtools_freeze_geo
    del bpy.types.Scene.bwtools_playblast
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
