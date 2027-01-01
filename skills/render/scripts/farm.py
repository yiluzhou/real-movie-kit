"""Runs commands on the other computers of a home network, sends files there, looks at jobs, stops them, gets results.

The other computer needs Blender and an SSH server that lets this one in with a key; nothing else is installed there.
All its files lie in one folder. farm_share.py builds on this and lets several computers draw one film. How to set a
computer up: references/farm.md. Passwords are never asked for and never stored: a key is the only way in.

    python kit.py run farm                               all computers at a glance: cards, memory, heat, jobs
    python kit.py run farm add attic --address 192.0.2.10 --user me --system windows --folder C:/movie-farm --cards 0,1
    python kit.py run farm prepare attic [--send-blender]        first time: makes the folder, brings the tools over,
                                                         compares the versions of Blender. --send-blender: the
                                                         portable Blender of this computer as well (900 MB)
    python kit.py run farm send attic FILE FOLDER ...    only what is new or changed there
    python kit.py run farm run attic NAME [--hours 12] [--wait 60] -- COMMAND ...        starts a job
    python kit.py run farm look attic NAME [LINES]       how it is, and its last words
    python kit.py run farm stop attic NAME               ends a job with everything it started (see below)
    python kit.py run farm fetch attic NAME_IN_OUT ... TO_FOLDER                         results come back
    python kit.py run farm tidy attic [--out]            takes jobs, scratch files and scheduled tasks away

In COMMAND {blender} {python} {files} {kit} {out} {folder} are the places there ({python} = the one inside Blender); a
path of this computer becomes its place there, for example

    python kit.py run farm send attic D:/film/shot.blend
    python kit.py run farm run attic still --wait 300 -- {blender} -b D:/film/shot.blend -o {out}/still_ -f 12

Settings (settings.local.json, "farm"), written by add: {"attic": {"address": ..., "user": ..., "system":
"windows|linux|macos", "folder": ..., "cards": [0, 1], and if needed
    "blender"    its path there; otherwise FOLDER/blender         "python"   otherwise the one inside Blender
    "cleans"     false: its cards cannot clean noise (GTX 10 and older); --cannot-clean
    "spare"      a second address of the same computer, tried when the first does not answer
    "out"        a network drive as jobs there see it             "out_here" the same folder seen from here
    "extra"      more arguments for its Blender, a list           "threads"  for its processor}}
"here" is always this computer itself.

Where a file lies there: FOLDER/files/ and then its full path here (D:/film/shot.blend -> files/D/film/shot.blend), so
paths relative to a scene fit by themselves and farm_remap.py can turn all others.
stop ends a program at once. Do that only when it hangs: twice a driver error hit other programs on the same card in the
second in which one was killed. Drawing programs of this kit end gently when a file called stop lies beside their
pictures; farm_share does it that way.

Tested as a whole on one computer with a made-up second one (a local folder). The ways over SSH and the scheduled tasks
come from a version that served three Windows computers for two films; in this general form they are NOT tested, neither
are Linux and macOS.
"""



# kit: runs=python card=no test=test_farm

import glob
import json
import os
import re
import socket
import subprocess
import sys
import tarfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

WINDOWS = os.name == "nt"
SYSTEM = "windows" if WINDOWS else "macos" if sys.platform == "darwin" else "linux"
# what a drawing program needs of this kit
TOOLS = ["lib/moviekit.py", "setup/downloads.json", "skills/look/scripts/record.py"]


class Trouble(RuntimeError):
    """a computer that does not answer, or says no"""


def slash(p):
    return p.replace("\\", "/")


def name_ok(n):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", n):
        raise SystemExit("FARM a name has only letters, digits, - and _: " + n)
    return n


def reach(address, port=22):
    try:
        socket.create_connection((address, port), 4).close()
        return True
    except OSError:
        return False


