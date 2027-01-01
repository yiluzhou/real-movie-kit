#!/usr/bin/env python3
"""The one command of the Real Movie Kit. Plain Python 3.9 or newer, nothing to install for this file itself.

  python kit.py find sun through a window        which tool, page or outside project helps with this
  python kit.py show tells                       the manual of one tool: what it does, how to call it, what it needs
  python kit.py run develop LIGHT_FOLDER OUT.mp4 --camera          runs it in the right Python, with scratch files in the store
  python kit.py run tells -P build.py -- --frames 1,60             tools for Blender: before -- what Blender gets (a .blend, -P build script), after it what the tool gets
  python kit.py run ... --cpu                    hides the graphics card from the tool (also: before the tool's name)
                                                 MOVIEKIT_THREADS=4 in the environment leaves the rest of the processor to others

  python kit.py setup [--store D:/movie-store]   once per computer: where big things live, the basic Python environment, a check
  python kit.py doctor                           what is there, what is missing, what would be needed for which skill
  python kit.py list [light]                     everything that can be fetched: size, licence, state (of one skill only)
  python kit.py get NAME [NAME ...]              shows what it would fetch, from where, how big, which licence. With --yes it does it: ASK YOUR USER FIRST
  python kit.py use NAME PATH                    it is on this computer already: use that one (programs, downloads, env-base ...)
  python kit.py where python|blender|ffmpeg|store|NAME             prints one path, for shell scripts

  python kit.py test [light ...] [--quick]       the kit's own tests; what needs something missing is skipped and named. --card: also those that
                                                 need the graphics card; --one: one after the other
  python kit.py index                            after adding a tool: writes INDEX.md and index.json anew
"""

import ast
import concurrent.futures
import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tarfile
import textwrap
import time
import urllib.request
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
import moviekit as mk

ROOT = mk.ROOT
ORDER = ["start", "story", "camera", "light", "look", "things", "places", "nature", "people", "animals", "footage", "audio", "edit", "graphics", "cartoon", "check", "render", "browser", "ai-video", "publish"]


# ---- what the kit contains


def head(path):
    """the manual at the top of a tool, and its line "kit: key=value ..." """
    t = open(path, encoding="utf-8").read()
    line = re.search(r"(?m)^(?:#|//) kit: (.*)$", t)
    info = dict(q.split("=", 1) for q in line.group(1).split() if "=" in q) if line else {}
    if path.endswith(".py"):
        try:
            doc = ast.get_docstring(ast.parse(t), clean=False) or ""
        except SyntaxError as e:
            doc = "cannot be read: %s" % e
    else:
        rows = []
        for q in t.split("\n"):
            if q.startswith(("//", "#")) and not q.startswith("#!") and " kit: " not in q[:9]:
                rows.append(q.lstrip("/#").rstrip()[1:] if q.lstrip("/#").startswith(" ") else q.lstrip("/#").rstrip())
            elif rows and q.strip():
                break
        doc = "\n".join(rows)
    return doc, info


def first_sentence(doc):
    d = re.sub(r"\s+", " ", doc.strip())
    m = re.match(r"(.{20,260}?\.)(?: |$)", d)
    return (m.group(1) if m else d[:200]).rstrip(":")


def wishes(names):
    """tool -> the wishes and signs for which the tables of the guides name it ("| you want ... | use `tool` |")"""
    W = {}
    for p in sorted(glob.glob(ROOT + "/skills/*/SKILL.md") + glob.glob(ROOT + "/skills/*/references/*.md")):
        for l in open(p, encoding="utf-8"):
            if l.startswith("|") and "`" in l:
                cells = [c.strip() for c in l.strip().strip("|").split("|")]
                for i, c in enumerate(cells):
                    for n in {re.split(r"[ .(]", q)[0] for q in re.findall(r"`([^`]+)`", c)} & names:
                        W.setdefault(n, []).append(re.sub(r"[`*]|\]\([^)]*\)|\[", "", " ".join(cells[:i] or cells[i + 1:])))
    return {n: list(dict.fromkeys(w)) for n, w in W.items()}


