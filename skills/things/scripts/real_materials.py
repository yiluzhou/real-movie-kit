"""Measured materials for Blender, 122 metals, glasses, wines and other liquids, foods, stones, skins, plastics.

Colour, gloss, refraction, light that goes in and comes out again, colour that grows with the thickness of the glass: all
numbers come from the free database physicallybased.info (CC0), nothing is guessed. Good as the base under photographed
surfaces, dust and wear (skill places: dirt, stains), and for everything that has no photo: metal, glass, drinks, wax.

    python kit.py run real_materials                       the list, by group
    python kit.py run real_materials wine glass skin       only what fits these words, with all values

In a Blender script:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, real_materials as rm
    m = rm.make("Brass", rough=.25)                        # a new material; rough= because real metal is never a mirror
    rm.apply(material, "Rust")                             # the values into an existing material (its first Principled BSDF)
    rm.make("Wine (Red)"); rm.make("Glass (Soda-lime)")    # the colour grows with the real thickness: model in metres

    rm.drink("Tea", (.60, .24, .05), through_cm=6)         # not in the table: the colour a photo shows through so much of it
    rm.sun_through(material)                               # glass and drink no longer throw a black shadow (processor only)

What to know:
  - Roughness 0 in the table means "the pure substance, polished". In a film give rough= and let it vary by .1 to .2.
  - Glass and liquids get a volume: the object must be closed, in true size, with normals outwards. Where a drink touches
    the glass let the drink reach .2 mm into the glass, otherwise one sees a film of air.
  - Blender's Principled BSDF has no dispersion: for rainbows use LuxCore (skill light, example luxcore_prism).
"""

# kit: runs=python card=no test=test_real_materials from=physicallybased

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

with open(moviekit.skill("things", "data", "materials.json"), encoding="utf-8") as _f:
    ITEMS = {m["name"]: m for m in json.load(_f)["items"]}


def find(*words):
    """names in which every word occurs (name, group or kind)"""
    w = [q.lower() for q in words]
    return [n for n, m in ITEMS.items() if all(q in (n + " " + m["group"] + " " + m["kind"]).lower() for q in w)]


def get(name):
    """the values of one substance; a part of the name is enough if it fits only one"""
    if name in ITEMS:
        return ITEMS[name]
    near = find(name)
    if len(near) == 1:
        return ITEMS[near[0]]
    raise KeyError("no substance called %r%s" % (name, "; perhaps: " + ", ".join(near[:8]) if near else ""))


def _put(node, name, value):
    """sets an input if this version of Blender has it"""
    s = node.inputs.get(name)
    if s is None:
        return False
    if hasattr(s.default_value, "__len__"):
        s.default_value = [*value, 1][:len(s.default_value)] if len(value) < len(s.default_value) else value
    else:
        s.default_value = value
    return True