class PC:
    """one computer. copy: files have to be brought there; here: it is this computer and nothing has to be copied"""

    def __init__(self, name, d):
        self.name = name
        self.address = d.get("address", "local")
        self.local = self.address == "local"
        self.here = self.local and not d.get("copy")
        self.system = d.get("system", SYSTEM)
        self.folder = slash(d.get("folder") or moviekit.STORE + "/farm/" + name).rstrip("/")
        if not self.local and re.search(r"[\s\"'&|;<>^%$]", self.folder):
            raise SystemExit("FARM the folder of %s must not have blanks or special signs in its name: %s" % (name,
                    self.folder))
        self.user, self.spare, self.port = d.get("user"), d.get("spare"), int(d.get("port", 22))
        self.cards, self.cleans = [str(q) for q in d.get("cards", [])], d.get("cleans", True)
        self.extra, self.env, self.threads = d.get("extra", []), d.get("env", {}), d.get("threads", 0)
        self.blender = slash(d.get("blender")
            or (moviekit.tool("blender") if self.local else self.folder + "/blender/"
                + ("blender.exe" if self.system == "windows" else "blender")))
        self.python = d.get("python") or (slash(sys.executable) if self.local else self.inner_python())
        if d.get("out") and not d.get("out_here"):
            raise SystemExit("FARM %s writes to %s: say with out_here how this computer sees that folder" % (name,
                    d["out"]))
        self.out = slash(d.get("out") or self.folder + "/out").rstrip("/")
        # where this computer sees the results directly, without fetching them
        self.out_here = slash(d["out_here"]).rstrip("/") if d.get("out_here") else self.out if self.here else None
        self.kit = moviekit.ROOT if self.here else self.folder + "/kit"
        self.asked = None

    def inner_python(self):
        """the Python inside Blender over there; the version folder has the same name as in the Blender here"""
        here = os.path.dirname(moviekit.tool("blender"))
        v = [os.path.basename(os.path.dirname(os.path.dirname(q)))
            for q in glob.glob(here + "/[0-9].[0-9]*/python/bin")
            + glob.glob(here + "/../Resources/[0-9].[0-9]*/python/bin")]
        if not v:
            raise Trouble(
                "the version of the Blender here is not clear; give \"python\" for %s in the settings" % self.name)
        d = os.path.dirname(self.blender)
        if self.system == "windows":
            return "%s/%s/python/bin/python.exe" % (d, v[0])
        return "%s/%s/python/bin/python3.11" % (d + "/../Resources" if self.system == "macos" else d, v[0])

    def place(self, path):
        """where a file of this computer lies there"""
        p = slash(os.path.abspath(path))
        return p if self.here else self.folder + "/" + self.inside(p)

    def inside(self, path):
        """the same, seen from the folder of the farm"""
        p = slash(os.path.abspath(path))
        return "files/" + re.sub(r"^([A-Za-z]):/", r"\1/", p).lstrip("/")

    # ---- talking

    def login(self):
        a = self.address
        if self.spare and self.asked is None:
            self.asked = a if reach(a, self.port) or not reach(self.spare, self.port) else self.spare
        return "%s%s" % (self.user + "@" if self.user else "", self.asked or a)

    def line(self, *c):
        """a command line that runs there"""
        if self.local:
            return list(c)
        if self.system == "windows":
            # the command line of Windows takes / in the name of a program for a switch
            c = [c[0].replace("/", "\\"), *c[1:]]
        return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=15", "-p",
            str(self.port), self.login(), " ".join(c)]

    def talk(self, do, send=None, into=None, limit=180, **q):
        """one question to farm_there.py. send: [(path here, name there)] goes along; into: files of the answer land in this folder"""
        helper = self.kit + "/skills/render/scripts/farm_there.py"
        p = subprocess.Popen(self.line(self.python, helper, "talk"), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE)
        import threading

        clock = threading.Timer(limit, p.kill)
        clock.daemon = True
        clock.start()
        words = []
        listen = threading.Thread(target=lambda: words.append(p.stderr.read()), daemon=True)
        listen.start()
        try:
            try:
                p.stdin.write((json.dumps(dict(q, do=do, folder=self.folder)) + "\n").encode("utf-8"))
                if send is not None:
                    with tarfile.open(fileobj=p.stdin, mode="w|", bufsize=1 << 20) as tar:
                        for path, name in send:
                            tar.add(path, arcname=name, recursive=False)
                p.stdin.close()
            except OSError:
                pass  # it has ended already; its words say why
            head = p.stdout.readline()
            if not head:
                p.wait()
                listen.join(5)
                t = b"".join(words).decode("utf-8", "replace").strip()
                raise Trouble("%s does not answer: %s" % (self.name, t[-400:] or "no word within %d s" % limit))
            a = json.loads(head)
            if not a.get("ok"):
                raise Trouble("%s says: %s" % (self.name, a.get("why")))
            if into is not None:
                a["files"] = list(unpack(p.stdout, into))
                while p.stdout.read(1 << 16):
                    # the archive is filled up with zeros; left unread, the other side waits for ever to send them
                    pass
            p.wait()
            return a
        except ValueError as e:
            raise Trouble("%s answers something strange: %s" % (self.name, e))
        finally:
            clock.cancel()
            if p.poll() is None:
                p.kill()

    # ---- files

    def send(self, paths, quiet=False):
        """brings files and folders to their place there, only what is new or changed. Returns how many were sent"""
        if self.here:
            return 0
        want = {}
        for p in paths:
            if not os.path.exists(p):
                raise SystemExit("FARM there is no " + p)
            for f in [p] if os.path.isfile(p) else [os.path.join(d,
                    f) for d, _, F in os.walk(p) if "__pycache__" not in d for f in F]:
                if not re.search(r"\.blend\d$", f):  # Blender's own copies of older versions
                    want[self.inside(f)] = os.path.abspath(f)
        return self.bring(want, quiet)

    def bring(self, want, quiet=False, limit=7200):
        """{name there: path here}"""
        there = self.talk("have", names=sorted(want))["have"]
        new = []
        for n, p in sorted(want.items()):
            s = os.stat(p)
            if n not in there or there[n][0] != s.st_size or abs(there[n][1] - int(s.st_mtime)) > 2:
                new.append((p, n))
        size = sum(os.path.getsize(p) for p, _ in new)
        if not quiet:
            print("FARM %s: %d files, %d new or changed, %.1f MB" % (self.name, len(want), len(new), size / 1e6),
                flush=True)
        if new:
            t = time.time()
            self.talk("put", send=new, limit=limit)
            there = self.talk("have", names=[n for _, n in new])["have"]
            wrong = [n for p, n in new if there.get(n, [0])[0] != os.path.getsize(p)]
            if wrong:
                raise Trouble("%d files did not arrive whole on %s, the first: %s" % (len(wrong), self.name,
                        wrong[0]))
            if not quiet:
                print("FARM sent in %.0f s (%.1f MB/s), all sizes are right" % (time.time() - t,
                        size / 1e6 / max(time.time() - t, 0.01)), flush=True)
        return len(new)

    def bring_kit(self, quiet=True):
        """the tools of this kit that a drawing program needs"""
        if self.here:
            return 0
        F = [*TOOLS,
            *(slash(q)[len(moviekit.ROOT) + 1 :] for q in glob.glob(moviekit.ROOT + "/skills/render/scripts/*.py"))]
        want = {"kit/" + f: moviekit.ROOT + "/" + f for f in F if os.path.exists(moviekit.ROOT + "/" + f)}
        try:
            return self.bring(want, quiet)
        except Trouble:  # the helper itself is not there yet: once without it
            (self.by_hand if self.local else self.first)(want)
            return self.bring(want, quiet)

    def by_hand(self, want):
        import shutil

        for n, p in want.items():
            os.makedirs(os.path.dirname(self.folder + "/" + n), exist_ok=True)
            shutil.copy2(p, self.folder + "/" + n)

    def first(self, want):
        """a tar stream through SSH alone: for the time before the helper is there"""
        f = self.folder
        make = 'cmd /c "if not exist %s mkdir %s"' % (f.replace("/", "\\"),
            f.replace("/", "\\")) if self.system == "windows" else "mkdir -p " + f
        r = subprocess.run(self.ssh(make), capture_output=True, text=True, errors="replace", timeout=60)
        if r.returncode:
            raise Trouble("%s: the folder could not be made: %s" % (self.name, (r.stdout + r.stderr).strip()[-300:]))
        p = subprocess.Popen(self.ssh("tar xf - -C " + f), stdin=subprocess.PIPE)
        with tarfile.open(fileobj=p.stdin, mode="w|") as tar:
            for n, q in want.items():
                tar.add(q, arcname=n)
        p.stdin.close()
        if p.wait(300):
            raise Trouble("%s: the tools could not be sent" % self.name)

    def ssh(self, command):
        return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-p", str(self.port), self.login(), command]

    def fetch(self, names, to, drop=False):
        """files out of the folder of the farm, for example out/film/0001.png; they land in `to` under their plain name"""
        os.makedirs(to, exist_ok=True)
        got = self.talk("get", names=names, into=to, limit=3600)["files"]
        if drop and got:
            self.talk("remove", names=got)
        return got

    # ---- jobs

    def fill(self, c):
        """places there for the words in braces and for paths of this computer"""
        known = dict(blender=self.blender, python=self.python, files=self.folder + "/files", kit=self.kit,
            out=self.out, folder=self.folder)
        out = []
        for q in c:
            r = q
            for k, v in known.items():
                r = r.replace("{%s}" % k, v)
            if r == q and os.path.isabs(q) and os.path.exists(q) and not self.here and not slash(q).startswith(
                self.folder):
                r = self.place(q)
            out.append(r)
        return out

    def run(self, name, command, hours=12, env=None):
        t = self.folder + "/temp"
        e = dict(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", TEMP=t, TMP=t, TMPDIR=t,
            MOVIEKIT_STORE=self.folder + "/store", OUT=self.out, FARM_FILES=self.folder + "/files",
            FARM_HERE="1" if self.here else "")
        if not self.here:
            e["BLENDER_USER_RESOURCES"] = t + "/blender_user"
        e.update(self.env)
        e.update(env or {})
        self.talk("start", name=name_ok(name), command=self.fill(command), hours=hours, env=e,
            task=not self.local and self.system == "windows")

    def state(self, names=None, lines=0):
        return self.talk("state", jobs=names, lines=lines)["jobs"]

    def state_of(self, name):
        return self.state([name])[name]["state"]


