"""Makes Blender's camera exactly a certain real camera: 125 phones, drones, photo and cinema cameras, film formats.

A phone picture looks like a phone picture first of all because of its tiny sensor: everything is sharp, the lens is wide.
The sensor sizes come from the free database physicallybased.info (CC0).

    python kit.py run real_cameras                          all cameras
    python kit.py run real_cameras iphone 17                formats, sensor in mm, equal lens on a 36 mm camera

In a Blender script (real_light.camera() afterwards sets exposure, stop and focus):

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, real_cameras as rc
    print(rc.use(cam, "iPhone 17 Pro", "main")["say"])                       # built-in lens: its true focal length
                                                                             # then real_light.camera(scene, lens=cam.data.lens, ...) keeps the sensor
    print(rc.use(cam, "Alexa 35", "16:9", lens=32)["say"])                   # cinema camera with a 32 mm lens
    print(rc.use(cam, "Analog 16 mm", "Super 16", lens=12)["say"])           # a film format
    rc.use(cam, "Mavic 3 Pro", "24 mm", crop=1.1)                            # crop: what stabilising cuts away

The picture keeps the shape of the scene's resolution (16:9 ...): of a 4:3 phone sensor the full width is used, as the
phones do for video. crop: video with digital stabilising shows 5 to 20 % less at each side (an estimate, every phone
differs). Stops of phones: main camera f/1.6 to f/1.9, and yet sharp from about 2 m to the horizon.
"""

# kit: runs=python card=no test=test_real_cameras from=physicallybased

import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

with open(moviekit.skill("camera", "data", "cameras.json"), encoding="utf-8") as _f:
    ITEMS = json.load(_f)["items"]


def find(*words):
    w = [q.lower() for q in " ".join(words).split()]
    return [c for c in ITEMS if all(q in ("%s %s %s" % (c["make"], c["model"], c["kind"])).lower() for q in w)]


def get(model, fmt=None):
    """(camera, format); the shortest fitting name wins: "iPhone 17 Pro" is not the "Pro Max\""""
    hits = sorted(find(model), key=lambda c: len(c["model"]))
    if not hits:
        raise KeyError("no camera called %r" % model)
    c = hits[0]
    f = c["formats"] if fmt is None else [q for q in c["formats"] if fmt.lower() in q["name"].lower()]
    if not f:
        raise KeyError("%s has %s" % (c["model"], ", ".join(q["name"] for q in c["formats"])))
    return c, f[0]


def equal_lens(mm, lens):
    """the lens that shows the same on a full frame (36 x 24 mm) camera, by the diagonal, as makers count"""
    return lens * math.hypot(36, 24) / math.hypot(*mm)


def use(cam, model, fmt=None, lens=None, crop=1.0, scene=None):
    """sets sensor and lens of a Blender camera object. Returns {"say", "lens", "equal", "width_deg"}"""
    c, f = get(model, fmt)
    lens = lens or f.get("lens")
    if not lens:
        raise ValueError("%s takes different lenses: give lens= in millimetres" % c["model"])
    d = cam.data
    d.sensor_fit = "HORIZONTAL"
    d.sensor_width, d.sensor_height = f["mm"][0] / crop, f["mm"][1] / crop
    d.lens = lens
    w = math.degrees(2 * math.atan(d.sensor_width / 2 / lens))
    e = equal_lens(f["mm"], lens)
    return dict(lens=lens, equal=e, width_deg=w, say="%s %s, %s: sensor %.1f x %.1f mm, lens %.1f mm (like %.0f mm on a 36 mm camera), %.0f degrees wide" % (c["make"], c["model"], f["name"], *f["mm"], lens, e, w))


def _main(words):
    if not words:
        for m in sorted({c["make"] for c in ITEMS}):
            print("%-11s %s" % (m, ", ".join(c["model"] for c in ITEMS if c["make"] == m)))
        return
    for c in find(*words):
        print("%s %s" % (c["make"], c["model"]))
        for f in c["formats"]:
            print("   %-34s %6.2f x %5.2f mm%s" % (f["name"], *f["mm"], "   lens %.2f mm = %.0f mm on a 36 mm camera" % (f["lens"], equal_lens(f["mm"], f["lens"])) if "lens" in f else ""))


if __name__ == "__main__":
    _main([a for a in sys.argv[1:] if a != "--"])
