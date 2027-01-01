"""Lets a Blender scene look and move as if made by hand: claymation with finger marks, flat cartoon colours with an outline, stop-motion on twos.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, handmade as hm           # KIT = folder of this kit

    body.data.materials.append(hm.clay("Blue", (.05, .2, .6), size=.10))         size = how large the thing is, in metres
    hm.lumps(body, .10, seed=3)                                                  no outline of clay is perfect
    hm.twos([body, head, arm, camera], every=2)                                  12 poses a second in a film of 24; nothing glides
    hm.boil([body, head], size=.10, every=2, last=240, seed=5)                   the hands that touched it between two pictures
    hm.squash(body, .85)                                                         flatter and wider, the same amount of clay

    body.data.materials.append(hm.toon("Skin", (.8, .45, .3), shade=.55))        two flat tones, a hard border
    hm.outline(body, .003)                                                       a dark line of 3 mm round it, from every side

Colours are linear light, 0 to 1. Everything works in Cycles, on the processor too.

What makes it look made by hand, in this order: HELD poses, then marks that are as large as a real finger beside the thing, then light
of one lamp close to a small table (`real_light`, lens 50 mm, things 5 to 10 cm high), colours that are not overexposed. Keep `boil`
on while a pose is held, off for the table and the walls. Blinking: two pictures. Shadow and highlight of `toon` come from the lamps:
take ONE sun or area lamp and little light from around, otherwise the border of the tones is lost.
twos() and boil() leave the animation itself untouched: hm.smooth(objects) takes both away.
"""

# Numbers for clay, for poses on twos and for the trembling of held poses: after blender-claymation-skill by angrypenguinpng (MIT) and
# claymation by fournarin (MIT). Own code.

# kit: runs=module card=no test=test_handmade from=blender-claymation-skill,claymation

import math
import random

import bpy

MARK = "handmade"