def unpack(stream, to):
    """files out of a tar stream, each under its plain name when it is complete; gives their names there"""
    with tarfile.open(fileobj=stream, mode="r|") as tar:
        for m in tar:
            if not m.isfile():
                continue
            p = os.path.join(to, os.path.basename(m.name))
            with tar.extractfile(m) as a, open(p + ".part", "wb") as b:
                while True:
                    block = a.read(1 << 20)
                    if not block:
                        break
                    b.write(block)
            os.replace(p + ".part", p)
            yield m.name


def book():
    """all computers of the settings; this one is always there as `here`"""
    return {"here": {"address": "local"}, **moviekit.SETTINGS.get("farm", {})}


def pc(name):
    b = book()
    if name not in b:
        raise SystemExit("FARM no computer called %s. Known: %s.  python kit.py show farm" % (name, ", ".join(b)))
    return PC(name, b[name])


def write(name, d):
    """one computer into the settings file, everything else stays"""
    p = moviekit.settings_file()
    s = moviekit._read(p)
    s.setdefault("farm", {})[name] = d
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".part", "w", encoding="utf-8", newline="\n") as f:
        json.dump(s, f, indent=1)
    os.replace(p + ".part", p)
    return p


def glance(names=None):
    """one line for each computer"""
    from concurrent.futures import ThreadPoolExecutor

    def ask(n):
        try:
            return pc(n).talk("hello", limit=40)
        except (Trouble, SystemExit) as e:
            return str(e)

    names = names or list(book())
    with ThreadPoolExecutor(8) as ex:
        for n, a in zip(names, ex.map(ask, names)):
            if isinstance(a, str):
                print("%-10s %s" % (n,
                        "is not prepared yet: python kit.py run farm prepare " + n if "No such file" in a
                        or "can't open file" in a else a.split("\n")[-1][:150]))
                continue
            c = " | ".join("%s: %s %.0f %% busy, %.1f of %.0f GB, %.0f C" % (q["index"], q["name"], q["busy"],
                    q["used"], q["total"], q["heat"]) for q in a["cards"])
            print("%-10s processor %.0f %% of %d, memory %s GB free, disk %.0f GB free%s%s" % (n, a["load"],
                    a["processors"], "%.0f" % a["memory"] if a["memory"] else "?", a["disk"],
                    " | " + c if c else " | no NVIDIA card", " | jobs: " + ", ".join(a["jobs"]) if a["jobs"] else ""))


