"""Turns the file paths of a scene to their place on another computer, and ends Blender if a file is missing.

Blender only warns when a texture or a motion file is missing, and draws a wrong picture. This goes in front of the
program that draws; farm_share.py does it by itself (FARM_FILES = FOLDER/files over there, set by farm.py):

    blender -b SCENE.blend -P farm_remap.py -P render_film.py -- JOB.json

On this computer it tells what a scene needs, so that farm_share can send it:

    python kit.py run farm_remap SCENE.blend -- --list OUT.json      every file outside the .blend, and what is missing

It knows pictures (also UDIM tiles and picture rows), fonts, sounds, film clips, volumes, caches (Alembic, USD, mesh
caches .pc2 and .mdd, simulations on the disk), linked libraries and light profiles. It cannot know files that a script
of your own reads while the scene moves: without them there is no error, only another moment of the film. Name them with
--also in farm_share, and compare the first pictures of every computer (farm_share does).
"""


# kit: runs=blender card=no test=test_farm

import glob
import json
import os
import re
import sys

import bpy


def owners():
    """(thing, name of its path, library it comes from) for everything that lies outside the .blend"""
    for o in bpy.data.objects:
        for m in o.modifiers:
            for k in ("filepath", "cache_file", "simulation_bake_directory"):
                if isinstance(getattr(m, k, None), str) and getattr(m, k):
                    yield m, k, o.library
            if m.type == "FLUID" and m.fluid_type == "DOMAIN":
                yield m.domain_settings, "cache_directory", o.library
            for b in getattr(m, "bakes", []):
                if getattr(b, "use_custom_path", False) and b.directory:
                    yield b, "directory", o.library
    for group in ("images", "volumes", "cache_files", "movieclips", "sounds", "fonts", "libraries"):
        for b in getattr(bpy.data, group):
            if getattr(b, "packed_file", None) or getattr(b, "source", "") in ("GENERATED",
                "VIEWER") or b.filepath in ("", "<builtin>"):
                continue
            yield b, "filepath", b.library
    trees = [m.node_tree for g in (bpy.data.materials, bpy.data.lights,
            bpy.data.worlds) for m in g if m.use_nodes and m.node_tree] + list(bpy.data.node_groups)
    for t in trees:
        for n in t.nodes:
            if n.type in ("TEX_IES", "SCRIPT") and getattr(n, "mode", "") == "EXTERNAL" and n.filepath:
                yield n, "filepath", t.library


def files_of(thing, path):
    """all files behind one path: the tiles of a UDIM picture, the pictures of a row, a whole cache folder"""
    if "<UDIM>" in path:
        return glob.glob(glob.escape(path).replace("<UDIM>", "[0-9][0-9][0-9][0-9]"))
    if os.path.isdir(path):
        return [os.path.join(d, f) for d, _, F in os.walk(path) for f in F]
    row = getattr(thing, "source", "") == "SEQUENCE" or getattr(thing, "is_sequence", False)
    m = re.fullmatch(r"(.*?)(\d+)(\D*)", path)
    if row and m:
        return glob.glob(glob.escape(m.group(1)) + "[0-9]*" + glob.escape(m.group(3)))
    return [path] if os.path.exists(path) else []


def moved(path, files):
    """the place of a path of the other computer below the folder `files`; the rule of farm.py"""
    p = path.replace("\\", "/")
    return files.rstrip("/") + "/" + re.sub(r"^([A-Za-z]):/", r"\1/", p).lstrip("/")


def absolute(thing, key, library):
    p = getattr(thing, key)
    p = bpy.path.abspath(p, library=library) if p.startswith("//") else p
    return os.path.normpath(p).replace("\\", "/") if p else ""


def needs():
    """(files that are there, paths that are missing)"""
    there, lost = set(), set()
    for thing, key, library in owners():
        p = absolute(thing, key, library)
        F = files_of(thing, p)
        there.update(os.path.abspath(f).replace("\\", "/") for f in F)
        if not F and key != "cache_directory":
            lost.add(p)
    return sorted(there), sorted(lost)


def turn(files):
    """every path to its place here; gives the ones that are missing"""
    lost = set()

    def one(thing, key, library):
        p = absolute(thing, key, library)
        if files_of(thing, p):
            return  # relative to the scene, or the same on both computers
        q = moved(p, files)
        if files_of(thing, q):
            setattr(thing, key, q)
            if isinstance(thing, bpy.types.Library):
                thing.reload()
        elif key != "cache_directory":
            lost.add(p)

    for b in list(bpy.data.libraries):  # first: what is linked brings paths of its own
        one(b, "filepath", b.library)
    for thing, key, library in list(owners()):
        if not isinstance(thing, bpy.types.Library):
            one(thing, key, library)
    return sorted(lost)


if __name__ == "__main__":
    if "--list" in sys.argv:
        there, lost = needs()
        out = sys.argv[sys.argv.index("--list") + 1]
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dict(files=there, missing=lost), f, indent=1)
        for p in lost:
            print("MISSING", p)
        print("REMAP the scene needs %d files, %d are missing here" % (len(there), len(lost)), flush=True)
    elif os.environ.get("FARM_HERE") != "1":
        lost = turn(os.environ.get("FARM_FILES", ""))
        for p in lost:
            print("MISSING", p, flush=True)
        if lost:
            os._exit(3)  # Blender alone would only warn and draw a wrong picture
        print("REMAP ok", flush=True)
