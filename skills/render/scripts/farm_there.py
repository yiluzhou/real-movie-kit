"""The helper that farm.py puts on every other computer; it takes files, gives files, starts jobs and says how they are.

Nobody calls it by hand. farm.py starts it over there, for one question at a time, with the Python that lies inside
Blender, so the other computer needs nothing but Blender and an SSH server. It is the same file on Windows, Linux and
macOS.

    python farm_there.py talk               one line of JSON comes in, then a tar stream if files are sent; one line
                                            goes out, then a tar stream if files are asked for
    python farm_there.py job FOLDER NAME    the program round a job: writes down its words and its end, keeps the limit

Everything lies in the folder that the settings name for this computer: files (copies of scenes and textures, only
read), kit (these tools), jobs (NAME.json, NAME.log, NAME.end), out (what jobs write), temp. Names that lead out of it
are refused. On Windows a job runs as a scheduled task in the session of the user who is signed in there: a program that
is started through SSH alone sees no network drive and dies when the connection ends.
"""


# kit: runs=python card=no test=test_farm

import json
import os
import subprocess
import sys
import tarfile
import time

ROOT = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/").rsplit("/skills/", 1)[0]
WINDOWS = os.name == "nt"
TASK = "movie_farm_"


def inside(folder, name):
    """the full path of a name in the folder of the farm, and nowhere else"""
    root = os.path.realpath(folder)
    p = os.path.realpath(os.path.join(root, name))
    if p != root and not p.startswith(root + os.sep):
        raise ValueError("outside the folder of the farm: " + name)
    return p


def tools():
    """alive() and memory() of render_film.py, which lies beside this file"""
    sys.path.insert(0, ROOT + "/lib")
    import render_film

    return render_film


def cards():
    try:
        ask = "index,name,memory.total,memory.used,utilization.gpu,temperature.gpu"
        t = subprocess.run(["nvidia-smi", "--query-gpu=" + ask, "--format=csv,noheader,nounits"], capture_output=True,
            text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    num = lambda v: float(v) if v.replace(".", "", 1).isdigit() else 0.0
    out = []
    for q in t.strip().splitlines():
        v = [x.strip() for x in q.split(",")]
        if len(v) == 6:
            out.append(dict(index=v[0], name=v[1].replace("NVIDIA ", "").replace("GeForce ", ""),
                    total=num(v[2]) / 1024, used=num(v[3]) / 1024, busy=num(v[4]), heat=num(v[5])))
    return out


def load():
    """how busy the processor is, in percent"""
    if not WINDOWS:
        return 100 * os.getloadavg()[0] / (os.cpu_count() or 1)
    import ctypes

    def times():
        a = [ctypes.c_ulonglong() for _ in range(3)]
        ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, a))
        return [q.value for q in a]

    a = times()
    time.sleep(0.4)
    idle, kernel, user = (y - x for x, y in zip(a, times()))
    return 100 * (1 - idle / max(kernel + user, 1))


def hello(q):
    """what kind of computer this is and what it does"""
    import shutil

    f = q["folder"]
    os.makedirs(f, exist_ok=True)
    return dict(system=sys.platform, python=sys.version.split()[0], processors=os.cpu_count(), load=load(), memory=tools().memory(), disk=shutil.disk_usage(f).free / 2**30, cards=cards(),
                jobs=[n for n, s in state(dict(folder=f, jobs=None, lines=0))["jobs"].items() if s["state"] == "running"])


def have(q):
    """size and time of the files that are here already"""
    out = {}
    for n in q["names"]:
        try:
            s = os.stat(inside(q["folder"], n))
            out[n] = [s.st_size, int(s.st_mtime)]
        except OSError:
            pass
    return dict(have=out)