def prepare(p, send_blender=False):
    """makes a computer ready and says what is missing"""
    if p.here:
        print("FARM this computer is ready, nothing has to be copied")
        return 0
    if not p.local and not reach(p.login().split("@")[-1], p.port):
        print(
            "FARM %s does not answer on port %d: is it awake, does its SSH server run, does its firewall let this computer in?" % (
                p.login(), p.port))
        return 1
    if send_blender:
        src = os.path.dirname(moviekit.tool("blender"))
        if p.system != SYSTEM:
            raise SystemExit(
                "FARM the Blender here is for %s, %s runs %s: fetch the same version there by hand and give its path with --blender" % (
                    SYSTEM, p.name, p.system))
        want = {}
        for d, _, F in os.walk(src):
            for f in F:
                want["blender/" + slash(os.path.relpath(os.path.join(d, f), src))] = os.path.join(d, f)
        print("FARM the Blender of this computer, %.0f MB" % (sum(map(os.path.getsize, want.values())) / 1e6),
            flush=True)
        if p.local:
            p.by_hand(want)
        else:
            p.first(want)
    p.bring_kit(quiet=False)
    a = p.talk("hello")
    print("FARM %s answers: %s, Python %s, %d processors, %s GB of memory free, cards: %s" % (p.name, a["system"],
            a["python"], a["processors"], "%.0f" % a["memory"] if a["memory"] else "?",
            ", ".join("%s %s" % (q["index"], q["name"]) for q in a["cards"]) or "none"))
    p.run("check", ["{blender}", "--version"], hours=1)
    here = subprocess.run([moviekit.tool("blender"), "--version"], capture_output=True, text=True,
        errors="replace").stdout.split("\n")[0].strip()
    s = wait(p, "check", 60)
    there = next((q.strip() for q in s["words"].split("\n") if q.startswith("Blender")), "")
    print("FARM Blender here: %s, there: %s%s" % (here, there or "does not start: " + s["words"][-300:],
            "" if here == there else "   NOT THE SAME VERSION: pictures would differ"))
    return 0 if here == there else 1


