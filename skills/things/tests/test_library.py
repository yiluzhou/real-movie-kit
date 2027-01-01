"""Does the search of the object library find the right things, and does it name those who must be named?

    python kit.py test test_library        2 s, without the net; must end with ALL RIGHT

Works in a folder of its own with a small made-up catalogue: the real library is not touched and nothing is fetched.
"""

# kit: runs=python

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import library

d = tempfile.mkdtemp(dir=moviekit.temp())
library.STORE, library.LISTS, library.RAW = d, d + "/_lists", d + "/_raw"
os.makedirs(library.LISTS + "/thumbs")
bad = []


def say(what, ok, more=""):
    print("TEST %s  %s  %s" % ("ok " if ok else "BAD", what, more))
    ok or bad.append(what)


def told(f, *a, **k):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        f(*a, **k)
    return out.getvalue()


def no_net(*a, **k):
    raise RuntimeError("the test wanted to go to the net: %s" % (a[0] if a else ""))


library.curl = library.pages = no_net
thing = lambda kind, name, text, size=(): dict(kind=kind, name=name, text=text, size=list(size), thumb=None)
json.dump({
    "ph:ceramic_mug_01": thing("model", "Ceramic Mug", "ceramic mug 01 cup kitchen", (.12, .09, .1)),
    "ph:wooden_table_02": thing("model", "Wooden Table", "wooden table 02 wood furniture", (1.5, .8, .75)),
    "ph:oak_planks": thing("pbr", "Oak Planks", "oak planks wood floor boards", (2.0,)),
    "ph:smugglers_cove": thing("hdri", "Smugglers Cove", "smugglers cove sea cliffs")}, open(library.LISTS + "/ph.json", "w"))
json.dump({"nv:kitchenware_mug_b01": thing("model", "kitchenware mug", "kitchenware mug b01"),
    "nv:toolBox_red_a02": thing("model", "tool box red", "tool box red a02")}, open(library.LISTS + "/nv.json", "w"))
for n in ("ph_ceramic_mug_01", "nv_kitchenware_mug_b01", "ph_wooden_table_02", "ph_oak_planks"):
    Image.fromarray(np.full((64, 64, 3), 128, np.uint8)).save(library.LISTS + "/thumbs/%s.png" % n)

t = told(library.find, ["mug"], src="ph,nv", out=d + "/found.jpg")
say("a word finds the thing in every source", "ph:ceramic_mug_01" in t and "nv:kitchenware_mug_b01" in t)
say("no mug from smugglers", "smugglers" not in t)
say("the licence stands behind each", "CC BY: name NVIDIA" in t and "CC0" in t)
im = Image.open(d + "/found.jpg")
say("one picture with all finds", im.size[0] > 1000 and np.ptp(np.asarray(im)) > 200, "%d x %d" % im.size)
say("every word has to fit; the plural does not matter", library.fits("wooden table", ["table"]) == 0 and "wooden_table" not in
    told(library.find, ["table", "glass"], src="ph,nv"))
t = told(library.find, ["wood"], kind="pbr", src="ph,nv", out=d + "/found.jpg")
say("only the wanted kind", "oak_planks" in t and "wooden_table" not in t)
say("names with capitals fall apart into words", library.words("toolBox_red") == "tool box red")

item = lambda i, src, lic: dict(id=i, source_id=i, kind="model", source=src, licence=lic, files={}, tags=[])
json.dump({"items": [item("ceramic_mug_01", "Poly Haven", "CC0 1.0"), item("nv_mug", "NVIDIA SimReady Assets", "CC BY 4.0")]},
    open(d + "/index.json", "w"))
t = told(library.credits, ["nv_mug", "ceramic_mug_01"])
say("NVIDIA has to be named", "Into the description of the film" in t and "by NVIDIA" in t and "CC BY 4.0" in t)
t = told(library.credits, ["ceramic_mug_01"])
say("nobody has to be named for CC0", "Nobody has to be named" in t)
t = told(library.credits, ["something_else"])
say("an unknown thing is not called free", "not in the library" in t and "Nobody has to be named" not in t)
shutil.rmtree(d, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
