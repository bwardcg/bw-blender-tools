"""Connect selected Image Texture nodes to a selected BSDF, by map name.

Used by the BW Tools > Connect Textures button in the Shader Editor sidebar.
A standalone copy lives in D:\\Dev\\Blender\\scripts\\connect_textures_by_name.py.

Select the Image Texture nodes you want wired up, plus one BSDF
(Principled works best; make it the active node if several are selected).

Each texture's map type is read from its image name (falling back to the file
name, then the node label/name). The name is split into words
("Roman_Column_4K_BaseColor.jpg" -> roman, column, 4k, base, color) and checked
from the END backwards, so the map suffix wins over words like "Column" earlier
in the asset name. If no word matches a known map type, that texture is skipped.

What each map type gets:
    Base Color / Albedo / Diffuse  -> Base Color (sRGB)
    AO / Occlusion                 -> multiplied over Base Color (needs a base colour map)
    Roughness                      -> Roughness (Non-Color)
    Gloss                          -> Invert -> Roughness (only if no roughness map selected)
    Metallic / Metalness           -> Metallic
    Normal                         -> Normal Map node -> Normal (DirectX maps get the green flipped)
    Bump                           -> Bump node -> Normal (chained after the normal map if both)
    Height (with no Bump map)      -> treated as bump
    Displacement                   -> Displacement node -> Material Output Displacement
    Opacity / Alpha / Mask         -> Alpha
    Emission / Emissive            -> Emission Color
    Transmission                   -> Transmission Weight
Skipped on purpose (no clean Principled input): Cavity, Specular, Translucency,
Fuzz, and anything unrecognised.

Sockets that are already linked are left alone unless overwrite=True.
"""

import re

import bpy

BUMP_STRENGTH = 0.2
DISPLACEMENT_SCALE = 0.05
X_GAP = 220            # spacing for helper nodes the script adds

# word (or two-word phrase) -> map type. Checked from the end of the name.
KEYWORDS = {
    "basecolor": "base", "base color": "base", "albedo": "base", "diffuse": "base",
    "diff": "base", "color": "base", "colour": "base", "col": "base", "alb": "base",
    "ao": "ao", "ambientocclusion": "ao", "ambient occlusion": "ao", "occlusion": "ao", "occ": "ao",
    "roughness": "rough", "rough": "rough", "rgh": "rough",
    "gloss": "gloss", "glossiness": "gloss", "smoothness": "gloss",
    "metallic": "metal", "metalness": "metal", "metal": "metal", "mtl": "metal",
    "normal": "normal", "nrm": "normal", "nor": "normal", "nrml": "normal", "norm": "normal",
    "normalgl": "normal", "normaldx": "normal_dx",
    "bump": "bump",
    "height": "height",
    "displacement": "disp", "disp": "disp", "displace": "disp",
    "opacity": "alpha", "alpha": "alpha", "mask": "alpha", "transparency": "alpha",
    "emission": "emit", "emissive": "emit", "emit": "emit",
    "transmission": "trans",
    # recognised but deliberately not connected
    "cavity": "cavity", "specular": "skip", "spec": "skip",
    "translucency": "skip", "fuzz": "skip", "sheen": "skip",
}
CAVITY_AMOUNT = 0.5   # Multiply factor for cavity over base colour (AO already darkens crevices)
NON_COLOR = {"ao", "cavity","rough", "gloss", "metal", "normal", "normal_dx", "bump",
             "height", "disp", "alpha", "trans"}


# ---------------------------------------------------------------- naming
def _words(text):
    text = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", text)            # drop .jpg/.png/.001
    text = re.sub(r"\.\d{3}$", "", text)
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)            # BaseColor -> Base Color
    return [w for w in re.split(r"[\s_\-.]+", text.lower()) if w]


def map_type(node):
    """Return (type, matched_word) for an image texture node, or (None, None)."""
    names = []
    if node.image:
        names += [node.image.name, bpy.path.basename(node.image.filepath)]
    names += [node.label, node.name]
    for name in names:
        if not name:
            continue
        words = _words(name)
        is_dx = any(w in ("dx", "directx") for w in words)
        for i in range(len(words) - 1, -1, -1):
            # two-word phrases first ("base color", "ambient occlusion")
            if i > 0:
                pair = f"{words[i - 1]} {words[i]}"
                if pair in KEYWORDS:
                    return KEYWORDS[pair], pair
            t = KEYWORDS.get(words[i])
            if t:
                if t == "normal" and is_dx:
                    t = "normal_dx"
                return t, words[i]
    return None, None


