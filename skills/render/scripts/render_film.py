"""Draws a long film on this computer without waste, every sixth picture first, and goes on after a crash or a stop.

For any .blend and any scene that is built by a script. It looks after the render for hours, so that nobody has to:
finished pictures are never drawn again, a picture gets its name only when it is complete, a program that crashes or
stands still is started again, an empty file ends it gently, and it says when the film will be ready. At the end every
picture is compared with its neighbours (picture_gate).

    python kit.py run render_film SCENE.blend OUT_FOLDER --gpu            all pictures of the scene, its own settings
    python kit.py run render_film build.py OUT_FOLDER --gpu --size 3840x2160 --samples 128      built by a script
    python kit.py run render_film build.py OUT_FOLDER --gpu --light 26,250,0,0,1.2,9 --moving Door,Lid
            as pure light (record, skill look), developed afterwards in seconds (develop): best for films. Height and
            compass of the sun; middle x,y,z and width in metres of all that throws a shadow into the picture.
            --light alone: no sun
    python kit.py run render_film --look OUT_FOLDER                       how far is it, when will it be ready?

Start it in the background; it ends by itself. Put empty files into OUT_FOLDER:
    pause    after the present picture the card is given free; delete the file and it goes on by itself
    stop     after the present picture it ends; the same command goes on later

    --frames 1-240     also 1-240:2 or 5,9,12-20; left out: the range of the scene
    --first 6,1        the order: every 6th picture, then all others
    --samples 128      --size 3840x2160; left out: as the scene says
    --as png           or png16, or exr = light and distance without the other files of record
    --gpu              the graphics card; without it the processor draws
    --cards 0,1        only these cards; with --programs 2 each program has a card of its own (better than both on one
                       picture)
    --programs 1       Blender programs side by side: 2 or 3 pay for small pictures; in 4K one keeps a card busy
    --memory 6         GB of main memory that must stay free: waits before a picture, then ends its program and waits
    --card-free 4      GB that must be free on the card before a program starts (with --gpu)
    --minutes 480      ends in time, before a picture that would not get ready
    --still 20         minutes without a picture that count as stuck
    --fresh 200        a new Blender after so many pictures: programs that change sets grow by about 0.5 GB for each
    --persist          Blender keeps the scene between two pictures: faster, but drops copies at random (see below)
    --freeze           keeps the built scene as OUT_FOLDER/frozen.blend and draws from that alone
    --mix              goes on although scene or settings have changed since the first picture
    --threads 8        --no-gate

Why it refuses a changed scene: pictures of two versions in one shot jump. Work on a copy, or take a new folder.
Why not --persist: in Blender 4.5 copies that share a mesh and carry a geometry-nodes modifier were missing in 17 of 50
pictures with it and in 0 of 31 without. Switch it on only after 50 pictures of this scene were compared both ways.
--freeze does not work for scenes that are moved by code of their own (frame handlers); it says so.
A program is never ended in the middle of its work on the card, unless it has stood still for --still minutes: twice a
driver error hit other programs in the second in which one was killed.

Other loops can use its rules: for f in render_film.turns(frames, folder, "%04d.png", until=..., room=6): ...
"""


# kit: runs=python needs=blender card=optional test=test_render_film from=gary-hometown-3d,headless-cinema

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

ME = os.path.abspath(__file__).replace("\\", "/")
WINDOWS = os.name == "nt"