def put(q):
    """files come in; each gets its name when it is complete"""
    n = 0
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as tar:
        for m in tar:
            if not m.isfile():
                continue
            p = inside(q["folder"], m.name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with tar.extractfile(m) as a, open(p + ".part", "wb") as b:
                while True:
                    block = a.read(1 << 20)
                    if not block:
                        break
                    b.write(block)
            os.replace(p + ".part", p)
            os.utime(p, (m.mtime, m.mtime))
            n += 1
    while sys.stdin.buffer.read(1 << 16):
        pass  # the filling behind the archive
    return dict(files=n)


def listing(q):
    """the files of some folders: {folder: [[name, size, time], ...]}"""
    out = {}
    for d in q["folders"]:
        out[d] = []
        try:
            for e in os.scandir(inside(q["folder"], d)):
                if e.is_file():
                    out[d].append([e.name, e.stat().st_size, e.stat().st_mtime])
        except OSError:
            pass
    return dict(files=out)


def poll(q):
    """jobs and finished pictures in one answer"""
    return dict(state(q), **listing(q))


def remove(q):
    for n in q["names"]:
        try:
            os.remove(inside(q["folder"], n))
        except FileNotFoundError:
            pass
    return dict(ok=True)


def touch(q):
    """makes empty files, for example the order to stop"""
    for n in q["names"]:
        p = inside(q["folder"], n)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").close()
    return dict(ok=True)


def powershell(script):
    c = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", "-"]
    r = subprocess.run(c, input=("$ProgressPreference='SilentlyContinue'\n" + script + "\n\nexit\n").encode("utf-8"),
        capture_output=True, timeout=120)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace").strip()


def start(q):
    """starts a job that lives on when the connection ends"""
    f, n = q["folder"], q["name"]
    d = inside(f, "jobs")
    for k in (d, inside(f, "temp")):
        os.makedirs(k, exist_ok=True)
    if state(dict(folder=f, jobs=[n], lines=0))["jobs"][n]["state"] == "running":
        raise ValueError("the job %s is still running there" % n)
    for e in (".end", ".log", ".pid"):
        if os.path.exists(d + "/" + n + e):
            os.remove(d + "/" + n + e)
    with open(d + "/" + n + ".json", "w", encoding="utf-8") as h:
        json.dump({k: q[k] for k in ("command", "env", "hours")}, h)
    c = [sys.executable, os.path.abspath(__file__), "job", f, n]
    if not (WINDOWS and q.get("task")):
        # no console, a family of its own, low priority
        free = dict(creationflags=0x8 | 0x200 | 0x4000) if WINDOWS else dict(start_new_session=True)
        subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            close_fds=True, cwd=f, **free)
        return dict(ok=True)
    code, said = powershell("""$ErrorActionPreference = 'Stop'
$a = New-ScheduledTaskAction -Execute "$env:SystemRoot\\System32\\conhost.exe" -Argument '--headless "%s" "%s" job "%s" %s'
$p = New-ScheduledTaskPrincipal -UserId "$env:COMPUTERNAME\\$env:USERNAME" -LogonType Interactive -RunLevel Limited
$s = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Hours %d) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -Priority 7
Register-ScheduledTask -TaskName '%s' -Action $a -Principal $p -Settings $s -Force | Out-Null
Start-ScheduledTask -TaskName '%s'
'started'""" % (c[0], c[1], f, n, int(q["hours"]) + 1, TASK + n, TASK + n))
    if "started" not in said:
        raise RuntimeError("no scheduled task: " + said[-400:])
    return dict(ok=True)


def state(q):
    """how jobs are: {name: {state: running | ended | lost | none, code, words}}"""
    d = inside(q["folder"], "jobs")
    names = q.get("jobs")
    if names is None:
        names = [n[:-5] for n in os.listdir(d) if n.endswith(".json")] if os.path.isdir(d) else []
    out = {}
    for n in names:
        p, r = d + "/" + n, dict(state="none", code=None, words="")
        try:
            r.update(state="ended", code=int(open(p + ".end").read().split()[0]))
        except (OSError, ValueError, IndexError):
            if os.path.exists(p + ".json"):
                try:
                    r["state"] = "running" if tools().alive(json.load(open(p + ".pid"))["runner"]) else "lost"
                except (OSError, ValueError):
                    # not begun yet: a scheduled task needs a moment, and a user who is signed in
                    r["state"] = "running" if time.time() - os.path.getmtime(p + ".json") < 60 else "lost"
        if q.get("lines"):
            try:
                r["words"] = "\n".join(open(p + ".log", encoding="utf-8",
                        errors="replace").read().splitlines()[-q["lines"]:])
            except OSError:
                pass
        out[n] = r
    return dict(jobs=out)