# ---------------------------------------------------------------- wiring
def _sock(node, *names):
    for n in names:
        s = node.inputs.get(n)
        if s is not None and s.enabled:
            return s
    return None


def _set_noncolor(img):
    if img and img.colorspace_settings.name != "Non-Color":
        try:
            img.colorspace_settings.name = "Non-Color"
        except TypeError:
            pass


def _helper(nt, kind, ref, dx=1, dy=0):
    n = nt.nodes.new(kind)
    n.location = (ref.location.x + dx * X_GAP, ref.location.y + dy)
    return n


def connect(nt, textures, bsdf, report=print, overwrite=False):
    links = nt.links

    def _free(sock):
        return sock is not None and (overwrite or not sock.is_linked)

    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output),
               next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None))

    found = {}
    for tex in textures:
        t, word = map_type(tex)
        label = tex.image.name if tex.image else tex.name
        if t is None:
            report(f"  skip  {label}: no map type in name")
            continue
        if t == "skip":
            report(f"  skip  {label}: '{word}' has no Principled input")
            continue
        if t in found:
            report(f"  skip  {label}: second '{t}' map ({found[t].image.name} already used)")
            continue
        found[t] = tex
        if t in NON_COLOR:
            _set_noncolor(tex.image)

    if "height" in found and "bump" not in found:
        found["bump"] = found.pop("height")
    elif "height" in found:
        report(f"  skip  {found.pop('height').image.name}: bump map already used")

    done = []

    def wire(src, dst, what):
        if dst is None:
            report(f"  skip  {what}: BSDF has no matching input")
            return False
        if not _free(dst):
            report(f"  skip  {what}: '{dst.name}' already linked (tick Overwrite)")
            return False
        links.new(src, dst)
        done.append(what)
        return True

    # base colour (+ AO multiply)
    base_sock = _sock(bsdf, "Base Color", "Color")
    if "base" in found:
        col_out = found["base"].outputs["Color"]
        if "ao" in found:
            mix = _helper(nt, "ShaderNodeMix", found["base"], 1, -40)
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.label = "Color x AO"
            mix.inputs["Factor"].default_value = 1.0
            links.new(found["base"].outputs["Color"], mix.inputs["A"])
            links.new(found["ao"].outputs["Color"], mix.inputs["B"])
            col_out = mix.outputs["Result"]
            done.append("AO (multiplied)")
        if "cavity" in found:
            cav = _helper(nt, "ShaderNodeMix", found["base"], 2, -40)
            cav.data_type = "RGBA"
            cav.blend_type = "MULTIPLY"
            cav.label = "x Cavity"
            cav.inputs["Factor"].default_value = CAVITY_AMOUNT
            links.new(col_out, cav.inputs["A"])
            links.new(found["cavity"].outputs["Color"], cav.inputs["B"])
            col_out = cav.outputs["Result"]
            done.append(f"Cavity (multiplied {CAVITY_AMOUNT})")
        wire(col_out, base_sock, "Base Color")
    else:
        for k in ("ao", "cavity"):
            if k in found:
                report(f"  skip  {found[k].image.name}: {k} needs a base colour map selected too")

    # roughness / gloss
    if "rough" in found:
        wire(found["rough"].outputs["Color"], _sock(bsdf, "Roughness"), "Roughness")
        if "gloss" in found:
            report(f"  skip  {found['gloss'].image.name}: roughness map used instead of gloss")
    elif "gloss" in found:
        inv = _helper(nt, "ShaderNodeInvert", found["gloss"])
        inv.label = "Gloss -> Roughness"
        links.new(found["gloss"].outputs["Color"], inv.inputs["Color"])
        wire(inv.outputs["Color"], _sock(bsdf, "Roughness"), "Roughness (inverted gloss)")

    if "metal" in found:
        wire(found["metal"].outputs["Color"], _sock(bsdf, "Metallic"), "Metallic")
    if "alpha" in found:
        wire(found["alpha"].outputs["Color"], _sock(bsdf, "Alpha"), "Alpha")
    if "emit" in found:
        wire(found["emit"].outputs["Color"], _sock(bsdf, "Emission Color", "Emission"), "Emission")
    if "trans" in found:
        wire(found["trans"].outputs["Color"], _sock(bsdf, "Transmission Weight", "Transmission"),
             "Transmission")

    # normal -> bump chain
    normal_out = None
    nkey = "normal_dx" if "normal_dx" in found else ("normal" if "normal" in found else None)
    if nkey:
        tex = found[nkey]
        src = tex.outputs["Color"]
        if nkey == "normal_dx":       # flip green for DirectX maps
            sep = _helper(nt, "ShaderNodeSeparateColor", tex)
            inv = _helper(nt, "ShaderNodeMath", sep, 1)
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            comb = _helper(nt, "ShaderNodeCombineColor", inv, 1)
            links.new(src, sep.inputs[0])
            links.new(sep.outputs[0], comb.inputs[0])
            links.new(sep.outputs[1], inv.inputs[1])
            links.new(inv.outputs[0], comb.inputs[1])
            links.new(sep.outputs[2], comb.inputs[2])
            src = comb.outputs[0]
        nm = _helper(nt, "ShaderNodeNormalMap", tex, 1 if nkey == "normal" else 4)
        links.new(src, nm.inputs["Color"])
        normal_out = nm.outputs["Normal"]
    if "bump" in found:
        bump = _helper(nt, "ShaderNodeBump", found["bump"], 2)
        bump.inputs["Strength"].default_value = BUMP_STRENGTH
        links.new(found["bump"].outputs["Color"], bump.inputs["Height"])
        if normal_out:
            links.new(normal_out, bump.inputs["Normal"])
            done.append("Normal map -> Bump")
        normal_out = bump.outputs["Normal"]
    if normal_out:
        wire(normal_out, _sock(bsdf, "Normal"),
             "Normal" + (" (DirectX, green flipped)" if nkey == "normal_dx" else ""))

    # displacement -> material output
    if "disp" in found:
        if out is None:
            report("  skip  displacement: no Material Output node")
        else:
            d = _helper(nt, "ShaderNodeDisplacement", found["disp"], 2)
            d.inputs["Scale"].default_value = DISPLACEMENT_SCALE
            links.new(found["disp"].outputs["Color"], d.inputs["Height"])
            wire(d.outputs["Displacement"], out.inputs["Displacement"], "Displacement")

    report("  connected: " + (", ".join(done) if done else "nothing"))
    return done


