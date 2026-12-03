# Changelog

## [1.5.1] - 2026-12-03

### Added
- **Match Transforms: All Keyframes** checkbox beside the button (saved with the scene): snaps and keys the moved objects or bones on every frame the source object or bone has a keyframe, then returns to the current frame.

## [1.5.0] - 2026-12-03

### Changed
- **Match Transforms** now matches world position, rotation and scale instead of copying raw channel values, so it works between objects with different parents (including bone-parented objects) and different rotation modes.

### Added
- **Match Transforms in Pose Mode**: snaps the selected bones onto the active bone, also across rigs when both are in Pose Mode together (Ctrl+Tab). Parents are solved before children; locked channels are kept; with auto-keying on, the moved items are keyed.

### Fixed
- **Match Transforms** errors (nothing selected, wrong mode) now show in Blender's status bar instead of only the system console.

## [1.4.0] - 2026-12-01

### Added
- **Project Plate** (Shader Editor > Sidebar > BW Tools): gives the selected mesh objects an emissive `Plate_Projection` material that shows the active camera's background plate through the camera's own view (Window coordinates > Image Texture > Emission). Reads the plate and its frame start/offset/duration from the camera's Background Images, so a sequence stays in step with the shot. The material is created on the first click and reused after; it replaces the active material slot of each selected mesh (or fills an empty one); the Info editor lists what was replaced.

## [1.3.1] - 2026-12-01

### Fixed
- **Add Utility Pass**: a newly created `Utility` layer now has its passes turned on (copied from the approved layer in BACH0006-Lambo): Combined, Z, Mist, Normal, Position, Ambient Occlusion, Cryptomatte Object (depth 6, accurate) and Shadow Catcher, with 256 samples. An existing `Utility` layer keeps its passes; only the override is re-applied.

## [1.3.0] - 2026-12-01

### Added
- **Add Utility Pass** (3D Viewport > Sidebar > BW Tools): adds a `Utility` view layer to the scene with `Dirt_Override` as its material override (red: dirt mask, green: speckle texture, blue: stain texture). Appends `Dirt_Override` from `ASSETS_Blender\Materials\Utility_Pass_Materials.blend` when the file doesn't have it (nearest `ASSETS_Blender` above the open .blend, else the Meta-Insight_Global one on V:). Running it again reuses the layer and material and re-applies the override. Passes are left at the defaults.

## [1.2.0] - 2026-11-20

### Added
- **Connect Textures** (Shader Editor > Sidebar > BW Tools): wires the selected Image Texture nodes to the selected BSDF by reading the map type from each image name (Base Color, AO, Roughness, Gloss, Metallic, Normal incl. DirectX, Bump/Height, Displacement, Alpha, Emission, Transmission). Unrecognised maps, Cavity and Specular are skipped; data maps are set to Non-Color; a popup lists what was connected and skipped.
- **Connect Textures: Overwrite** checkbox beside the button (saved with the scene): replace links already going into the BSDF instead of skipping them.

## [1.1.0] - 2026-10-29

### Added
- **Snap Locators**: creates a world-space `loc_<name>` Empty in the Scene Collection for each selected object.
- **Snap Locators: As Parent** and **Constrain** options (mutually exclusive checkboxes beside the button, saved with the scene): parent each object under its locator with zeroed TRS, or Copy Transforms-constrain each locator to its object.

- **Playblast: Play When Done** checkbox beside the button (saved with the scene): opens the finished movie in the default video player.

### Fixed
- Playblast now includes the scene's audio (AAC, 192 kbps stereo) and restores the original audio settings afterward.
- Re-enabling the addon or Reload Scripts now reloads the tool modules too, instead of keeping their old code (e.g. `snap_locators() got an unexpected keyword argument`).

## [1.0.2] - 2026-09-23

### Added
- **Freeze Geo: Apply Modifiers** option (default on) bakes the viewport modifier result before freezing. Skips meshes with shape keys and Geometry Nodes output containing instances.
- **Freeze Geo: verbose report** listing each object's operations (transforms/deltas/parent inverse removed, unparenting) and its mesh data's operations (modifiers applied/dropped, transform baked, normals flipped, single-user copy), shown as a popup and in the Info editor.
- Meshes whose modifiers would stay on the stack and evaluate differently after freezing are skipped entirely, with the would-be operations listed in the report.
- **Freeze Geo: Force** option overrides the modifier-based skip (never the type-based one); kept modifiers are reported with a warning.
- **Apply Modifiers** and **Force** checkboxes beside the Freeze Geo button, with tooltips; their state is saved with the scene.

### Changed
- **Freeze Geo freezes in the parent's space** instead of unparenting: meshes keep their parent (object, bone or vertex), get an identity local transform, and their origin moves to the parent's origin.
- **Freeze Geo only operates on the selected mesh objects.** Group empties and other non-mesh objects are skipped, and descendants are no longer collected.
- Unselected children of a frozen mesh keep their placement through their parent inverse instead of a recomputed local transform, so their own transforms and animation are untouched.

## [1.0.1] - 2026-09-23

### Added
- **Freeze Geo**: bakes object transforms, deltas and parent inverses into mesh data so meshes sit at identity (Maya-style Freeze Transformations for Geometry Nodes workflows).
- `install.py`: copies `bw_tools/` into Blender's user addons folder.

## [1.0.0] - 2026-09-23

### Added
- Initial release: **Playblast** and **Match Transforms** in the *BW Tools* sidebar panel.