def apply(material, name, rough=None, volume=True):
    """puts the measured values into a material. volume=False: thin glass (a pane without thickness), colour on the surface"""
    import bpy

    m = get(name)
    material.use_nodes = True
    N, L = material.node_tree.nodes, material.node_tree.links
    b = next((n for n in N if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        b = N.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in N if n.type == "OUTPUT_MATERIAL"), None) or N.new("ShaderNodeOutputMaterial")
        L.new(b.outputs[0], out.inputs["Surface"])
    out = next(n for n in N if n.type == "OUTPUT_MATERIAL")
    deep = volume and m.get("glass") and "absorb_cm" in m
    _put(b, "Base Color", (1, 1, 1) if deep else [min(1.0, c) for c in m["color"]])          # never more light back than came in
    _put(b, "Metallic", float(m["metal"]))
    _put(b, "Roughness", float(m["rough"] if rough is None else rough))
    _put(b, "IOR", float(m.get("ior", 1.5)))
    _put(b, "Specular Tint", m.get("edge", (1, 1, 1)))
    _put(b, "Diffuse Roughness", float(m.get("diffuse_rough", 0)))
    _put(b, "Transmission Weight", float(m.get("glass", 0)))
    _put(b, "Coat Weight", 1.0 if "coat_ior" in m else 0.0)
    if "coat_ior" in m:
        _put(b, "Coat IOR", m["coat_ior"])
    _put(b, "Thin Film Thickness", float(m.get("film_nm", 0)))
    if "film_ior" in m:
        _put(b, "Thin Film IOR", m["film_ior"])
    sss = m.get("sss_cm") if not m.get("glass") else None
    _put(b, "Subsurface Weight", 1.0 if sss else 0.0)
    if sss:
        _put(b, "Subsurface Radius", [max(r, 1e-4) for r in sss])
        _put(b, "Subsurface Scale", .01)                                                      # the radii are centimetres, the scene is metres
    for n in [n for n in N if n.get("real_materials")]:
        N.remove(n)
    if deep:
        last = None
        for kind, values in (("ShaderNodeVolumeAbsorption", m["absorb_cm"]), ("ShaderNodeVolumeScatter", m["scatter_cm"])):
            per_metre = [100 * max(0.0, v) for v in values]
            top = max(per_metre)
            if top <= 0:
                continue
            v = N.new(kind)
            v["real_materials"] = True
            v.inputs["Density"].default_value = top
            share = [q / top for q in per_metre]
            v.inputs["Color"].default_value = (*([1 - q for q in share] if "Absorption" in kind else share), 1)
            if "Anisotropy" in v.inputs:
                v.inputs["Anisotropy"].default_value = min(.98, m.get("forward", 0))
            if last is None:
                last = v
            else:
                a = N.new("ShaderNodeAddShader")
                a["real_materials"] = True
                L.new(last.outputs[0], a.inputs[0])
                L.new(v.outputs[0], a.inputs[1])
                last = a
        if last is not None:
            L.new(last.outputs[0], out.inputs["Volume"])
    material["real_material"] = m["name"]
    return material


def make(name, rough=None, volume=True, as_name=None):
    """a new material with the measured values"""
    import bpy

    return apply(bpy.data.materials.new(as_name or get(name)["name"]), name, rough, volume)


def drink(name, seen, through_cm, rough=0.0):
    """water that has this colour (0..1, linear) when one looks through `through_cm` of it: tea, coffee, juice, medicine.
    Lambert and Beer: what one centimetre takes away is the logarithm of the colour, divided by the way"""
    import bpy, math

    m = make("Water", rough, as_name=name)
    t = m.node_tree
    for n in [n for n in t.nodes if n.get("real_materials")]:
        t.nodes.remove(n)
    a = [-math.log(min(.999, max(1e-4, c))) / through_cm * 100 for c in seen]                # per metre
    v = t.nodes.new("ShaderNodeVolumeAbsorption")
    v["real_materials"] = True
    v.inputs["Density"].default_value = max(a)
    v.inputs["Color"].default_value = (*[1 - q / max(a) for q in a], 1)
    t.links.new(v.outputs[0], next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL").inputs["Volume"])
    m["real_material"] = name
    return m


def sun_through(material, share=.92):
    """Lets sun and lamps shine through glass and drinks: Cycles does not find the bent paths and throws a shadow as if the glass
    were solid. share: what one surface lets pass; the colour inside still colours the light. Cheap and without bright patterns;
    those come from `caustics` (skill light, NVIDIA card)."""
    t = material.node_tree
    o = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    was = o.inputs["Surface"].links[0].from_socket
    if was.node.get("sun_through"):
        return material
    mix, way, clear = t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeLightPath"), t.nodes.new("ShaderNodeBsdfTransparent")
    mix["sun_through"] = True
    clear.inputs[0].default_value = (share, share, share, 1)
    t.links.new(way.outputs["Is Shadow Ray"], mix.inputs[0])
    t.links.new(was, mix.inputs[1])
    t.links.new(clear.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], o.inputs["Surface"])
    return material


def _main(words):
    hits = find(*words) if words else list(ITEMS)
    if not words:
        groups = {}
        for n in hits:
            groups.setdefault(ITEMS[n]["kind"], []).append(n)
        for g in sorted(groups):
            print("%-10s %s" % (g, ", ".join(groups[g])))
        print("\n%d substances. Values: python kit.py run real_materials WORD" % len(hits))
        return
    hits = hits or sorted({n for w in words for n in find(w)})
    for n in hits:
        m = ITEMS[n]
        print("%s\n   %s" % (n, "  ".join("%s=%s" % (k, v) for k, v in m.items() if k not in ("name", "group", "kind"))))
    if not hits:
        print("nothing fits")


if __name__ == "__main__":
    _main([a for a in sys.argv[1:] if a != "--"])