# ---------------------------------------------------------------- context
def _find_tree(context):
    sd = getattr(context, "space_data", None)
    if sd and sd.type == "NODE_EDITOR" and sd.edit_tree:
        return sd.edit_tree
    for area in context.screen.areas if context.screen else []:
        if area.type == "NODE_EDITOR":
            sp = area.spaces.active
            if sp.tree_type == "ShaderNodeTree" and sp.edit_tree:
                return sp.edit_tree
    ob = context.active_object
    if ob and ob.active_material and ob.active_material.node_tree:
        return ob.active_material.node_tree
    return None


def connect_textures(nt=None, overwrite=False):
    """Wire the selected textures in `nt` to its selected BSDF.

    Returns (lines, connected): the report lines, and the list of what got connected.
    Raises ValueError when the selection is unusable.
    """
    nt = nt or _find_tree(bpy.context)
    if nt is None:
        raise ValueError("No shader node tree found (open a Shader Editor or select an object)")
    sel = [n for n in nt.nodes if n.select]
    textures = [n for n in sel if n.type == "TEX_IMAGE"]
    bsdfs = [n for n in sel if n.type.startswith("BSDF") or n.type == "SUBSURFACE_SCATTERING"]
    active = nt.nodes.active
    bsdf = active if active in bsdfs else (bsdfs[0] if len(bsdfs) == 1 else None)
    if not textures:
        raise ValueError("Select some Image Texture nodes")
    if bsdf is None:
        raise ValueError("Select one BSDF (make it the active node if several are selected)")
    lines = [f"Connecting {len(textures)} textures to '{bsdf.name}':"]
    connected = connect(nt, textures, bsdf, lines.append, overwrite=overwrite)
    return lines, connected
