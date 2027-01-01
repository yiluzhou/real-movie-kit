"""Where everything is: the kit itself, the store with the big downloads, programs, Python environments, scratch folders.

Every tool of the kit starts like this, so it runs from any folder, in plain Python and inside Blender:

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
    import moviekit

In your own Blender script:

    import sys; sys.path.insert(0, "PATH_OF_THE_KIT/lib"); import moviekit
    import real_light, record, handheld, people                 # now every module of the kit can be imported by name

    moviekit.tool("ffmpeg")        a program: from the settings, the store or the search path
    moviekit.python("torch")       the interpreter of an environment: base, torch, optics, voice
    moviekit.store("moge")         the folder of a download; if it is missing, the error says how to get it
    moviekit.temp("sky")           a scratch folder, made if needed
    moviekit.made("sky")           a folder for computed pictures that scenes refer to (not scratch)
    moviekit.objects()             the library of fetched objects, surfaces and skies (skill things)
    moviekit.skill("light", "data")     a folder of the kit: skills/light/data
    moviekit.font(bold=True)       a font file of this computer

Settings (written by `python kit.py setup`): settings.local.json beside kit.py, or ~/.real-movie-kit/settings.json, or the file named in MOVIEKIT_SETTINGS.
"""

import glob
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
HOME = os.path.expanduser("~").replace("\\", "/")
WINDOWS = os.name == "nt"


class Missing(RuntimeError):
    """something big is not on this computer yet; the text says what it is and how to fetch it"""


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def settings_file():
    """the settings file in use, or the one that would be written"""
    own = os.environ.get("MOVIEKIT_SETTINGS")
    if own:
        return own
    here, there = ROOT + "/settings.local.json", HOME + "/.real-movie-kit/settings.json"
    if os.path.exists(here) or not os.path.exists(there) and "/.claude/" not in ROOT:
        return here
    return there


SETTINGS = _read(settings_file())


def _store():
    s = os.environ.get("MOVIEKIT_STORE") or SETTINGS.get("store")
    if not s:
        s = HOME + "/real-movie-store" if "/.claude/" in ROOT else ROOT + "/store"
    return os.path.abspath(os.path.expanduser(s)).replace("\\", "/")


STORE = _store()
_DOWNLOADS = None


def downloads():
    """setup/downloads.json: everything that is fetched and not kept in the kit"""
    global _DOWNLOADS
    if _DOWNLOADS is None:
        _DOWNLOADS = {d["id"]: d for d in _read(ROOT + "/setup/downloads.json").get("items", [])}
    return _DOWNLOADS


def _missing(name, what="download"):
    d = downloads().get(name, {})
    size, lic = d.get("size", "size unknown"), d.get("licence", "licence: see its page")
    return Missing(
        "%s is not on this computer.\n  what it is: %s\n  size: %s    licence: %s\n"
        "  Ask the user, then run:  python \"%s/kit.py\" get %s --yes\n"
        "  Is it there already, somewhere else?  python \"%s/kit.py\" use %s PATH"
        % (d.get("name", name), d.get("what", what), size, lic, ROOT, name, ROOT, name)
    )


def store(name, *inside, must=True):
    """the folder (or file) of one download. must=False: the path, whether it exists or not"""
    own = os.environ.get("MOVIEKIT_" + name.upper().replace("-", "_")) or SETTINGS.get("items", {}).get(name)
    p = own or STORE + "/" + downloads().get(name, {}).get("folder", name)
    p = "/".join([p.replace("\\", "/").rstrip("/"), *inside])
    if must and not os.path.exists(p):
        raise _missing(name)
    return p


def objects(*inside):
    """the library of fetched objects, surfaces and skies; made if needed"""
    p = SETTINGS.get("items", {}).get("objects") or STORE + "/objects"
    os.makedirs(p, exist_ok=True)
    return "/".join([p.replace("\\", "/"), *inside])


def skill(name, *inside):
    return "/".join([ROOT, "skills", name, *inside])


def temp(*inside):
    """a scratch folder on the drive of the store"""
    p = "/".join([STORE, "temp", *inside])
    os.makedirs(p, exist_ok=True)
    return p