def wait(p, name, seconds):
    t = time.time()
    while True:
        s = p.state([name], 400)[name]
        if s["state"] != "running" or time.time() - t > seconds:
            return s
        time.sleep(0.5 if p.local else 2)


def report(name, s, lines):
    print("FARM %s: %s%s" % (name, s["state"], " with code %s" % s["code"] if s["code"] is not None else ""))
    if s["state"] == "lost":
        print(
            "FARM it has not ended by itself: was the computer started anew? On Windows: is the user signed in there?")
    print("\n".join(s["words"].split("\n")[-lines:]))


def take(a, key, default=None):
    """--key VALUE out of a list of arguments"""
    if key not in a:
        return default
    i = a.index(key)
    v = a[i + 1]
    del a[i : i + 2]
    return v


def main():
    a = sys.argv[1:]
    tail = a[a.index("--") + 1 :] if "--" in a else []
    a = a[: a.index("--")] if "--" in a else a
    do = a.pop(0) if a else "glance"
    if do == "glance" or do in book():
        return glance([do] if do in book() else None)
    if do not in ("add", "prepare", "send", "run", "look", "stop", "fetch", "tidy") or not a:
        raise SystemExit("FARM python kit.py show farm")
    n = a.pop(0)
    if do == "add":
        d = {k: take(a, "--" + k.replace("_", "-")) for k in ("address", "user", "system", "folder", "blender",
                "python", "spare", "out", "out_here", "port")}
        d = {k: v for k, v in d.items() if v}
        d["cards"] = [int(q) for q in (take(a, "--cards") or "").split(",") if q]
        if "--cannot-clean" in a:
            d["cleans"] = False
        if d.get("system", SYSTEM) != "windows" and re.match(r"[A-Za-z]:", d.get("folder", "")):
            raise SystemExit(
                "FARM %s is no folder of a Linux or macOS computer. Git Bash turns /home/me into a path of Windows: put MSYS_NO_PATHCONV=1 in front of the command" % d[
                    "folder"])
        if "address" not in d or "folder" not in d:
            raise SystemExit(
                "FARM add NAME --address ... --user ... --system windows|linux|macos --folder ... [--cards 0,1] [--cannot-clean]")
        return print("FARM %s is in %s.  Next: python kit.py run farm prepare %s" % (name_ok(n), write(n, d), n))
    p = pc(n)
    if do == "prepare":
        sys.exit(prepare(p, "--send-blender" in a))
    if do == "send":
        p.bring_kit()
        return print("FARM %d files sent" % p.send(a))
    if do == "run":
        hours, seconds = float(take(a, "--hours", 12)), float(take(a, "--wait", 0))
        if not a or not tail:
            raise SystemExit("FARM run COMPUTER NAME [--hours 12] [--wait 60] -- COMMAND ...")
        p.bring_kit()
        p.run(a[0], tail, hours)
        print("FARM %s is started on %s" % (a[0], n))
        if seconds:
            s = wait(p, a[0], seconds)
            report(a[0], s, 40)
            sys.exit(0 if s["code"] in (0, None) else 1)
    elif do == "look":
        for j in [a[0]] if a else list(p.state()):
            report(j, p.state([j], int(a[1]) if len(a) > 1 else 20)[j], int(a[1]) if len(a) > 1 else 20)
    elif do == "stop":
        p.talk("stop", jobs=[a[0]])
        print("FARM %s is ended on %s" % (a[0], n))
    elif do == "fetch":
        *names, to = a
        got = p.fetch(["out/" + q for q in names], to)
        print("FARM %d of %d files are in %s" % (len(got), len(names), to))
        sys.exit(0 if len(got) == len(names) else 1)
    elif do == "tidy":
        p.talk("tidy", out="--out" in a, task=not p.local)
        print("FARM %s is tidy" % n)


if __name__ == "__main__":
    try:
        main()
    except Trouble as e:
        sys.exit("FARM " + str(e))