def scan():
    """every tool of the kit, read from the files themselves"""
    out = []
    for s in ORDER:
        for p in sorted(glob.glob("%s/skills/%s/scripts/**/*" % (ROOT, s), recursive=True)):
            p = p.replace("\\", "/")
            if not p.endswith((".py", ".mjs", ".sh")) or "/src/" in p or os.path.basename(p).startswith("__"):
                continue
            doc, info = head(p)
            out.append(dict(name=os.path.splitext(os.path.basename(p))[0], skill=s, file=p[len(ROOT) + 1:], does=first_sentence(doc), runs=info.get("runs", "?"),
                            needs=[q for q in info.get("needs", "").split(",") if q], card=info.get("card", "no"), test=info.get("test", ""), sources=[q for q in info.get("from", "").split(",") if q]))
    W = wishes({t["name"] for t in out})
    for t in out:
        t["for"] = W.get(t["name"], [])
    return out


def tools():
    p = ROOT + "/index.json"
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else scan()


def named(name):
    """a tool, an example or a test by its name"""
    name = name.replace("\\", "/")
    if os.path.isfile(name):
        return os.path.abspath(name).replace("\\", "/")
    stem = os.path.splitext(os.path.basename(name))[0]
    hits = [p for sub in ("scripts", "scripts/*", "examples", "tests") for p in glob.glob("%s/skills/*/%s/%s.*" % (ROOT, sub, stem)) if p.endswith((".py", ".mjs", ".sh"))]
    if not hits:
        near = [t["name"] for t in tools() if stem[:4] in t["name"]]
        sys.exit("no tool called %s%s. Try: python kit.py find WORDS" % (name, " (near: %s)" % ", ".join(near[:8]) if near else ""))
    return hits[0].replace("\\", "/")


