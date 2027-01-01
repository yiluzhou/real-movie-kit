"""Cleans the noise out of pictures that farm_raw_layers.py has saved, exactly as Blender itself would have done it.

It uses the noise filter that lies inside Blender (OpenImageDenoise) directly: 1 to 2 s for a 4K picture on a card that
can do it, 25 to 80 s on a processor. Several folders are cleaned by one program, because each program takes 1.5 to 2 GB
of the card.

    python kit.py run farm_clean -- RAW_FOLDER CLEAN_FOLDER [--gpu]        all pictures that lie there; subfolders are
                                                                           cleaned into subfolders of the same name
    --gpu           the best graphics device of this computer; without it the processor
    --threads 8     for the processor
    --watch 600     waits for new pictures; ends after so many seconds without one, or when a file stop lies there
    --drop          takes the raw files away when their picture is written (the noisy picture beside them stays)
    --back          from the last picture to the first, for a second cleaner beside another one

PNG: the picture as Blender saves it, with the scene's own look, exposure and fine dithering. EXR (pure light of
record.py): the same layers as before with the clean colour; distance stays untouched. A picture appears under its name
when it is complete.

Checked against Blender's own cleaning: no block of 32 pixels differs by more than 0.04 of 255, for the prefilters
Accurate, Fast and None. Two traps that cost a day: the filter wants the picture upside down, bottom row first, as
Cycles hands it over (the other way round it is 0.5 to 0.8 of 255 off on average), and with the prefilter None Cycles
still calls the helper layers clean (otherwise 0.2 brighter). Never mix pictures that were cleaned in two ways inside
one shot. Linux and macOS: written, not tested.
"""


# kit: runs=blender card=optional test=test_farm_clean from=oidn

import ctypes as C
import glob
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import bpy
import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit  # noqa: F401  (scratch files go to the store)

QUALITY = dict(FAST=4, BALANCED=5, HIGH=6)


class Filter:
    """OpenImageDenoise out of Blender's own folder"""

    def __init__(self, gpu=False, threads=0):
        d = os.path.dirname(bpy.app.binary_path)
        places = [d + "/blender.shared/OpenImageDenoise.dll", d + "/OpenImageDenoise.dll", *sorted(glob.glob(glob.escape(d) + "/lib/libOpenImageDenoise.so*")),
                  *sorted(glob.glob(glob.escape(d) + "/../Resources/lib/libOpenImageDenoise*.dylib"))]
        path = next((p for p in places if os.path.exists(p)), None)
        if path is None:
            raise SystemExit("CLEAN the noise filter was not found beside " + bpy.app.binary_path)
        self.L = L = C.CDLL(path)
        P, S, I, N = C.c_void_p, C.c_size_t, C.c_int, C.c_char_p
        for name, back, takes in (("NewDevice", P, [I]), ("SetDeviceInt", None, [P, N, I]), ("SetDeviceBool", None, [P, N, C.c_bool]), ("CommitDevice", None, [P]), ("GetDeviceInt", I, [P, N]),
                                  ("GetDeviceError", I, [P, C.POINTER(N)]), ("NewBuffer", P, [P, S]), ("WriteBuffer", None, [P, S, S, P]), ("ReadBuffer", None, [P, S, S, P]), ("NewFilter", P, [P, N]),
                                  ("SetFilterImage", None, [P, N, P, I, S, S, S, S, S]), ("SetFilterBool", None, [P, N, C.c_bool]), ("SetFilterInt", None, [P, N, I]), ("CommitFilter", None, [P]),
                                  ("ExecuteFilter", None, [P])):
            f = getattr(L, "oidn" + name)
            f.restype, f.argtypes = back, takes
        self.device = L.oidnNewDevice(0 if gpu else 1)  # 0: the fastest there is, 1: processor
        if threads:
            L.oidnSetDeviceInt(self.device, b"numThreads", threads)
            L.oidnSetDeviceBool(self.device, b"setAffinity", False)
        L.oidnCommitDevice(self.device)
        self.check()
        self.kind = {1: "processor", 2: "Intel card", 3: "NVIDIA card", 4: "AMD card",
            5: "Apple card"}.get(L.oidnGetDeviceInt(self.device, b"type"), "?")
        self.made = {}

    def check(self):
        m = C.c_char_p()
        e = self.L.oidnGetDeviceError(self.device, C.byref(m))
        if e:
            raise SystemExit("CLEAN the noise filter says %d: %s" % (e, (m.value or b"").decode()))

    def one(self, w, h, b, images, out, hdr=False, clean=False, quality=6):
        L = self.L
        f = L.oidnNewFilter(self.device, b"RT")
        for k in images:
            L.oidnSetFilterImage(f, k.encode(), b[k], 3, w, h, 0, 0, 0)
        L.oidnSetFilterImage(f, b"output", b[out], 3, w, h, 0, 0, 0)
        if hdr:
            L.oidnSetFilterBool(f, b"hdr", True)
            L.oidnSetFilterBool(f, b"cleanAux", clean)
        L.oidnSetFilterInt(f, b"quality", quality)
        L.oidnCommitFilter(f)
        return f

    def filters(self, w, h, prefilter, quality, passes):
        """the filters for one size and one way of cleaning, made once"""
        key = (w, h, prefilter, quality, passes)
        if key not in self.made:
            b = {k: self.L.oidnNewBuffer(self.device, w * h * 12) for k in ("color", "albedo", "normal", "out")}
            aux = [k for k, q in (("albedo", "ALBEDO"), ("normal", "NORMAL")) if q in passes]
            first = [self.one(w, h, b, [k], k,
                    quality=QUALITY[quality]) for k in aux] if prefilter == "ACCURATE" else []
            self.made[key] = b, aux, first + [self.one(w, h, b, ["color", *aux], "out", True,
                    bool(aux) and prefilter != "FAST", QUALITY[quality])]
            self.check()
        return self.made[key]

    def clean(self, x, prefilter="ACCURATE", quality="HIGH", passes="RGB_ALBEDO_NORMAL"):
        """x: dict of color, albedo, normal as (h, w, 3) float32, top row first"""
        h, w = x["color"].shape[:2]
        b, aux, F = self.filters(w, h, prefilter, quality, passes)
        for k in ("color", *aux):
            # bottom row first, as Cycles does it: the filter does not give the same upside down
            a = np.ascontiguousarray(np.nan_to_num(x[k], posinf=60000, neginf=0)[::-1], np.float32)
            self.L.oidnWriteBuffer(b[k], 0, a.nbytes, a.ctypes.data)
        for f in F:
            self.L.oidnExecuteFilter(f)
        y = np.empty((h, w, 3), np.float32)
        self.L.oidnReadBuffer(b["out"], 0, y.nbytes, y.ctypes.data)
        self.check()
        return y[::-1]