def _new(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    out = t.nodes.new("ShaderNodeOutputMaterial")
    return m, t, out


def clay(name, color, size=.1, marks=.5, rough=.6):
    """plasticine: kneaded colour, soft light in it, prints of fingers about 9 mm wide. marks: 0 none, 1 rough work"""
    m, t, out = _new(name)
    N, L = t.nodes.new, t.links.new
    p = N("ShaderNodeBsdfPrincipled")
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = .35
    p.inputs["Subsurface Weight"].default_value = .08
    p.inputs["Subsurface Scale"].default_value = .004
    at = N("ShaderNodeTexCoord")
    knead = N("ShaderNodeTexNoise")
    knead.inputs["Scale"].default_value = 3 / size
    knead.inputs["Detail"].default_value = 2
    mix = N("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (*[c * .88 for c in color], 1)
    mix.inputs["B"].default_value = (*[min(1, c * 1.1) for c in color], 1)
    L(at.outputs["Object"], knead.inputs["Vector"])
    L(knead.outputs["Fac"], mix.inputs["Factor"])
    L(mix.outputs["Result"], p.inputs["Base Color"])
    # dents of the fingertips, with fine ridges of the skin in them
    tips = N("ShaderNodeTexVoronoi")                                # the plain kind: its smooth kind is ten times slower
    tips.inputs["Scale"].default_value = 1 / .014
    L(at.outputs["Object"], tips.inputs["Vector"])
    ridge = N("ShaderNodeTexWave")
    ridge.wave_type = "RINGS"
    ridge.inputs["Scale"].default_value = 1 / .0014          # lines of the skin: half a millimetre apart
    ridge.inputs["Distortion"].default_value = 14
    ridge.inputs["Detail"].default_value = 0
    ridge.inputs["Detail Scale"].default_value = .3
    L(at.outputs["Object"], ridge.inputs["Vector"])
    both = N("ShaderNodeMath")                                      # one relief out of both: every bump node costs three looks
    both.operation = "MULTIPLY_ADD"
    both.inputs[1].default_value = .035
    L(ridge.outputs["Fac"], both.inputs[0])
    L(tips.outputs["Distance"], both.inputs[2])
    dent = N("ShaderNodeBump")
    dent.inputs["Strength"].default_value = min(1, 1.1 * marks)
    dent.inputs["Distance"].default_value = .004
    L(both.outputs[0], dent.inputs["Height"])
    L(dent.outputs["Normal"], p.inputs["Normal"])
    L(p.outputs["BSDF"], out.inputs["Surface"])
    return m


def lumps(obj, size, amount=.02, seed=1):
    """an outline made by hand: soft dents of about 2 % of the size"""
    t = bpy.data.textures.new("%s lumps" % obj.name, "CLOUDS")
    t.noise_scale = size * .3
    t.noise_depth = 1
    e = bpy.data.objects.new("%s lumps at" % obj.name, None)
    bpy.context.scene.collection.objects.link(e)
    random.seed(seed)
    e.location = [random.uniform(-50, 50) * size for _ in range(3)]
    e.hide_render = True
    d = obj.modifiers.new("lumps", "DISPLACE")
    d.texture, d.texture_coords, d.texture_coords_object = t, "OBJECT", e
    d.strength, d.mid_level = 2 * amount * size, .5
    return d


def toon(name, color, shade=.55, border=.8, soft=.02):
    """two flat tones. shade: how bright the dark one is; border: where it lies, 0 to 1 (.8 = most of the lit side); soft: width of the edge.
    A sun of strength 3.14 gives exactly `color` in the light"""
    m, t, out = _new(name)
    N, L = t.nodes.new, t.links.new
    b = N("ShaderNodeBsdfToon")
    b.component = "DIFFUSE"
    even = 2 * (1 - math.cos(min(1, border + soft) * math.pi / 2))   # Blender makes a narrow light patch brighter: taken out again
    b.inputs["Color"].default_value = (*[c * (1 - shade) * even for c in color], 1)
    b.inputs["Size"].default_value = border
    b.inputs["Smooth"].default_value = soft
    e = N("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*[c * shade for c in color], 1)
    a = N("ShaderNodeAddShader")
    L(b.outputs["BSDF"], a.inputs[0])
    L(e.outputs["Emission"], a.inputs[1])
    L(a.outputs["Shader"], out.inputs["Surface"])
    return m


def outline(obj, width, color=(.01, .01, .015)):
    """a dark skin turned inside out round the thing: seen only where it looks out from behind it. width in metres"""
    name = "outline %.3f %.3f %.3f" % color
    m = bpy.data.materials.get(name)
    if not m:
        m, t, out = _new(name)
        N, L = t.nodes.new, t.links.new
        e, glass, mix, g, ray, both = (N(q) for q in ("ShaderNodeEmission", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeNewGeometry",
                "ShaderNodeLightPath", "ShaderNodeMath"))
        e.inputs["Color"].default_value = (*color, 1)
        both.operation, both.use_clamp = "SUBTRACT", True           # seen by the camera only, and only its far side: no shadow, no reflection
        L(ray.outputs["Is Camera Ray"], both.inputs[0])
        L(g.outputs["Backfacing"], both.inputs[1])
        L(both.outputs[0], mix.inputs["Fac"])
        L(glass.outputs[0], mix.inputs[1])
        L(e.outputs[0], mix.inputs[2])
        L(mix.outputs[0], out.inputs["Surface"])
    if not obj.data.materials:
        obj.data.materials.append(None)
    obj.data.materials.append(m)
    s = obj.modifiers.new("outline", "SOLIDIFY")
    s.thickness, s.offset = width, 1
    s.use_rim = False
    s.use_flip_normals = True                                       # the new skin looks inwards
    s.material_offset = len(obj.data.materials) - 1
    return s


def _curves(obj):
    for who in (obj, getattr(obj, "data", None), getattr(getattr(obj, "data", None), "shape_keys", None)):
        a = getattr(who, "animation_data", None)
        if a and a.action:
            yield from a.action.fcurves


def twos(objects, every=2, first=1):
    """poses are held for `every` pictures, on all keys these objects have NOW (also their data and shape keys)"""
    n = 0
    for o in objects:
        for f in _curves(o):
            if f.data_path.startswith("delta_"):
                continue
            for q in [q for q in f.modifiers if q.type == "STEPPED"]:
                f.modifiers.remove(q)
            s = f.modifiers.new("STEPPED")
            s.frame_step, s.frame_offset = every, first
            n += 1
    return n


def boil(objects, size, every=2, first=1, last=250, seed=1, way=.002, turn=.25):
    """a little shift (way x size) and turn (degrees) at every new pose; loops when last - first + 1 is a multiple of every"""
    for k, o in enumerate(objects):
        r = random.Random(seed * 1000 + k)
        for f in range(first, last + 1, every):
            o.delta_location = [r.gauss(0, .5) * way * size for _ in range(3)]
            o.delta_rotation_euler = [r.gauss(0, .5) * math.radians(turn) for _ in range(3)]
            o.keyframe_insert("delta_location", frame=f, group=MARK)
            o.keyframe_insert("delta_rotation_euler", frame=f, group=MARK)
        for c in o.animation_data.action.fcurves:
            if c.data_path.startswith("delta_"):
                for q in c.keyframe_points:
                    q.interpolation = "CONSTANT"


def squash(obj, s):
    """s below 1: flatter and wider, above 1: longer and thinner; the amount stays. The origin has to lie at the feet"""
    w = 1 / math.sqrt(s)
    obj.scale = (w, w, s)


def smooth(objects):
    """takes twos and boil away again"""
    for o in objects:
        for f in list(_curves(o)):
            if f.data_path.startswith("delta_"):
                o.animation_data.action.fcurves.remove(f)
                continue
            for q in [q for q in f.modifiers if q.type == "STEPPED"]:
                f.modifiers.remove(q)
        o.delta_location = o.delta_rotation_euler = (0, 0, 0)