def say(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def order(frames, first=(6, 1)):
    """every sixth picture, then the ones between: after a sixth of the time the whole film can be watched and judged"""
    out, seen = [], set()
    for k in [*first, 1]:
        for f in frames[:: max(1, int(k))]:
            if f not in seen:
                seen.add(f)
                out.append(f)
    return out


def name(kind):
    """how picture files are called: light as record.py does it, finished pictures as develop.py does"""
    return "f%04d.exr" if kind == "light" else "%04d.exr" if kind == "exr" else "%04d.png"


def done(out):
    """{number: time} of the finished pictures"""
    have = {}
    try:
        for q in os.scandir(out):
            m = re.fullmatch(r"f?(\d{4,6})\.(png|exr)", q.name)
            if m and q.stat().st_size:
                have[int(m.group(1))] = q.stat().st_mtime
    except OSError:
        pass
    return have


def in_work(out):
    """numbers of the pictures that some program draws at this moment"""
    return {int(re.search(r"\d+", q).group(0)) for q in os.listdir(out) if q.endswith(".lock")}


def swap(part, p):
    """the finished file gets its name; a virus scanner may still hold it for a moment"""
    for k in range(20):
        try:
            return os.replace(part, p)
        except PermissionError:
            time.sleep(0.25)
    os.replace(part, p)


def alive(pid):
    if not pid:
        return False
    if WINDOWS:
        import ctypes

        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, 0, int(pid))
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def memory():
    """GB of main memory that programs can still get (reserve, not only what looks free), None if unknown"""
    try:
        if WINDOWS:
            import ctypes

            class M(ctypes.Structure):
                _fields_ = [("n", ctypes.c_ulong),
                    ("load", ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ("tp", "ap", "tc", "ac", "tv", "av",
                        "ae")]

            m = M()
            m.n = ctypes.sizeof(M)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ac / 2**30
        with open("/proc/meminfo") as f:
            t = dict(q.split(":") for q in f.read().splitlines() if ":" in q)
        return (int(t["MemAvailable"].split()[0]) + int(t.get("SwapFree", "0 kB").split()[0])) / 2**20
    except (OSError, KeyError, ValueError):
        return None


def card_free():
    """GB free on each NVIDIA card, [] if there is none"""
    try:
        t = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20).stdout
        return [float(q) / 1024 for q in t.split()]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


# ---- inside Blender


def device(scene, gpu):
    """switches the processor or all cards of the best kind on; Blender without its preferences draws on the processor and says nothing"""
    import bpy

    if scene.render.engine != "CYCLES":
        return scene.render.engine
    c = scene.cycles
    if not gpu:
        c.device = "CPU"
        c.denoising_use_gpu = False
        return "processor"
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            p.compute_device_type = kind
        except TypeError:
            continue  # not built into this Blender
        p.get_devices()
        own = [d for d in p.devices if d.type == kind]
        if own:
            for d in p.devices:
                d.use = d.type == kind
            c.device = "GPU"
            c.denoising_use_gpu = True
            return "%s: %s" % (kind, ", ".join(d.name for d in own))
    raise SystemExit("RENDER there is no graphics card that Blender can use: leave --gpu out")


def turns(frames, out, pattern, until=0, room=0, fresh=0, parent=0, persist=False, scene=None):
    """Gives the next picture that is to be drawn, one after the other, and keeps all the rules between two pictures: the files
    pause and stop, the time limit, free memory, one program a picture. Made for every loop that asks `for f in turns(...)`."""
    n, took = 0, []
    for f in frames:
        p = os.path.join(out, pattern % f)
        if os.path.exists(p) and os.path.getsize(p):
            continue
        for q in ("stop", "pause"):
            if os.path.exists(os.path.join(out, q)):
                return print("RENDER " + q, flush=True)
        if parent and not alive(parent):
            return print("RENDER the program that looks after this one is gone", flush=True)
        if fresh and n >= fresh:
            return print("RENDER fresh", flush=True)
        if until and time.time() + (sum(took) / len(took) if took else 0) > until:
            return print("RENDER time", flush=True)
        t, free = time.time(), memory() if room else None
        while free is not None and free < room:
            if time.time() - t > 120:
                return print("RENDER memory", flush=True)
            time.sleep(5)
            free = memory()
        lock = p + ".lock"
        try:
            with open(lock, encoding="utf-8") as q:
                pid, where = q.read().split("\n")[:2]
            if where == _computer() and not alive(int(pid)) or time.time() - os.path.getmtime(lock) > 7200:
                os.remove(lock)  # left behind by a program that is gone
        except (OSError, ValueError):
            pass
        try:
            with open(lock, "x", encoding="utf-8") as q:
                q.write("%d\n%s\n" % (os.getpid(), _computer()))
        except FileExistsError:
            continue  # another program draws it
        if scene is not None:
            scene.render.use_persistent_data = persist  # here, because record.film() switches it on
        t = time.time()
        try:
            yield f
        finally:
            try:
                os.remove(lock)
            except OSError:
                pass
        if os.path.exists(p):
            n += 1
            took = (took + [time.time() - t])[-12:]
            print("DREW %d %.1f s" % (f, took[-1]), flush=True)
    print("RENDER through", flush=True)