def index():
    """writes index.json and INDEX.md from the heads of the tools"""
    T = scan()
    json.dump(T, open(ROOT + "/index.json", "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    rows = ["# Every tool of the kit", "", "Written by `python kit.py index`; do not edit by hand. `python kit.py show NAME` prints the manual of a tool, `python kit.py find WORDS` searches tools, pages and outside projects.", "",
            "Runs in: **python** = basic environment, **torch**, **optics**, **voice** = environments of their own, **blender** = started with Blender, **module** = imported in a Blender script, **node**. Card: does it need an NVIDIA graphics card?", ""]
    for s in ORDER:
        own = [t for t in T if t["skill"] == s]
        if not own:
            continue
        rows += ["## %s  (`skills/%s`)" % (s, s), "", "| tool | what it does | runs in | card | needs |", "|---|---|---|---|---|"]
        rows += ["| [`%s`](%s) | %s | %s | %s | %s |" % (t["name"], t["file"], t["does"].replace("|", "/"), t["runs"], t["card"], ", ".join(t["needs"])) for t in own] + [""]
    open(ROOT + "/INDEX.md", "w", encoding="utf-8", newline="\n").write("\n".join(rows))
    bad = [t["file"] for t in T if t["runs"] == "?"]
    print("%d tools in INDEX.md%s" % (len(T), "; without a kit line: " + ", ".join(bad) if bad else ""))


# ---- finding


SMALL = set("a an the of in on to for with and or is it its that this how do does can i my me our your from by at as be are into out what which who when where there make makes made want need some like look looks should would get use using".split())
KIN = dict(claymation="clay handmade", stopmotion="stop-motion handmade", stop="stop-motion", lipsync="mouth", lip="mouth", beat="beats", thumbnail="cover", poster="cover", vertical="upright", shorts="upright cover", reels="upright cover", tiktok="upright cover", karaoke="lights words", slideshow="stills titles",
           explainer="graphics page", infographic="graphics graph", drawing="reference picture", html="page",
           chair="objects", table="objects", furniture="objects", cup="objects", mug="objects", bottle="objects", food="objects", photos="splats photos walk", fit="late", shots="shot cuts",
           grade="colour", grading="colour", color="colour", voiceover="voice narrator", narration="voice narrator", speech="voice", tts="voice narrator", sfx="sound", foley="sound", matchmove="camera clip", tracking="camera clip follow", solve="camera clip",
           hdri="sky", grass="lawn", dust="motes dust", pan="camera", dolly="camera", gimbal="handheld", shaky="handheld hand", shake="handheld hand", fabric="cloth", clothes="cloth", fur="hair", mocap="movement", motion="movement", animation="movement",
           upscale="enlarge", upscaling="enlarge", matting="cut", rotoscope="cut", splat="splats", nerf="splats photos", lidar="land scan", caustic="caustics", iphone="phone", android="phone", smartphone="phone", denoise="calm noise", flicker="flicker blink crawl",
           lut="film colour", grain="film grain", fake="gives away computer-made", cgi="gives away computer-made", plastic="gives away computer-made", realistic="real photos", photorealistic="real photos", rendering="render", walks="walk movement people", person="people",
           human="people", man="people", woman="people", actor="people", mute="silent", music="music", subtitle="captions", youtube="export", duration="time", long="time", slow="time", fast="time", blurry="sharp blur", blurred="sharp blur", noisy="noise", house="room", interior="room",
           exterior="garden street", city="city street", town="city street", forest="trees", tree="trees leaves", ocean="water", sea="water", river="water", mountain="land", dark="bright light", bright="light", lamp="lamps", exposure="exposure", lens="lens", compare="compare versions", version="versions")


def stem(w):
    w = w.lower()
    for e in ("ing", "es", "ed", "s"):
        if w.endswith(e) and len(w) - len(e) >= 3:
            return w[:-len(e)]
    return w


def words(text):
    return [stem(w) for w in re.findall(r"[A-Za-z0-9\-]+", text) if w.lower() not in SMALL]


def rank(ask, rows):
    """rows: (title, body, thing). Rare words count more than common ones, the title more than the text, a related word half"""
    raw = [w for w in re.findall(r"[A-Za-z0-9\-]+", ask.lower()) if w not in SMALL]
    docs = [(set(words(a)), set(words(b))) for a, b, _ in rows]
    n = max(2, len(docs))

    def worth(w):
        df = sum(w in a or w in b for a, b in docs)
        return 0 if not df else max(.35, math.log(n / df) / math.log(n))

    out = []
    terms = [(stem(w), [q for q in words(KIN.get(w, "")) if q != stem(w)]) for w in raw]
    weight = {q: worth(q) for w, kin in terms for q in (w, *kin)}
    for (a, b), row in zip(docs, rows):
        s = 0
        for w, kin in terms:
            own = weight[w] * (1.6 if w in a else 1 if w in b else 0)
            rel = max([weight[q] * (.9 if q in a else .55 if q in b else 0) for q in kin] or [0])
            s += max(own, rel)
        out.append((s / max(1, len(terms)), row[2]))
    return sorted(out, key=lambda q: -q[0])


def find(ask):
    if not words(ask):
        sys.exit("find what?  python kit.py find sun through a window")
    T = tools()
    print("TOOLS  (python kit.py show NAME)")
    for s, t in rank(ask, [(t["name"].replace("_", " ") + " " + t["skill"], t["does"] + " " + " ".join(t.get("for", [])), t) for t in T])[:7]:
        if s >= .16:
            print("  %-22s %-9s %s" % (t["name"], t["skill"], textwrap.shorten(t["does"], 130)))
    if {"objects"} & {k for w in re.findall(r"[a-z]+", ask.lower()) for k in KIN.get(w, "").split()}:
        print("  for ready things: python kit.py run library find WORD (needs the net); here already: library have WORD")
    pages = []
    for p in sorted(glob.glob(ROOT + "/skills/*/SKILL.md") + glob.glob(ROOT + "/skills/*/references/*.md") + glob.glob(ROOT + "/docs/*.md")):
        part, title, top = [], "", ""
        for l in open(p, encoding="utf-8").read().split("\n") + ["# "]:
            if l.startswith("#"):
                if part:
                    pages.append((top + " " + title, " ".join(part), (p.replace("\\", "/")[len(ROOT) + 1:], title)))
                part, title = [], l.strip("# ")
                top = top or title
            else:
                part.append(l)
    print("PAGES")
    for s, (p, h) in rank(ask, pages)[:6]:
        if s >= .2:
            print("  %s  >  %s" % (p, h))
    C = ROOT + "/resources/catalog.json"
    if os.path.exists(C):
        R = json.load(open(C, encoding="utf-8"))
        print("OUTSIDE PROJECTS  (resources/, nothing of them is in the kit)")
        for s, r in rank(ask, [(r["name"] + " " + r["category"], r["what"] + " " + r["use_for"], r) for r in R])[:7]:
            if s >= .2:
                print("  [%s] %-26s %s  (%s)  %s" % (r["verdict"], r["name"][:26], textwrap.shorten(r["what"], 90), r["licence"][:40], r["url"]))


# ---- running


def command(path, args):
    """the full command line for a tool, and what is missing for it"""
    doc, info = head(path)
    runs = info.get("runs", "python" if path.endswith(".py") else "node" if path.endswith(".mjs") else "bash")
    if not info and path.endswith(".py") and ("-P" in args or any(q.endswith(".blend") for q in args) or re.search(r"^\s*(import|from) bpy\b", open(path, encoding="utf-8", errors="replace").read(), re.M)):
        runs = "blender"                                    # a script of one's own without a kit line
    need = [n for n in info.get("needs", "").split(",") if n and not state(n)]
    if need:
        raise mk._missing(need[0])
    if runs in ("blender", "module"):
        cut = args.index("--") if "--" in args else len(args)
        before, after = args[:cut], args[cut + 1:]
        scene = [q for q in before if q.endswith(".blend")]
        rest = [q for q in before if q not in scene]
        threads = [] if "-t" in rest else ["-t", os.environ.get("MOVIEKIT_THREADS") or str(max(2, (os.cpu_count() or 8) - 4))]
        return [mk.tool("blender"), "-b", *scene, *([] if scene else ["--factory-startup"]), *threads, *rest, "-P", path, "--", *after]
    if runs == "node":
        return [mk.tool("node"), path, *args]
    if runs == "bash":
        return [shutil.which("bash") or "bash", path, *args]
    return [mk.python("base" if runs in ("python", "module-python") else runs), path, *args]


def run(args):
    cpu = "--cpu" in args[:1] or "--cpu" in args[1:] and not args[0].endswith((".py", ".mjs"))
    args = [q for q in args if q != "--cpu"] if cpu else args
    if len(args) > 1 and args[1] in ("--help", "-h"):
        return show(args[0])
    try:
        c = command(named(args[0]), args[1:])
    except mk.Missing as e:
        sys.exit(str(e))
    e = mk.child_env(cpu=cpu, PYTHONPATH=os.pathsep.join([ROOT + "/lib", *filter(None, [os.environ.get("PYTHONPATH")])]), NODE_PATH=mk.store("node-modules", must=False) + "/node_modules")
    sys.exit(subprocess.run(c, env=e).returncode)


# ---- what can be fetched


def size(n):
    n = float(n)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1000 or u == "GB":
            return ("%.0f %s" if n >= 10 or u == "B" else "%.1f %s") % (n, u)
        n /= 1000


def state(name):
    """is it there?"""
    d = mk.downloads().get(name)
    if d is None:
        return False
    if d.get("kind") == "env":
        return bool(mk.python(name.replace("env-", ""), must=False))
    if d.get("program"):
        return bool(mk.tool(name, must=False))
    p = mk.store(name, must=False)
    want = d.get("check")
    return os.path.exists(p + "/" + want if want else p) and (os.path.isfile(p) or bool(os.listdir(p)))


def listing(only=None):
    users = {}
    for t in tools():
        for n in t["needs"]:
            users.setdefault(n, set()).add(t["skill"])
    print("%-20s %-9s %-7s %-40s %s" % ("name", "size", "here?", "licence", "what, for which skills"))
    if not only:
        print("%-20s %-9s %-7s %-40s %s" % ("objects", "grows", "yes" if os.path.isdir(mk.objects()) else "-", "CC0, CC BY 4.0", "your library of 3D objects and surfaces, filled by `run library get`; one you have already: use objects FOLDER"))
    for d in mk.downloads().values():
        u = sorted(users.get(d["id"], set()) | set(d.get("skills", [])))
        if only and only not in u:
            continue
        print("%-20s %-9s %-7s %-40s %s" % (d["id"], d.get("size", "?"), "yes" if state(d["id"]) else "-", d.get("licence", "?")[:40], textwrap.shorten(d["what"], 95) + ("  [%s]" % ", ".join(u) if u else "")))


def download(url, path, sha=None, tries=4):
    """one file, goes on where it stopped; sha256 checked if known"""
    if os.path.exists(path) and (not sha or digest(path) == sha):
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    part, t0 = path + ".part", time.time()
    for k in range(tries):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        q = urllib.request.Request(url, headers={"User-Agent": "real-movie-kit", **({"Range": "bytes=%d-" % have} if have else {})})
        try:
            with urllib.request.urlopen(q, timeout=60) as r:
                if have and r.status != 206:
                    have = 0
                total = have + int(r.headers.get("Content-Length") or 0)
                with open(part, "ab" if have else "wb") as f:
                    last = 0
                    while True:
                        b = r.read(1 << 20)
                        if not b:
                            break
                        f.write(b)
                        have += len(b)
                        if time.time() - last > 10:
                            last = time.time()
                            print("  %s of %s" % (size(have), size(total) if total else "?"), flush=True)
            if total and have < total:
                raise OSError("the line broke at %s of %s" % (size(have), size(total)))
            break
        except Exception as e:
            if k == tries - 1:
                raise SystemExit("could not fetch %s: %s" % (url, e))
            time.sleep(3 * (k + 1))
    if sha and digest(part) != sha:
        os.remove(part)
        raise SystemExit("the checksum of %s is wrong; the file was thrown away. Do not use it; look at the maker's page." % url)
    os.replace(part, path)
    print("  %s, %.0f s%s" % (size(os.path.getsize(path)), time.time() - t0, ", checksum right" if sha else ", sha256 %s" % digest(path)))
    return path


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def unpack(path, folder, strip=0, only=None):
    """zip or tar into its own folder; nothing may land outside it"""
    os.makedirs(folder, exist_ok=True)
    root = os.path.realpath(folder)

    def target(name):
        parts = name.replace("\\", "/").split("/")[strip:]
        if not parts or not parts[-1] or only and not any("/".join(parts).startswith(o) for o in only):
            return None
        p = os.path.realpath(os.path.join(folder, *parts))
        if not p.startswith(root + os.sep):
            raise SystemExit("unsafe path in the archive: " + name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return p

    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                p = None if i.is_dir() else target(i.filename)
                if p:
                    with z.open(i) as a, open(p, "wb") as b:
                        shutil.copyfileobj(a, b)
                    if i.external_attr >> 16 & 0o111:
                        os.chmod(p, 0o755)
    else:
        with tarfile.open(path) as z:
            for i in z:
                p = target(i.name) if i.isfile() or i.issym() else None
                if p and i.isfile():
                    with z.extractfile(i) as a, open(p, "wb") as b:
                        shutil.copyfileobj(a, b)
                    os.chmod(p, i.mode & 0o755 | 0o600)
                elif p and not os.path.lexists(p) and not os.path.isabs(i.linkname) and ".." not in i.linkname:
                    os.symlink(i.linkname, p)


def sh(*c, **k):
    print("  >", " ".join(str(q) for q in c)[:200], flush=True)
    r = subprocess.run([str(q) for q in c], env=mk.child_env(), **k)
    if r.returncode:
        raise SystemExit("this step failed (%d). Read its words above; nothing later was done." % r.returncode)


def uv():
    """uv makes environments with the right Python version; found or installed for this user only"""
    for p in (mk.SETTINGS.get("programs", {}).get("uv"), shutil.which("uv"), mk.STORE + "/bin/uv/uv.exe", mk.STORE + "/bin/uv/uv"):
        if p and os.path.exists(p):
            return p
    return None


def platform():
    return "windows" if os.name == "nt" else "macos" if sys.platform == "darwin" else "linux"


def parts(d):
    """the files of one item for this system"""
    f = d.get("files", [])
    return f.get(platform(), []) if isinstance(f, dict) else f


def explain(d):
    print("\n%s  (%s)\n  what:     %s\n  licence:  %s\n  size:     %s\n  goes to:  %s" % (d["name"], d["id"], d["what"], d["licence"], d.get("size", "?"), mk.store(d["id"], must=False) if d.get("kind") != "env" else mk.STORE + "/env/" + d["id"][4:]))
    for f in parts(d):
        print("  from:     %s" % f["url"])
    if d.get("git"):
        print("  from:     %s  at commit %s" % (d["git"], d.get("commit", "?")[:12]))
    if d.get("packages"):
        print("  packages: %s" % " ".join(d["packages"])[:300])
    if d.get("note"):
        print("  note:     %s" % d["note"])
    if d.get("name_them"):
        print("  NAME IT:  %s" % d["name_them"])


def get(names, yes):
    D = mk.downloads()
    for n in names:
        if n not in D:
            sys.exit("unknown: %s. python kit.py list" % n)
    todo, seen = [], set()

    def add(n):
        if n in seen:
            return
        seen.add(n)
        for m in D[n].get("after", []):
            add(m)
        if not state(n):
            todo.append(n)

    for n in names:
        add(n)
    if not todo:
        print("already there: " + ", ".join(names))
        return
    for n in todo:
        explain(D[n])
    if not yes:
        print("\nNothing was fetched. Show this to your user (what, size, licence); after a yes:  python kit.py get %s --yes" % " ".join(names))
        sys.exit(3)
    for n in todo:
        d = D[n]
        print("\n== %s" % d["name"])
        if d.get("kind") == "by-hand":
            print(textwrap.indent(d["steps"], "  "))
            continue
        folder = mk.store(n, must=False)
        if d.get("kind") == "env":
            make_env(d)
        if d.get("git"):
            clone(d, folder)
        for f in parts(d):
            unpacked = f.get("unpack", f["url"].split("?")[0].endswith((".zip", ".tar.xz", ".tar.gz", ".tgz", ".tar.bz2")))
            if unpacked:
                p = download(f["url"], mk.temp("downloads") + "/" + f.get("as", f["url"].split("?")[0].split("/")[-1]), f.get("sha256"))
                unpack(p, folder + ("/" + f["into"] if f.get("into") else ""), f.get("strip", 0), f.get("only"))
                os.remove(p)
            else:
                download(f["url"], folder + "/" + f.get("as", f["url"].split("?")[0].split("/")[-1]), f.get("sha256"))
        for patch in d.get("patches", []):
            sh("git", "-C", folder, "apply", "--whitespace=nowarn", ROOT + "/" + patch)
        for step in d.get("then", []):
            c = [q.replace("{store}", mk.STORE).replace("{kit}", ROOT).replace("{folder}", folder) for q in step]
            c[0] = {"python": lambda: mk.python(), "torch": lambda: mk.python("torch"), "optics": lambda: mk.python("optics"), "blender": lambda: mk.tool("blender"), "node": lambda: mk.tool("node"), "npm": lambda: shutil.which("npm") or "npm"}.get(c[0], lambda: c[0])()
            sh(*c, cwd=folder if os.path.isdir(folder) else None)
        print("  done" if state(n) else "  done, but it does not look complete: %s" % folder)


def clone(d, folder):
    """one commit of a repository, only the folders that are used"""
    if os.path.isdir(folder + "/.git"):
        return
    os.makedirs(folder, exist_ok=True)
    sh("git", "-C", folder, "init", "-q")
    sh("git", "-C", folder, "remote", "add", "origin", d["git"])
    sh("git", "-C", folder, "config", "core.autocrlf", "false")
    if d.get("only"):
        sh("git", "-C", folder, "sparse-checkout", "set", "--no-cone", *d["only"])
    sh("git", "-C", folder, "fetch", "-q", "--depth", "1", *(["--filter=blob:none"] if d.get("only") else []), "origin", d["commit"])
    sh("git", "-C", folder, "checkout", "-q", "FETCH_HEAD")


def make_env(d):
    """a Python environment in the store, with exactly the versions that were tested"""
    name = d["id"][4:]
    folder, u = mk.STORE + "/env/" + name, uv()
    extra = [q.replace("{store}", mk.STORE) for q in d.get("options", [])]
    if u:
        sh(u, "venv", "--python", d["python"], folder)
        sh(u, "pip", "install", "--python", mk.python(name), *extra, *d["packages"])
        return
    v = "%d.%d" % sys.version_info[:2]
    if v not in d.get("also", [d["python"]]):
        sys.exit("this environment wants Python %s, this is %s. Install uv (https://docs.astral.sh/uv, MIT or Apache 2.0), it brings the right Python: then repeat." % (d["python"], v))
    sh(sys.executable, "-m", "venv", folder)
    sh(mk.python(name), "-m", "pip", "install", "-q", "--upgrade", "pip")
    sh(mk.python(name), "-m", "pip", "install", *extra, *d["packages"])


def save(**new):
    p = mk.settings_file()
    s = mk._read(p)
    for k, v in new.items():
        if isinstance(v, dict):
            s.setdefault(k, {}).update(v)
        else:
            s[k] = v
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(s, f, indent=1)
    mk.SETTINGS.clear()
    mk.SETTINGS.update(s)
    mk.STORE = mk._store()
    return p


def use(name, path):
    path = os.path.abspath(path).replace("\\", "/")
    if not os.path.exists(path):
        sys.exit("there is nothing at " + path)
    d = mk.downloads().get(name, {})
    if name.startswith("env-"):
        p = save(python={name[4:]: path})
    elif d.get("program") or name in ("ffmpeg", "ffprobe", "uv", "node"):
        p = save(programs={name: path})
    else:
        p = save(items={name: path})
    print("%s = %s   (in %s)%s" % (name, path, p, "" if name not in mk.downloads() or state(name) else "\n  but it does not look right: expected %s" % (d.get("check") or "a program")))


def setup(args):
    if "--store" in args:
        save(store=os.path.abspath(args[args.index("--store") + 1]).replace("\\", "/"))
    elif not mk.SETTINGS.get("store"):
        save(store=mk.STORE)
    os.makedirs(mk.STORE, exist_ok=True)
    free = shutil.disk_usage(mk.STORE).free
    print("store: %s  (%s free)\nsettings: %s" % (mk.STORE, size(free), mk.settings_file()))
    if not mk.tool("blender", must=False):
        for p in sorted(glob.glob("C:/Program Files/Blender Foundation/Blender*/blender.exe") + glob.glob("/Applications/Blender.app/Contents/MacOS/Blender") + glob.glob("/opt/blender*/blender"), reverse=True):
            print("found a Blender: %s\n  use it with:  python kit.py use blender \"%s\"   (tested with 4.5 LTS; other versions: run the tests first)" % (p, p))
    print("next: python kit.py get env-base blender        (shows sizes and licences first; --yes after your user has agreed)\nthen: python kit.py doctor")


def doctor():
    print("kit:      %s\nstore:    %s%s\nsettings: %s\n" % (ROOT, mk.STORE, "  (%s free)" % size(shutil.disk_usage(mk.STORE).free) if os.path.isdir(mk.STORE) else "  (not made yet: python kit.py setup)", mk.settings_file()))
    for n in ("blender", "ffmpeg", "node", "git", "uv"):
        p = uv() if n == "uv" else mk.tool(n, must=False)
        v = ""
        if p:
            try:
                out = subprocess.run([p, "-version" if n == "ffmpeg" else "--version"], capture_output=True, text=True, timeout=40, errors="replace").stdout.strip().split("\n")
                v = next((q for q in out if re.search(r"\d+\.\d+", q)), "")[:60]
            except Exception as e:
                v = "does not start: %s" % e
        print("  %-9s %s" % (n, "%s   %s" % (v, p) if p else "MISSING"))
    for e in ("base", "torch", "optics", "voice", "kimodo"):
        p = mk.python(e, must=False)
        print("  %-9s %s" % ("env-" + e, p or "-  " + mk.downloads().get("env-" + e, {}).get("what", "")))
    if shutil.which("nvidia-smi"):
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version", "--format=csv,noheader"], capture_output=True, text=True)
        print("  card      " + "; ".join(r.stdout.strip().split("\n")))
    else:
        print("  card      no NVIDIA card found; most tools work without one (see the column card in INDEX.md)")
    print("\nREADY TO USE, by skill:")
    for s in ORDER:
        own = [t for t in tools() if t["skill"] == s]
        if own:
            lack = {}
            for t in own:
                for n in t["needs"]:
                    if not state(n):
                        lack.setdefault(n, []).append(t["name"])
            base = [q for q in ("blender", "env-base") if any(t["runs"] in (("blender", "module") if q == "blender" else ("python",)) for t in own) and not (mk.tool("blender", must=False) if q == "blender" else mk.python("base", must=False))]
            print("  %-10s %2d tools  %s" % (s, len(own), "all ready" if not lack and not base else "missing " + "; ".join(base + ["%s (for %s)" % (k, ", ".join(v[:4])) for k, v in lack.items()])))


# ---- tests


def test(args):
    wrong = [q for q in args if q.startswith("-") and q not in ("--quick", "--card", "--one")]
    if wrong:
        sys.exit("test knows --quick, --card, --one and the names of skills or tests, not " + " ".join(wrong))
    quick = "--quick" in args
    only = [q for q in args if not q.startswith("--")]
    jobs = []
    for p in sorted(glob.glob(ROOT + "/skills/*/tests/test_*")):
        p = p.replace("\\", "/")
        s = p.split("/")[-3]
        if p.endswith((".py", ".mjs")) and (not only or s in only or os.path.splitext(os.path.basename(p))[0] in only):
            jobs.append((s, p))
    for t in scan():
        if t["test"].startswith("self") and (not only or t["skill"] in only or t["name"] in only):
            jobs.append((t["skill"], ROOT + "/" + t["file"]))

    def one(job):
        s, p = job
        doc, info = head(p)
        name = "%s/%s" % (s, os.path.basename(p))
        if quick and info.get("slow"):
            return name, "skipped", "slow (%s)" % info["slow"], 0
        if info.get("card") == "yes" and "--card" not in args:
            return name, "skipped", "needs the graphics card (--card)", 0
        extra = info["test"].split(":")[1:] if info.get("test", "").startswith("self") else []
        t0 = time.time()
        try:
            a = (["--"] if info.get("runs") in ("blender", "module") and extra else []) + extra
            r = subprocess.run(command(p, a), env=mk.child_env(cpu="--card" not in args, PYTHONPATH=os.pathsep.join([ROOT + "/lib", *filter(None, [os.environ.get("PYTHONPATH")])]), NODE_PATH=mk.store("node-modules", must=False) + "/node_modules"), capture_output=True, text=True, errors="replace", timeout=900)
        except mk.Missing as e:
            return name, "skipped", "needs " + str(e).split(" is not ")[0], 0
        except subprocess.TimeoutExpired:
            return name, "WRONG", "more than 15 minutes", time.time() - t0
        out = [q for q in (r.stdout + "\n" + r.stderr).split("\n") if q.strip()]
        good = any("ALL RIGHT" in q for q in out)
        why = next((q.strip() for q in reversed(out) if re.search(r"WRONG|BAD|Error|error:", q)), out[-1].strip() if out else "said nothing")
        return name, "right" if good else "WRONG", "" if good else why[:170], time.time() - t0

    many = 1 if "--one" in args else 2
    res = []
    with concurrent.futures.ThreadPoolExecutor(many) as ex:
        for r in ex.map(one, jobs):
            res.append(r)
            print("%-8s %-38s %4.0f s  %s" % (r[1], r[0], r[3], r[2]), flush=True)
    n = lambda k: sum(r[1] == k for r in res)
    print("\n%d right, %d wrong, %d skipped" % (n("right"), n("WRONG"), n("skipped")))
    sys.exit(1 if n("WRONG") else 0)


def show(name):
    p = named(name)
    doc, info = head(p)
    print("%s\n%s" % (p, "  ".join("%s=%s" % q for q in info.items())))
    for n in [q for q in info.get("needs", "").split(",") if q]:
        d = mk.downloads().get(n, {})
        print("  needs %s: %s" % (n, "is here" if state(n) else "NOT HERE  (%s, %s)  python kit.py get %s" % (d.get("size", "?"), d.get("licence", "?"), n)))
    print("\n" + doc.strip("\n"))


def main():
    a = sys.argv[1:]
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not a or a[0] in ("-h", "--help", "help"):
        return print(__doc__)
    c, a = a[0], a[1:]
    if c == "find":
        find(" ".join(a))
    elif c == "show" and a:
        show(a[0])
    elif c == "run" and a:
        run(a if a[0] != "--cpu" else [a[1], *a[2:], "--cpu"])
    elif c == "setup":
        setup(a)
    elif c == "doctor":
        doctor()
    elif c == "list":
        listing(a[0] if a else None)
    elif c == "get" and a:
        try:
            get([q for q in a if not q.startswith("--")], "--yes" in a)
        except mk.Missing as e:
            sys.exit(str(e))
    elif c == "use" and len(a) == 2:
        use(*a)
    elif c == "where" and a:
        n = a[0]
        try:
            print({"python": lambda: mk.python(a[1] if len(a) > 1 else "base"), "store": lambda: mk.STORE, "kit": lambda: ROOT, "temp": mk.temp}.get(n, lambda: mk.tool(n) if mk.downloads().get(n, {}).get("program") or n in ("ffmpeg", "node") else mk.store(n))())
        except mk.Missing as e:
            sys.exit(str(e))
    elif c == "test":
        test(a)
    elif c == "index":
        index()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
