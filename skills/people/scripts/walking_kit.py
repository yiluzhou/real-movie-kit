"""Reaches NVIDIA's movement pipeline (mocap.py, fetched as "nanolize") and our own movement files.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit
    from walking_kit import mocap, plain_load           # then mocap.clip_action(...), mocap.fk(...) as in the original
    import walking_kit; walking_kit.clip("sit")         # the file of a movement: one of ours (ready() names them), a
                                                        # path, or a clip of the fetched CMU library ("13_23")

mocap reads a recording (BVH), turns it onto a simple skeleton of 22 bones and pins the planted feet to the ground.
moves, soma_to_kit and kit_to_mpfb build on it. Importing this file needs nothing; the first use says what to fetch if
it is missing. plain_load(file, unit) is its reader as it came, also while a corrected one stands in its place.

Its folder goes to the END of the search path: it has a people.py and a library.py of its own, and ours must win.
Where the movement files come from: data/clips/ORIGIN.md.
"""

# kit: runs=module-python needs=nanolize card=no test=test_clips from=nanolize,cmu-mocap,kimodo

import glob
import gzip
import importlib
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

CLIPS = moviekit.skill("people", "data", "clips")
ENDS = (".npz", ".bvh", ".bvh.gz")
_M = {}


def folder():
    """where the people part of NVIDIA's kit lies; on the search path from now on"""
    p = moviekit.store("nanolize", "nano-code2video", "harness", "kit", "people")
    if p not in sys.path:
        sys.path.append(p)
    return p


def _module():
    if not _M:
        folder()
        m = importlib.import_module("mocap")
        _M.update(module=m, load=m.load_bvh)
    return _M["module"]


def plain_load(path, unit=None):
    """a BVH file as mocap reads it by itself"""
    _module()
    return _M["load"](path, unit)


class _Later:
    """stands for the module; passes everything on, also when somebody sets mocap.load_bvh to a corrected reader"""

    def __getattr__(self, name):
        return getattr(_module(), name)

    def __setattr__(self, name, value):
        setattr(_module(), name, value)


mocap = _Later()


def ready():
    """names of the movements that come with this kit"""
    return sorted({os.path.basename(p).split(".")[0] for e in ENDS for p in glob.glob(CLIPS + "/*" + e)})


def unpacked(path):
    """a packed movement (.bvh.gz) as a plain file in the scratch folder; anything else as it is"""
    if not path.endswith(".gz"):
        return path
    out = moviekit.temp("clips") + "/" + os.path.basename(path)[:-3]
    if not os.path.isfile(out) or os.path.getmtime(out) < os.path.getmtime(path):
        part = "%s.%d" % (out, os.getpid())  # several programs may want it at the same moment
        with gzip.open(path, "rb") as a, open(part, "wb") as b:
            shutil.copyfileobj(a, b)
        os.replace(part, out)
    return out


def clip(name):
    """the file of a movement: a path, a name out of ready(), or a number of the CMU library if that has been fetched"""
    for p in (name, *(CLIPS + "/" + name + e for e in ("", *ENDS))):
        if os.path.isfile(p):
            return unpacked(p)
    more = glob.glob(moviekit.store("cmu-clips", must=False) + "/**/" + os.path.basename(name) + ".bvh", recursive=True)
    if more:
        return more[0].replace("\\", "/")
    raise SystemExit("no movement %s. Ready: %s; or the path of a .bvh or .npz file" % (name, ", ".join(ready())))