def _computer():
    import platform

    return platform.node()


def film(scene, out, kind, frames):
    """finished pictures, or light with distance, each under its name only when it is complete"""
    import bpy

    r, i = scene.render, scene.render.image_settings
    if kind == "exr":
        for v in scene.view_layers:
            v.use_pass_z = True
        i.file_format, i.color_depth, i.exr_codec = "OPEN_EXR_MULTILAYER", "16", "ZIP"
    else:
        i.file_format, i.color_mode, i.color_depth = "PNG", "RGBA" if r.film_transparent else "RGB", "16" if kind == "png16" else "8"
        i.compression = 15
    r.use_file_extension = True
    for f in frames:
        p = os.path.join(out, name(kind) % f)
        part = p[:-4] + "_part" + p[-4:]
        scene.frame_set(f)
        r.filepath = part
        bpy.ops.render.render(write_still=True)
        swap(part, p)


def inside(job):
    """what Blender does: read the job, set the scene, draw"""
    import bpy

    t0, out = time.time(), job["out"]
    s = bpy.context.scene
    r = s.render
    if job["task"] == "freeze":
        return frozen(job["to"])
    os.makedirs(out, exist_ok=True)
    if job.get("size"):
        r.resolution_x, r.resolution_y, r.resolution_percentage = *job["size"], 100
    if job.get("samples") and r.engine == "CYCLES":
        s.cycles.samples = job["samples"]
    r.use_persistent_data = bool(job.get("persist"))
    drawn_by = device(s, job.get("gpu"))
    whole = list(range(s.frame_start, s.frame_end + 1))
    F = job.get("frames") or whole
    kind, film_file = job["kind"], os.path.join(out, "film.json")
    d = moviekit._read(film_file)
    d.update(token=job.get("token", ""), frames=F, scene=[whole[0], whole[-1]], width=r.resolution_x * r.resolution_percentage // 100, height=r.resolution_y * r.resolution_percentage // 100, fps=r.fps / r.fps_base, kind=kind,
             samples=s.cycles.samples if r.engine == "CYCLES" else None, drawn_by=drawn_by, blender=bpy.app.version_string)
    part = film_file + ".%d" % os.getpid()
    with open(part, "w", encoding="utf-8", newline="\n") as q:
        json.dump(d, q, indent=1)
    swap(part, film_file)
    print("RENDER %d pictures of %d x %d, drawn by %s, scene ready after %.0f s" % (len(F), d["width"], d["height"],
            drawn_by, time.time() - t0), flush=True)
    if kind == "light" and not job.get("begun") and not os.path.exists(os.path.join(out, "light.json")):
        import record

        record.start(s, out, sun=job.get("sun"), around=job.get("around") or ((0, 0, 1.2), 10), frames=F,
            moving=job.get("moving") or ())
    if job["task"] == "ask":
        return
    todo = [f for f in order(F, job["first"]) if f not in job.get("leave", [])]
    T = turns(todo, out, name(kind), job.get("until", 0), job.get("memory", 0), job.get("fresh", 0),
        job.get("parent", 0), bool(job.get("persist")), s)
    if kind == "light":
        import record

        record.film(s, out, frames=T, samples=job.get("samples") or s.cycles.samples, gpu=bool(job.get("gpu")))
    else:
        film(s, out, kind, T)


def frozen(to):
    """saves the scene as it stands with every path made absolute; refuses when code of its own moves it"""
    import bpy

    own = [h for q in ("frame_change_pre", "frame_change_post", "depsgraph_update_pre", "depsgraph_update_post",
            "render_pre") for h in getattr(bpy.app.handlers, q)]
    if own:
        print(
            "RENDER this scene is moved by code of its own (%s): it cannot be frozen, leave --freeze out" % ", ".join(
                sorted({h.__name__ for h in own})), flush=True)
        os._exit(7)
    bpy.ops.file.make_paths_absolute()
    bpy.ops.wm.save_as_mainfile(filepath=to, copy=True, compress=True)
    print("RENDER frozen:", to, flush=True)


# ---- outside: looks after the programs