def kill(pid):
    """a program and everything it has started"""
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
        return
    import signal

    try:
        os.killpg(os.getpgid(pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def stop(q):
    """ends jobs at once. farm_share asks gently first (the file stop); a program that is ended in the middle of its work on the
    card has twice brought down others that used the same card"""
    d = inside(q["folder"], "jobs")
    for n in q["jobs"]:
        try:
            pid = json.load(open(d + "/" + n + ".pid"))
        except (OSError, ValueError):
            continue
        if os.path.exists(d + "/" + n + ".end"):
            continue  # it had ended by itself
        for k in ("runner", "child"):  # the runner first, or it would write down an end of its own
            if tools().alive(pid.get(k)):
                kill(pid[k])
        with open(d + "/" + n + ".end", "w") as h:
            h.write("-9")
    return dict(ok=True)


def tidy(q):
    """takes away everything of the farm except what was sent: jobs, temp, scheduled tasks; out too if asked"""
    import shutil

    f = q["folder"]
    if any(s["state"] == "running" for s in state(dict(folder=f, jobs=None, lines=0))["jobs"].values()):
        raise ValueError("a job is still running there")
    for n in ["jobs", "temp"] + (["out"] if q.get("out") else []):
        shutil.rmtree(inside(f, n), ignore_errors=True)
    if WINDOWS and q.get("task"):
        powershell(
            "Get-ScheduledTask -TaskName '%s*' -ErrorAction SilentlyContinue | Unregister-ScheduledTask -Confirm:$false" % TASK)
    return dict(ok=True)


def job(folder, name):
    """runs one job to its end"""
    p = inside(folder, "jobs/" + name)
    with open(p + ".json", encoding="utf-8") as h:
        q = json.load(h)
    # low priority, no window
    low = dict(creationflags=0x4000 | 0x08000000) if WINDOWS else dict(preexec_fn=lambda: os.nice(10))
    try:
        # here and not in start(): only the job itself sees a network drive
        os.makedirs(q["env"].get("OUT") or folder, exist_ok=True)
    except OSError:
        pass
    with open(p + ".log", "wb") as log:
        try:
            r = subprocess.Popen(q["command"], env=dict(os.environ, **q["env"]), cwd=folder, stdin=subprocess.DEVNULL,
                stdout=log, stderr=subprocess.STDOUT, **low)
        except OSError as e:
            log.write(("the job could not be started: %s: %s\n" % (q["command"][0], e)).encode("utf-8"))
            r = None
        with open(p + ".pid", "w") as h:
            json.dump(dict(runner=os.getpid(), child=r.pid if r else 0), h)
        try:
            code = r.wait(timeout=3600 * q["hours"]) if r else 127
        except subprocess.TimeoutExpired:
            kill(r.pid)
            log.write(("\nended after %g hours\n" % q["hours"]).encode("utf-8"))
            code = 124
    with open(p + ".end", "w") as h:
        h.write(str(code))


def talk():
    """one question, one answer"""
    q = json.loads(sys.stdin.buffer.readline())
    out = sys.stdout.buffer
    try:
        if q["do"] == "get":
            there = [n for n in q["names"] if os.path.isfile(inside(q["folder"], n))]
            out.write((json.dumps(dict(ok=True, names=there)) + "\n").encode("utf-8"))
            with tarfile.open(fileobj=out, mode="w|", bufsize=1 << 20) as tar:
                for n in there:
                    tar.add(inside(q["folder"], n), arcname=n)
        else:
            do = dict(hello=hello, have=have, put=put, listing=listing, poll=poll, remove=remove, touch=touch,
                start=start, state=state, stop=stop, tidy=tidy)[q["do"]]
            out.write((json.dumps(dict(do(q), ok=True)) + "\n").encode("utf-8"))
    except Exception as e:
        out.write((json.dumps(dict(ok=False, why="%s: %s" % (type(e).__name__, e))) + "\n").encode("utf-8"))
    out.flush()


if __name__ == "__main__":
    if sys.argv[1:2] == ["job"]:
        job(sys.argv[2], sys.argv[3])
    elif sys.argv[1:2] == ["talk"]:
        talk()
    else:
        sys.exit(__doc__)
