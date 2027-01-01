"""Shows what every single lamp contributes to a picture, in one render: which light ruins the shot, which does nothing?

"Too bright", "too white", "flat" are felt, the cause is mostly ONE light that hits ONE surface. Darkening the whole picture
makes it dull. This draws the scene once with every lamp, every glowing thing and the sky kept apart (Cycles light groups)
and puts the parts beside each other, each at the same exposure, the strongest first.

    python kit.py run lights_apart SCENE.blend -- OUT.jpg [--frame 40] [--at .62,.35,.1,.1]
    python kit.py run lights_apart -P build.py -- OUT.jpg ...            a scene that is built by a script

    --at x,y,w,h   a spot of the picture (shares of its width and height, from the top left): what makes THIS spot bright?
    --width 480    size of each small picture;  --samples 96;  --most 11   so many lights, the rest together

It prints for every light: share of all light in the picture, share at the spot, and how many stops the picture would lose
without it. Less than 2 percent everywhere: leave that lamp out, it only costs time. Nothing is saved into the scene.
Processor only, 10 to 60 s. The parts are not noise-filtered, so judge brightness and colour, not smoothness.
"""

# kit: runs=blender card=no test=test_lights_apart from=short-film-craft

import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

Y = np.float32([.2126, .7152, .0722])


def glowing(ob):
    """does a mesh give light by itself?"""
    for s in ob.material_slots:
        m = s.material
        if not m or not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.type == "EMISSION" and (n.inputs["Strength"].is_linked or n.inputs["Strength"].default_value > 0):
                return True
            if n.type == "BSDF_PRINCIPLED":
                s_, c = n.inputs["Emission Strength"], n.inputs["Emission Color"]
                if s_.is_linked or s_.default_value > 0 and (c.is_linked or max(c.default_value[:3]) > 0):
                    return True
    return False


def parts(scene, width=480, samples=96, threads=0):
    """{name: light (h, w, 3)}, and "ALL": the whole picture"""
    import OpenImageIO as oiio

    layer = scene.view_layers[0]
    bpy.context.window_manager  # noqa: a scene that was built by a script has its context now
    owners = [(o.name, o) for o in scene.objects if not o.hide_render and (o.type == "LIGHT" or o.type in ("MESH", "CURVE") and glowing(o))]
    w = scene.world
    sky = []
    if w and w.use_nodes:
        sky = [n for n in w.node_tree.nodes if n.type == "BACKGROUND" and (n.inputs[1].is_linked or n.inputs[1].default_value > 0)]
    if w and (sky or not w.use_nodes):
        owners.append(("(sky)", w))
    was = [(o, o.lightgroup) for _, o in owners]
    have = [g.name for g in layer.lightgroups]
    names = {}
    for i, (n, o) in enumerate(owners):
        g = "part%03d" % i
        names[g] = n
        with bpy.context.temp_override(scene=scene, view_layer=layer):
            if g not in have:
                bpy.ops.scene.view_layer_add_lightgroup(name=g)
        o.lightgroup = g
    r, c = scene.render, scene.cycles
    keep = [(r, k, getattr(r, k)) for k in ("engine", "resolution_percentage", "filepath", "threads_mode", "threads", "use_motion_blur")] + [(c, k, getattr(c, k)) for k in ("samples", "use_denoising", "device", "use_adaptive_sampling")] + [(r.image_settings, "file_format", r.image_settings.file_format)]
    r.engine, c.device, c.samples, c.use_denoising, c.use_adaptive_sampling, r.use_motion_blur = "CYCLES", "CPU", samples, False, False, False
    r.resolution_percentage = max(1, round(100 * width / r.resolution_x))
    r.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    path = moviekit.temp("lights_apart") + "/parts.exr"
    r.filepath = path
    bpy.ops.render.render(write_still=True, scene=scene.name)
    for o, k, v in reversed(keep):
        setattr(o, k, v)
    for o, g in was:
        o.lightgroup = g
    f = oiio.ImageInput.open(path)
    out = {}
    while True:
        s = f.spec()
        a = f.read_image(f.current_subimage(), 0, 0, s.nchannels, "float").reshape(s.height, s.width, s.nchannels)
        ch = list(s.channelnames)
        for key, title in [("Combined", "ALL")] + [("Combined_" + g, n) for g, n in names.items()]:
            k = [next((i for i, q in enumerate(ch) if q.split(".")[-2:] == [key, x]), None) for x in "RGB"]
            if None not in k:
                out[title] = a[..., k]
        if not f.seek_subimage(f.current_subimage() + 1, 0):
            break
    f.close()
    return out