def blender(sources, job, threads=0, cards=None, extra=()):
    """the command line and the surroundings for one Blender that does this job"""
    scene = [q for q in sources if q.endswith(".blend")]
    scripts = [x for q in sources if not q.endswith(".blend") for x in ("-P", q)]
    c = [moviekit.tool("blender"), "-b", *scene, *([] if scene else ["--factory-startup"]),
        *(["-t", str(threads)] if threads else []), "--python-exit-code", "1", *scripts, *extra, "-P", ME, "--", job]
    e = moviekit.child_env()
    if cards:
        e.update(CUDA_VISIBLE_DEVICES=cards, CUDA_DEVICE_ORDER="PCI_BUS_ID")  # numbered as nvidia-smi does it
    return c, e


def start(c, e, log):
    """a program with low priority whose words go into a file"""
    low = dict(creationflags=0x4000) if WINDOWS else dict(preexec_fn=lambda: os.nice(10))
    with open(log, "ab") as f:
        return subprocess.Popen(c, env=e, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **low)


def finger(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def same_film(out, sources, settings, mix, keep_scene=False):
    """pictures of two versions in one folder jump: refuses, unless nothing has been drawn yet or --mix. keep_scene: it is
    frozen already, later changes of the script do not matter. Returns the numbers of the whole scene if they are known"""
    p = os.path.join(out, "film.json")
    d = moviekit._read(p)
    was = d.get("made_from")
    now = dict(sources=was["sources"] if was and keep_scene else {os.path.basename(q): finger(q) for q in sources},
        settings=settings)
    if was and was != now and done(out) and not mix:
        diff = [k for k in {*was["sources"], *now["sources"]} if was["sources"].get(k) != now["sources"].get(k)]
        diff += ["--%s %s (was %s)" % (k, settings.get(k),
                was["settings"].get(k)) for k in settings if settings.get(k) != was["settings"].get(k)]
        sys.exit(
            "RENDER %d pictures in %s were made before this changed: %s\n  Pictures of two versions jump inside a shot. Take a new folder, or move the pictures away, or --mix." % (
                len(done(out)), out, ", ".join(diff)))
    known = d.get("scene") if was and was["sources"] == now["sources"] else None
    d["made_from"] = now
    with open(p, "w", encoding="utf-8", newline="\n") as q:
        json.dump(d, q, indent=1)
    return list(range(known[0], known[1] + 1)) if known else None


def clock(seconds):
    t = time.time() + seconds
    return time.strftime("%H:%M" if seconds < 64800 else "%a %H:%M", time.localtime(t))


def span(seconds):
    return "%.0f s" % seconds if seconds < 90 else "%.0f min" % (seconds / 60) if seconds < 5400 else "%.1f h" % (
        seconds / 3600)


def pace(times):
    """seconds from picture to picture, out of the last 20; breaks of more than five times the usual are left out"""
    t = sorted(times)[-21:]
    if len(t) < 2:
        return None
    g = sorted(b - a for a, b in zip(t, t[1:]))
    usual = g[len(g) // 2]
    g = [q for q in g if q <= 5 * usual + 1]
    return sum(g) / len(g)


def look(out):
    """the state of a folder, for somebody else who wants to know"""
    d, have = moviekit._read(os.path.join(out, "film.json")), done(out)
    F = d.get("frames") or []
    left = [f for f in F if f not in have]
    v = pace(have.values())
    last = time.time() - max(have.values()) if have else None
    drawing = len(in_work(out))
    try:
        with open(os.path.join(out, "share.run"), encoding="utf-8") as q:
            pid, where = q.read().split("\n")[:2]
        drawing = drawing or int(where != _computer() or alive(int(pid)))  # farm_share looks after it
    except (OSError, ValueError):
        pass
    print("RENDER %s: %d of %d pictures%s%s%s" % (out, len(have), len(F), ", last one %s ago" % span(last) if have else "", ", %s each" % span(v) if v else "",
          ", ready about %s (in %s)" % (clock(len(left) * v), span(len(left) * v)) if left and v and drawing else ""))
    for q in ("pause", "stop"):
        if os.path.exists(os.path.join(out, q)):
            print("RENDER the file %s lies there" % q)
    print("RENDER %s" % ("all there" if F and not left else "it is being drawn" if drawing else "nobody draws now"))


def parse(argv):
    p = argparse.ArgumentParser(prog="render_film", description="python kit.py show render_film")
    p.add_argument("what", nargs="+", help="SCENE.blend or build.py [more.py], then OUT_FOLDER")
    p.add_argument("--look", action="store_true")
    p.add_argument("--frames")
    p.add_argument("--first", default="6,1")
    p.add_argument("--samples", type=int)
    p.add_argument("--size")
    p.add_argument("--as", dest="kind", choices=("png", "png16", "exr"), default="png")
    p.add_argument("--light", nargs="?", const="", default=None)
    p.add_argument("--moving", default="")
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--cards")
    p.add_argument("--programs", type=int, default=1)
    p.add_argument("--memory", type=float, default=6)
    p.add_argument("--card-free", type=float, default=4)
    p.add_argument("--minutes", type=float, default=0)
    p.add_argument("--still", type=float, default=20)
    p.add_argument("--fresh", type=int, default=0)
    p.add_argument("--persist", action="store_true")
    p.add_argument("--freeze", action="store_true")
    p.add_argument("--mix", action="store_true")
    p.add_argument("--threads", type=int, default=0)
    p.add_argument("--no-gate", action="store_true")
    a = p.parse_args(argv)
    if a.look:
        return a
    if len(a.what) < 2:
        p.error("SCENE.blend (or build.py) and OUT_FOLDER are needed")
    *a.sources, a.out = [os.path.abspath(q).replace("\\", "/") for q in a.what]
    for q in a.sources:
        if not os.path.isfile(q) or not q.endswith((".blend", ".py")):
            p.error("no scene and no script: " + q)
    a.first = [int(q) for q in a.first.split(",")]
    a.size = [int(q) for q in a.size.lower().split("x")] if a.size else None
    import picture_gate

    a.frames = picture_gate.numbers(a.frames) if a.frames else None
    a.sun = a.around = None
    if a.light is not None:
        a.kind, v = "light", [float(q) for q in a.light.split(",") if q.strip()]
        if len(v) not in (0, 2, 6):
            p.error("--light HEIGHT,COMPASS or HEIGHT,COMPASS,X,Y,Z,WIDTH")
        a.sun = v[:2] or None
        a.around = [v[2:5], v[5]] if len(v) == 6 else None
    return a


def job_of(a, **more):
    """everything a program inside Blender has to know"""
    keys = ("out", "kind", "frames", "first", "samples", "size", "gpu", "persist", "fresh", "memory", "sun", "around")
    return {**{k: getattr(a, k) for k in keys}, "task": "film", "moving": [q for q in a.moving.split(",") if q],
        "parent": os.getpid(), **more}


def freeze(a, to):
    """builds the scene once and keeps it as a file of its own; its path, or ends with the reason"""
    log = os.path.join(a.out, "freeze.txt")
    j = os.path.join(a.out, "freeze.json")
    with open(j, "w", encoding="utf-8") as q:
        json.dump(dict(task="freeze", out=a.out, to=to), q)
    c, e = blender(a.sources, j, a.threads)
    e["CUDA_VISIBLE_DEVICES"] = "-1"
    code = start(c, e, log).wait()
    os.remove(j)
    if code or not os.path.exists(to):
        sys.exit("RENDER the scene could not be frozen; the last words of Blender (%s):\n%s" % (log, tail(log)))
    os.remove(log)
    return to


def tail(path, n=12):
    try:
        t = open(path, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return ""
    return "\n".join("  " + q for q in [q for q in t if q.strip()][-n:])


def watch(a):
    os.makedirs(a.out, exist_ok=True)
    here = lambda q: os.path.exists(os.path.join(a.out, q))
    if here("stop"):
        os.remove(os.path.join(a.out, "stop"))  # the order of last time; whoever starts again means it
    to = os.path.join(a.out, "frozen.blend").replace("\\", "/")
    cold = a.freeze and os.path.exists(to) and bool(done(a.out))
    F = same_film(a.out, a.sources, dict(size=a.size, samples=a.samples, kind=a.kind, light=a.light), a.mix, cold)
    F = a.frames or F
    if a.freeze:
        if not cold:
            freeze(a, to)
            say("the scene is frozen: %s (%.1f MB)" % (to, os.path.getsize(to) / 1e6))
        a.sources = [to]
    until = time.time() + 60 * a.minutes if a.minutes else 0
    P = [dict(k=k, run=None, tries=0) for k in range(max(1, a.programs))]
    begin, first, leave, blame, told, paused, why = time.time(), set(done(a.out)), [], {}, (0, 0), False, ""
    newest, token = time.time(), "%d %.3f" % (os.getpid(), time.time())
    if first:
        say("%d pictures are there already, they stay" % len(first))
    while True:
        if F is None:  # the first program says how many pictures the scene has
            d = moviekit._read(os.path.join(a.out, "film.json"))
            F = d["frames"] if d.get("token") == token else None
        have = done(a.out)
        new = {f: t for f, t in have.items() if f not in first}
        left = [f for f in F or [] if f not in have and f not in leave]
        newest = max([newest, *new.values()])
        for p in P:
            if p["run"] is not None and p["run"].poll() is not None:
                why = ended(a, p, blame, leave) or why
        running = [p for p in P if p["run"]]
        if F and not left and not running:
            break
        if why or here("stop") or until and time.time() > until:
            why = why or ("stop" if here("stop") else "time")
            if not running:
                break
        elif here("pause"):
            newest = time.time()
            if not paused and not running:
                paused = True
                say("PAUSED: memory and card are free. Delete %s/pause and it goes on" % a.out)
        else:
            if paused:
                paused = False
                say("going on")
            idle = F is None or set(left) - in_work(a.out)
            for p in P:
                # one after the other: what the program before takes of the card shows only after a while
                if p["run"] is None and idle and time.time() > p.get("wait",
                    0) and not (a.gpu and any(time.time() - q["at"] < 30 for q in P if q["run"])):
                    launch(a, p, until, leave, token)
                if F is None:
                    break
        # stuck: no picture for a long time. The first one may take three times as long, the scene has to be built
        v = pace(new.values())
        limit = max(60 * a.still, 5 * (v or 0)) * (1 if new else 3)
        if running and time.time() - max(newest, *(p["at"] for p in running)) > limit:
            say(
                "no new picture for %s: the programs are ended and started again. A full card makes everything crawl without an error: look at nvidia-smi" % span(
                    limit))
            for p in running:
                p["run"].kill()
                p["run"].wait()
            newest = time.time()
        if F and len(new) > told[0] and (len(new) in (1, 2, 5) or len(new) - told[0] >= max(1,
                len(F) // 20) or time.time() - told[1] > 600):
            told = len(new), time.time()
            m = memory()
            say("%d of %d pictures%s%s" % (len(set(F) & set(have)), len(F),
                    ", %s each, ready about %s (in %s)" % (span(v), clock(v * len(left)),
                        span(v * len(left))) if v and left else "",
                    ", only %.0f GB of main memory can be reserved" % m if m and m < 2 * a.memory else ""))
        time.sleep(0.3 if time.time() - begin < 60 else 3)
    return finish(a, F or [], first, leave, why, begin)


def ended(a, p, blame, leave):
    """a program has ended: as ordered, or did it crash, and at which picture? Returns a reason to end everything, or ''"""
    code, words = p["run"].returncode, tail(p["log"], 30)
    p["run"] = None
    n = len(set(done(a.out)) - p["had"])
    order_ = (re.findall(r"RENDER (through|stop|pause|fresh|time|memory)\b", words) or [""])[-1]
    at = [int(q) for q in p["locks"]()]
    if order_ == "memory":
        say("main memory is short (%.1f GB can be reserved, %g wanted): the program has ended, waiting" % (memory()
                or 0, a.memory))
        p["wait"] = time.time() + 30
    if order_ or code == 0 and n:
        p["tries"] = 0
        return ""
    p["tries"] = 0 if n else p["tries"] + 1
    say("a program has ended with code %s after %d pictures%s; its last words (%s):\n%s" % (code, n,
            ", while drawing picture %d" % at[0] if at else "", p["log"], tail(p["log"], 8)))
    for f in at:
        blame[f] = blame.get(f, 0) + 1
        if blame[f] >= 2:
            leave.append(f)
            p["tries"] = 0
            say("picture %d has ended a program twice: it is left out, the others go on" % f)
    if not n and not at and "Traceback" in words:
        return "an error in the scene script"
    return "three programs one after the other ended without a picture" if p["tries"] >= 3 else ""


def finish(a, F, first, leave, why, begin):
    """tidies up, compares every picture with its neighbours, says what is missing. Returns the exit code"""
    for q in os.listdir(a.out):
        if q == "stop" or re.fullmatch(r"f?\d+_part\.(png|exr)|job_\d+\.json", q):
            os.remove(os.path.join(a.out, q))
    have = done(a.out)
    left = [f for f in F if f not in have]
    say("END: %d of %d pictures are there, %d of them drawn now in %s%s" % (len(set(F) & set(have)), len(F), len(set(have) - first), span(time.time() - begin),
        "" if F and not left else "; ended by: " + why if why else "; left out: " + ", ".join(map(str, leave))))
    if left or not F:
        say("the same command goes on with the missing ones")
        return 3 if why in ("stop", "time") else 1
    if not a.no_gate and len(have) >= 5:
        import picture_gate

        bad = picture_gate.check(a.out, set(F))
        for f, q in bad.items():
            say("LOOK AT picture %d: %s" % (f, q))
        say("every picture was compared with its neighbours: %s" % ("nothing stands out" if not bad
                else "%d stand out. Is it meant? If not: picture_gate %s --aside, then this command again" % (
                    len(bad), a.out)))
    if a.kind == "light":
        say("next: python kit.py run develop %s OUT.mp4 --camera" % a.out)
    return 0


def launch(a, p, until, leave, token=""):
    """starts one Blender, if there is room for it"""
    if a.gpu and a.card_free:
        f = card_free()
        own = [f[int(q)] for q in a.cards.split(",") if q.isdigit() and int(q) < len(f)] if a.cards else f
        if own and max(own) < a.card_free:
            if time.time() - p.get("said", 0) > 600:
                p["said"] = time.time()
                say(
                    "only %.1f GB are free on the card, %g wanted: waiting. Whose programs are these? (nvidia-smi)" % (
                        max(own), a.card_free))
            p["wait"] = time.time() + 20
            return
    m = memory()
    if m is not None and m < a.memory:
        if time.time() - p.get("said", 0) > 600:
            p["said"] = time.time()
            say("only %.1f GB of main memory can be reserved, %g wanted: waiting" % (m, a.memory))
        p["wait"] = time.time() + 20
        return
    j = os.path.join(a.out, "job_%d.json" % p["k"])
    with open(j, "w", encoding="utf-8") as q:
        json.dump(job_of(a, until=until, leave=leave, token=token), q)
    p["log"] = os.path.join(a.out, "log_%d.txt" % p["k"]).replace("\\", "/")
    if os.path.exists(p["log"]):
        swap(p["log"], p["log"][:-4] + "_before.txt")
    cards = a.cards.split(",") if a.cards else []
    # several programs and several cards: each program has a card of its own
    c, e = blender(a.sources, j, a.threads, cards[p["k"] % len(cards)] if cards and a.programs > 1 else a.cards)
    p["had"], p["at"], p["run"] = set(done(a.out)), time.time(), start(c, e, p["log"])
    pid = p["run"].pid

    def locks():
        """pictures that this program was drawing when it ended; their locks are taken away"""
        mine = []
        for q in os.listdir(a.out):
            if q.endswith(".lock"):
                try:
                    with open(os.path.join(a.out, q), encoding="utf-8") as h:
                        t = h.read().split("\n")
                    if int(t[0]) == pid and t[1] == _computer():
                        os.remove(os.path.join(a.out, q))
                        mine.append(re.search(r"\d+", q).group(0))
                except (OSError, ValueError, IndexError):
                    pass
        return mine

    p["locks"] = locks


def main():
    a = parse(sys.argv[1:])
    if a.look:
        return look(a.what[0])
    sys.exit(watch(a))


if __name__ == "__main__":
    # this file is also what Blender runs; on another computer the job comes with the surroundings
    if "bpy" in sys.modules:
        inside(json.loads(os.environ["RENDER_JOB"]) if sys.argv[-1] == "surroundings"
            else moviekit._read(sys.argv[sys.argv.index("--") + 1]))
    else:
        main()