def layers(path):
    """{name of the channel: picture} of all parts of an .exr"""
    out, i = {}, oiio.ImageInput.open(path)
    if i is None:
        raise OSError(oiio.geterror())
    k = 0
    while i.seek_subimage(k, 0):
        s = i.spec()
        a = i.read_image(k, 0, 0, s.nchannels, oiio.FLOAT)
        if a is None:
            raise OSError(i.geterror())
        part = s.getattribute("name") or ""
        for j, n in enumerate(s.channelnames):
            out[n if "." in n or not part else part + "." + n] = a[..., j]
        k += 1
    i.close()
    return out


def three(x, layer):
    """(h, w, 3) of a layer, whatever its channels are called"""
    return np.dstack([next(x[n] for n in x if n.split(".")[-2:-1] == [layer] and n.split(".")[-1] in q)
            for q in ("RX", "GY", "BZ")])


def load(note):
    """a raw picture, read ahead while the one before is cleaned"""
    with open(note, encoding="utf-8") as f:
        j = json.load(f)
    raw = glob.glob(glob.escape(note[:-5] + "_") + "*.exr")
    if not raw:
        raise OSError("the raw layers are missing")
    return j, layers(raw[0]), raw


def stage():
    """a scene that only saves a finished picture: that way Blender's own dithering is in it as well"""
    s = bpy.context.scene
    s.use_nodes = True
    t = s.node_tree
    t.nodes.clear()
    pic = t.nodes.new("CompositorNodeImage")
    t.links.new(pic.outputs[0], t.nodes.new("CompositorNodeComposite").inputs[0])
    s.render.engine = "CYCLES"
    s.render.use_compositing, s.render.use_sequencer, s.render.resolution_percentage = True, False, 100
    return s, pic


def save_png(s, pic, y, p, j):
    """through the scene's own look into a PNG"""
    s.display_settings.display_device = j["device"]
    v, i = s.view_settings, s.render.image_settings
    v.view_transform, v.look, v.exposure, v.gamma = j["view"], j["look"], j["exposure"], j["gamma"]
    i.file_format, i.color_mode, i.color_depth, i.compression = "PNG", "RGB", j["depth"] if j["depth"] in ("8",
        "16") else "8", 15
    s.render.dither_intensity = j["dither"]
    h, w = y.shape[:2]
    im = bpy.data.images.get("clean")
    if im is None or tuple(im.size) != (w, h):
        if im:
            bpy.data.images.remove(im)
        im = bpy.data.images.new("clean", w, h, float_buffer=True, alpha=False)
        im.colorspace_settings.name = "Linear Rec.709"
    a = np.ones((h, w, 4), np.float32)
    a[..., :3] = y[::-1]
    im.pixels.foreach_set(a.ravel())
    im.update()
    pic.image = im
    s.render.resolution_x, s.render.resolution_y = w, h
    part = p[:-4] + "_part.png"
    s.render.filepath = part
    bpy.ops.render.render(write_still=True)
    os.replace(part, p)


