# bw-blender-tools

Personal Blender addon with small studio utilities, added to the *BW Tools* panel in the 3D viewport sidebar (`N` panel).

## Tools

- **Playblast** — renders an OpenGL viewport playblast to `Playblast/<blend_name>.mp4`, one folder up from the `.blend` file. Includes the scene's audio (AAC). Restores your original render output settings afterward. A checkbox next to the button (hover for the tooltip, saved with the scene) opens the finished movie in the default video player.
- **Match Transforms** — snaps the selected items onto the active one in world space (select the items to move, then shift-select the source last so it's active). In Object Mode it moves objects; in Pose Mode it moves bones, also across rigs (select both rigs and Ctrl+Tab into Pose Mode together). Locked channels are kept, and with auto-keying on the moved items are keyed.
  - **All Keyframes** checkbox next to the button (hover for its tooltip), saved with the scene and also editable afterwards in the *Adjust Last Operation* panel: snaps and keys the moved items on every frame the source has a keyframe (its ticks on the Timeline; for a bone, only that bone's keys), subframes included, then returns to the current frame. Location, rotation and scale are keyed whether or not auto-keying is on.
- **Snap Locators** — for each selected object, creates a plain-axes Empty named `loc_<name>` in the root Scene Collection, unparented, at the object's world location, rotation and scale (constraints and parenting included). The new locators are left selected.
  - Two checkboxes next to the button (hover for tooltips), saved with the scene and also editable afterwards in the *Adjust Last Operation* panel. Turning one on turns the other off:
    - **As Parent**: parents each selected object under its locator with an identity local transform (location, rotation, scale and deltas zeroed, no parent inverse), so it stays in place. Warns when the object has constraints or transform animation, which would move it.
    - **Constrain**: gives each locator a *Copy Transforms* constraint targeting its object, so it follows the object.
- **Freeze Geo** — bakes transforms, delta transforms and parent inverses into mesh data, **in the parent's space**: each mesh keeps its parent, gets an identity local transform, and its origin lands on its parent's origin (world origin if unparented), so what you see is what Geometry Nodes gets. Same result as unparent → freeze → reparent without inverse; works with object, bone and vertex parents. Only the **selected mesh objects** are changed; everything else (empties, cameras, lights, unselected children) is skipped. Unselected children of a frozen mesh stay in place via their parent inverse, with their own transforms and animation untouched. Linked duplicates get their own mesh copy, and negative scale is handled.
  - Two checkboxes next to the button (hover for tooltips), saved with the scene and also editable afterwards in the *Adjust Last Operation* panel:
    - **Apply Modifiers** (on by default)
    - **Force** (off by default): freeze meshes even when their modifiers would have to stay on the stack; they're kept, with a warning. Never overrides type-based skipping.
  - **Apply Modifiers**: bakes the viewport modifier result into the mesh first and clears the stack; viewport-disabled modifiers are dropped.
  - If modifiers would have to stay on the stack (mesh has shape keys, Geometry Nodes output contains instances, or Apply Modifiers is off) and freezing would change how they evaluate, the **whole object is skipped**.
  - Shows a per-object report of every operation performed, or what would have been done for skipped objects (popup, Info editor, and system console).
- **Add Utility Pass** — adds a `Utility` view layer to the current scene and sets `Dirt_Override` as its material override: red is the procedural dirt mask, green the speckle texture, blue the stain texture. If the file doesn't have the material, it's appended from `ASSETS_Blender\Materials\Utility_Pass_Materials.blend` (the nearest `ASSETS_Blender` above the open .blend, else the Meta-Insight_Global one on V:). Click it again to reuse the layer and material; it only re-applies the override. A new layer also gets the Utility passes (Combined, Z, Mist, Normal, Position, AO, Cryptomatte Object, Shadow Catcher) and 256 samples; an existing layer keeps its passes. Textures are expected in the library's `textures` folder.
- **Connect Textures** (Shader Editor sidebar, *BW Tools* tab) — select Image Texture nodes plus one BSDF (the active node if several), then click. Each image name is read word by word from the end, so the map suffix wins (`Roman_Column_4K_BaseColor` → Base Color, not "col"). Base Color (× AO through a Multiply node), Roughness (or inverted Gloss), Metallic, Normal → Normal Map (DirectX `_dx` gets green flipped), Bump/Height → Bump (chained after the normal map), Displacement → Material Output, Alpha, Emission, Transmission. Data maps are set to Non-Color. Unrecognised names, Cavity and Specular are skipped. A popup lists what was connected and skipped.
  - **Overwrite** checkbox (off by default, saved with the scene): replace links already going into the BSDF instead of skipping those inputs.

- **Project Plate** (Shader Editor sidebar, *BW Tools* tab) — select mesh objects, then click. They get an emissive `Plate_Projection` material (Window coordinates → Image Texture → Emission) that shows the active camera's background plate exactly as the camera sees it, which is a camera projection. The plate and its frame start/offset/duration come from the camera's Background Images (the first visible one), so a sequence follows the shot's frames. The material is created once and reused; assigning it replaces the active material slot of each selected mesh, and the Info editor lists what was replaced. Needs an active camera with a background image.

## Install

From the repo, copy `bw_tools/` into the newest Blender's user addons folder (replacing any old copy):

```
python install.py        # or: python install.py 5.1
```

Then restart Blender, or untick/tick "BW Tools" in Preferences. Re-run after pulling or switching versions to keep the installed copy in sync with the repo.

Or install manually:

1. Zip the `bw_tools/` folder (or point Blender at it directly).
2. In Blender: `Edit > Preferences > Add-ons > Install...`, select the zip (or the folder's `__init__.py`).
3. Enable "BW Tools".
4. Open the sidebar in the 3D viewport (`N`) and find the "BW Tools" tab.

## Versioning

Releases follow `MAJOR.MINOR.PATCH`, tagged in git as `vX.Y.Z`, and match `bl_info["version"]` in `bw_tools/__init__.py`. See [CHANGELOG.md](CHANGELOG.md).
