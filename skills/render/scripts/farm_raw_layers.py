"""Leaves the noise in the pictures of any drawing program in Blender and saves all that cleaning them later needs.

For graphics cards that cannot clean noise themselves (Blender's OpenImageDenoise needs compute capability 7.0, a card
of 2017 or newer: not the GTX 10 series). On such a computer the processor cleans, 25 to 80 s for each 4K picture, and
the card waits for it. With this script the card goes on at once, and farm_clean.py cleans later, on a card that can, in
1 to 2 s. Measured with two GTX 1080 Ti and a 4-core processor: 115 s for a 4K picture with cleaning, 23 to 47 s
without.

    blender -b SCENE.blend -P farm_raw_layers.py -P render_film.py -- JOB.json         farm_share.py does it by itself
    blender -b SCENE.blend -P farm_raw_layers.py -P your_own_loop.py                   any loop that saves PNG or EXR

Beside every picture NAME.png (noisy, good for a look only) it writes
    raw_NAME_*.exr    colour without loss, surface colour (albedo) and direction (normal) in steps of 1/1024, 16 bit;
                      for pure light also distance and the other layers of the scene
    raw_NAME.json     how this scene wants to be cleaned and shown: prefilter, quality, view transform, look, exposure.
                      It is written last: when it is there, the raw layers are complete
together about 60 MB in 4K. With albedo and normal in 32 bit it was 125 to 160 MB; the finished picture is the same (no
block of 32 pixels differs by more than 0.06 of 255), and a network carries twice as many.

Not possible: scenes that finish their pictures with compositor nodes of their own, several view layers, a see-through
background, view curves. It says so and ends before the first picture.
"""


# kit: runs=blender card=no test=test_farm_clean

import json
import os

import bpy
from bpy.app.handlers import persistent


def stem(path):
    """0012 out of .../0012_part.png"""
    n = os.path.splitext(os.path.basename(bpy.path.abspath(path)))[0]
    return n[:-5] if n.endswith("_part") else n


def unfit(s):
    """why this scene cannot be cleaned afterwards, or ''"""
    if s.use_nodes and "raw_layers" not in s.node_tree.nodes and any(n.type not in ("R_LAYERS", "COMPOSITE",
            "VIEWER") for n in s.node_tree.nodes):
        return "it finishes its pictures with compositor nodes of its own"
    if sum(v.use for v in s.view_layers) != 1:
        return "it has several view layers"
    if s.render.film_transparent or s.view_settings.use_curve_mapping:
        return "it has a see-through background or view curves"
    return ""


@persistent
def prepare(s, d=None):
    """before every picture: no cleaning, but everything kept for it. A loop may set cleaning and file format after the first
    change of the picture number, so both are looked at every time"""
    c, i, v = s.cycles, s.render.image_settings, next(q for q in s.view_layers if q.use)
    how = json.loads(s.get("raw_how") or '{"denoise": false}')
    there = s.use_nodes and "raw_layers" in s.node_tree.nodes
    if not there:
        why = unfit(s)
        if why:
            print("RAW this scene has to be cleaned where it is drawn: " + why, flush=True)
            os._exit(8)
    if c.use_denoising:
        how.update(denoise=True, prefilter=c.denoising_prefilter, quality=c.denoising_quality,
            passes=c.denoising_input_passes)
        c.use_denoising = False
    light = i.file_format.startswith("OPEN_EXR")
    if light and i.file_format != "OPEN_EXR":
        i.file_format, i.color_mode = "OPEN_EXR", "RGB"  # all other layers go into the raw file
    there = there and how.get("kind") == ("exr" if light else "png")
    how.update(kind="exr" if light else "png", layer=v.name)
    s["raw_how"] = json.dumps(how)
    v.cycles.denoising_store_passes = True
    if there:
        return
    bpy.context.view_layer.update()
    s.use_nodes = True
    t = s.node_tree
    t.nodes.clear()
    r = t.nodes.new("CompositorNodeRLayers")
    t.links.new(r.outputs["Image"], t.nodes.new("CompositorNodeComposite").inputs[0])
    s.render.use_compositing, s.render.use_sequencer = True, False
    out = t.nodes.new("CompositorNodeOutputFile")
    out.name = "raw_layers"
    f = out.format
    f.file_format, f.color_mode, f.color_depth, f.exr_codec = "OPEN_EXR_MULTILAYER", "RGB", "16", "ZIP"
    out.layer_slots.clear()

    def keep(name, socket):
        out.layer_slots.new(name)
        t.links.new(socket, out.inputs[name])

    keep("Color", r.outputs["Image"])
    for k in ("Albedo", "Normal"):
        # as a colour and in steps: as a vector Blender saves it in 32 bit, and the noise in its last digits cannot be
        # packed
        steps = t.nodes.new("CompositorNodePosterize")
        steps.inputs["Steps"].default_value = 1024
        t.links.new(r.outputs["Denoising " + k], steps.inputs["Image"])
        keep("Clean" + k, steps.outputs["Image"])
    if light:
        for q in r.outputs:
            if q.enabled and q.name not in ("Image", "Alpha", "Noisy Image") and not q.name.startswith("Denoising"):
                keep(q.name, q)


@persistent
def named(s, d=None):
    """just before a picture is drawn its name is known"""
    p = bpy.path.abspath(s.render.filepath)
    s.node_tree.nodes["raw_layers"].base_path = os.path.join(os.path.dirname(p), "raw_%s_" % stem(p))


@persistent
def ready(s, d=None):
    """the picture is drawn. Brightness and look may differ from shot to shot: they are noted for each one"""
    p, v = bpy.path.abspath(s.render.filepath), s.view_settings
    how = dict(json.loads(s["raw_how"]), depth=s.render.image_settings.color_depth, view=v.view_transform,
        look=v.look, exposure=v.exposure, gamma=v.gamma, device=s.display_settings.display_device,
        dither=s.render.dither_intensity)
    q = os.path.join(os.path.dirname(p), "raw_%s.json" % stem(p))
    with open(q + ".part", "w", encoding="utf-8") as f:
        json.dump(how, f)
    os.replace(q + ".part", q)


bpy.app.handlers.frame_change_pre.append(prepare)
bpy.app.handlers.render_pre.append(named)
bpy.app.handlers.render_complete.append(ready)
print("RAW the noise stays in, its layers are kept", flush=True)