def save_exr(y, x, p, view):
    """pure light as record.py saves it: the clean colour, and distance and the other layers as they were"""
    h, w = y.shape[:2]
    names = [view + ".Combined." + q for q in "RGBA"]
    planes, kinds = [*(y[..., c] for c in range(3)), np.ones((h, w), np.float32)], [oiio.HALF] * 4
    for n in sorted(x):
        layer, c = n.split(".")[-2:]
        if layer in ("Color", "CleanAlbedo", "CleanNormal"):
            continue
        names.append("%s.%s.%s" % (view, layer, "Z" if layer in ("Depth", "Mist") else c))
        planes.append(x[n])
        kinds.append(oiio.FLOAT)
    s = oiio.ImageSpec(w, h, len(names), oiio.FLOAT)
    s.channelnames, s.channelformats = tuple(names), tuple(kinds)
    s.attribute("compression", "dwaa:20")
    part = p[:-4] + "_part.exr"
    f = oiio.ImageOutput.create(part)
    if not f or not f.open(part, s) or not f.write_image(np.ascontiguousarray(np.stack(planes, -1), np.float32)):
        raise OSError(f.geterror() if f else oiio.geterror())
    f.close()
    os.replace(part, p)


def waiting(raw, clean, bad, back=False):
    """[(note of a raw picture, clean picture without its ending)], the oldest first"""
    out = []
    for d in [raw, *sorted(q.path for q in os.scandir(raw) if q.is_dir())]:
        goal = clean if d == raw else os.path.join(clean, os.path.basename(d))
        have = {os.path.splitext(q)[0] for q in os.listdir(goal)} if os.path.isdir(goal) else set()
        for q in os.scandir(d):
            m = re.fullmatch(r"raw_(.+)\.json", q.name)
            if m and m.group(1) not in have and bad.get(q.path, 0) < 4:
                out.append((q.stat().st_mtime, q.path, os.path.join(goal, m.group(1)).replace("\\", "/")))
    return [q[1:] for q in sorted(out, reverse=back)]


def main(a):
    opt = lambda k, d=0: float(a[a.index(k) + 1]) if k in a else d
    raw, clean = (os.path.abspath(q).replace("\\", "/") for q in a[:2])
    os.makedirs(raw, exist_ok=True)
    F = Filter("--gpu" in a, int(opt("--threads")))
    print("CLEAN by %s" % F.kind, flush=True)
    s, pic = stage()
    last, n, bad, ahead, t0 = time.time(), 0, {}, {}, None
    pool = ThreadPoolExecutor(3)
    while True:
        todo = waiting(raw, clean, bad, "--back" in a)[:24]
        for k in [k for k in ahead if k not in [p for p, _ in todo]]:
            ahead.pop(k)
        if not todo:
            if time.time() - last > opt("--watch") or os.path.exists(raw + "/stop"):
                break
            time.sleep(1)
            continue
        t0 = t0 or time.time()
        for i, (p, goal) in enumerate(todo):
            for q, _ in todo[i : i + 3]:
                if q not in ahead:
                    ahead[q] = pool.submit(load, q)
            t = [time.time()]
            try:
                j, x, files = ahead.pop(p).result()
                goal += "." + j["kind"]
                t.append(time.time())
                y = three(x, "Color")
                if j["denoise"]:
                    y = F.clean({"color": y, "albedo": three(x, "CleanAlbedo"), "normal": three(x, "CleanNormal")},
                        j["prefilter"], j["quality"], j["passes"])
                t.append(time.time())
                os.makedirs(os.path.dirname(goal), exist_ok=True)
                if j["kind"] == "exr":
                    save_exr(y, x, goal, j["layer"])
                else:
                    save_png(s, pic, y, goal, j)
                t.append(time.time())
            except (OSError, ValueError, KeyError, StopIteration, RuntimeError) as e:
                # just being written, or the network drive is away for a moment: later again
                bad[p] = bad.get(p, 0) + 1
                print("NOT CLEANED %s: %r" % (p, e), flush=True)
                time.sleep(0.5)
                continue
            if "--drop" in a:
                for q in (p, *files):
                    try:
                        os.remove(q)
                    except FileNotFoundError:
                        pass
            n += 1
            last = time.time()
            print("CLEANED %s  read %.1f, cleaned %.1f, saved %.1f s, mean %.1f s" % (os.path.basename(goal),
                    t[1] - t[0], t[2] - t[1], t[3] - t[2], (last - t0) / n), flush=True)
    left = [os.path.basename(p) for p, _ in waiting(raw, clean, {})]
    print("CLEAN %d pictures%s" % (n, "; not cleaned: " + ", ".join(left) if left else ""), flush=True)
    os._exit(1 if left else 0)


if __name__ == "__main__" and "--" in sys.argv:
    main(sys.argv[sys.argv.index("--") + 1 :])