def made(*inside):
    """a folder for pictures that tools compute and scenes refer to (skies, floors, light patterns): can be made again, but is not scratch"""
    p = "/".join([STORE, "made", *inside])
    os.makedirs(p, exist_ok=True)
    return p


def tool(name, must=True):
    """the path of a program: settings, environment variable MOVIEKIT_NAME, the store, the search path"""
    own = os.environ.get("MOVIEKIT_" + name.upper()) or SETTINGS.get("programs", {}).get(name)
    if own and os.path.exists(own):
        return own.replace("\\", "/")
    d = downloads().get(name, {})
    for pattern in d.get("program", []):
        for hit in sorted(glob.glob(STORE + "/" + pattern), reverse=True):
            return hit.replace("\\", "/")
    if name in ("ffmpeg", "ffprobe"):
        for env in ("base", "torch"):
            for hit in glob.glob(os.path.dirname(os.path.dirname(python(env, must=False) or "x/y/z")) + "/**/imageio_ffmpeg/binaries/" + name + "*", recursive=True):
                return hit.replace("\\", "/")
    hit = shutil.which(name)
    if hit:
        return hit.replace("\\", "/")
    if must:
        raise _missing(name, "program")
    return None


def python(env="base", must=True):
    """the interpreter of one environment of the kit"""
    own = SETTINGS.get("python", {}).get(env)
    if own and os.path.exists(own):
        return own.replace("\\", "/")
    p = STORE + "/env/" + env + ("/Scripts/python.exe" if WINDOWS else "/bin/python")
    if os.path.exists(p):
        return p
    if must:
        raise _missing("env-" + env, "Python environment")
    return None


def font(bold=False, serif=False):
    """a font file of this computer, for titles on test sheets"""
    names = (
        (["georgiab.ttf", "timesbd.ttf", "DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf", "Georgia Bold.ttf"] if bold else ["georgia.ttf", "times.ttf", "DejaVuSerif.ttf", "LiberationSerif-Regular.ttf", "Georgia.ttf"])
        if serif
        else (["seguisb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "Arial Bold.ttf"] if bold else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Arial.ttf", "Helvetica.ttc"])
    )
    places = [os.environ.get("WINDIR", "C:/Windows") + "/Fonts"] if WINDOWS else ["/usr/share/fonts", "/usr/local/share/fonts", HOME + "/.fonts", "/System/Library/Fonts", "/Library/Fonts"]
    for n in names:
        for p in places:
            hits = [p + "/" + n] if os.path.exists(p + "/" + n) else glob.glob(p + "/**/" + n, recursive=True)
            if hits:
                return hits[0].replace("\\", "/")
    raise Missing("no usable font found; looked for " + ", ".join(names))


def child_env(cpu=False, **more):
    """the environment for programs that a tool starts: everything temporary goes to the store"""
    e = dict(os.environ, PYTHONUTF8="1", TEMP=temp(), TMP=temp(), TMPDIR=temp(), PYTHONPYCACHEPREFIX=temp("pycache"), NUMBA_CACHE_DIR=temp("numba"), DRJIT_CACHE_DIR=temp("drjit"), MOVIEKIT_STORE=STORE)
    if cpu:
        e["CUDA_VISIBLE_DEVICES"] = "-1"
    e.update(more)
    return e


def module_folders():
    """every folder of the kit whose modules can be imported by name"""
    found = sorted(glob.glob(ROOT + "/skills/*/scripts")) + sorted(glob.glob(ROOT + "/skills/*/scripts/film"))
    return [p.replace("\\", "/") for p in found]


def _begin():
    have = {os.path.abspath(p) for p in sys.path if p}
    sys.path[1:1] = [p for p in module_folders() if os.path.abspath(p) not in have]
    sys.pycache_prefix = STORE + "/temp/pycache"
    try:
        t = temp()
    except OSError:
        return
    os.environ.update(TEMP=t, TMP=t, TMPDIR=t)
    os.environ.setdefault("NUMBA_CACHE_DIR", STORE + "/temp/numba")
    os.environ.setdefault("DRJIT_CACHE_DIR", STORE + "/temp/drjit")
    tempfile.tempdir = t


_begin()