def table(P, at=None):
    """[(name, share of the picture, share of the spot, stops lost without it)], the strongest first"""
    whole = sum(P[n] for n in P if n != "ALL")
    h, w = whole.shape[:2]
    box = np.s_[:, :] if at is None else np.s_[int(at[1] * h):max(int(at[1] * h) + 1, int((at[1] + at[3]) * h)), int(at[0] * w):max(int(at[0] * w) + 1, int((at[0] + at[2]) * w))]
    lum = lambda a: float((a @ Y).mean())
    t, s = max(lum(whole), 1e-9), max(lum(whole[box]), 1e-9)
    rows = [(n, lum(a) / t, lum(a[box]) / s, math.log2(s / max(s - lum(a[box]), 1e-6 * s))) for n, a in P.items() if n != "ALL"]
    return sorted(rows, key=lambda q: -max(q[2] if at else q[1], 0))


def sheet(P, rows, out, scene, at=None, most=11):
    import OpenImageIO as oiio

    e = 2 ** scene.view_settings.exposure
    grey = max(float(np.percentile(P["ALL"] @ Y, 98)), 1e-6)
    k = .9 / grey if e * grey < .05 or e * grey > 20 else e          # a scene without a set exposure: the bright parts just below white
    show = lambda a: np.clip(a * k, 0, None) / (1 + np.clip(a * k, 0, None) * .35) * 1.25
    tiles = [("the whole picture", P["ALL"])] + [("%s  %.0f %%%s" % (n, 100 * a, ", at the spot %.0f %%" % (100 * b) if at else ""), P[n]) for n, a, b, _ in rows[:most]]
    if len(rows) > most:
        tiles.append(("%d more together" % (len(rows) - most), sum(P[n] for n, *_ in rows[most:])))
    h, w = P["ALL"].shape[:2]
    cols = 4 if len(tiles) > 6 else min(3, len(tiles))
    lines = -(-len(tiles) // cols)
    bar = 24
    C = np.full((lines * (h + bar + 4), cols * (w + 4), 3), .1, np.float32)
    for i, (n, a) in enumerate(tiles):
        y, x = i // cols * (h + bar + 4), i % cols * (w + 4)
        t = np.clip(show(a), 0, 1) ** (1 / 2.2)
        if at:
            x0, y0, x1, y1 = [int(q) for q in (at[0] * w, at[1] * h, (at[0] + at[2]) * w - 1, (at[1] + at[3]) * h - 1)]
            for s in (np.s_[y0:y1 + 1, [x0, x1]], np.s_[[y0, y1], x0:x1 + 1]):
                t[s] = (1, .9, 0)
        C[y + bar:y + bar + h, x:x + w] = t
    b = oiio.ImageBuf(oiio.ImageSpec(C.shape[1], C.shape[0], 3, oiio.UINT8))
    b.set_pixels(oiio.ROI(), np.ascontiguousarray(C))
    try:
        font = moviekit.font()
    except moviekit.Missing:
        font = ""
    for i, (n, a) in enumerate(tiles):
        oiio.ImageBufAlgo.render_text(b, i % cols * (w + 4) + 6, i // cols * (h + bar + 4) + 17, n[:60], 14, font, (.95, .95, .9))
    b.write(out)


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = lambda n, d: type(d)(a[a.index(n) + 1]) if n in a else d
    if not a or a[0].startswith("--"):
        sys.exit(__doc__)
    S = bpy.context.scene
    if "--frame" in a:
        S.frame_set(opt("--frame", 1))
    at = [float(q) for q in opt("--at", "").split(",")] if "--at" in a else None
    P = parts(S, opt("--width", 480), opt("--samples", 96))
    rows = table(P, at)
    print("LIGHTS  %-34s %8s %8s %16s" % ("light", "picture", "spot" if at else "", "stops without it"))
    for n, p, s, lost in rows:
        print("LIGHTS  %-34s %7.1f%% %8s %16s%s" % (n[:34], 100 * p, "%.1f%%" % (100 * s) if at else "", "%.2f" % lost if lost < 9 else "all of it", "   does nothing" if max(p, s) < .02 else ""))
    sheet(P, rows, a[0], S, at, opt("--most", 11))
    print("LIGHTS  %s" % a[0])


if __name__ == "__main__":
    main()
