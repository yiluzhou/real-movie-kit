"""Lets several computers draw one film in small batches and checks every picture that comes back before it is used.

Each computer gets the scene and every file it needs (farm.py), draws with render_film.py and its own cards, and its
pictures land in one folder here. Nothing is drawn twice, nothing is overwritten, a slow computer holds nobody up, and
it goes on after any stop. The computers are described in the settings: python kit.py show farm.

    python kit.py run farm_share SCENE.blend OUT_FOLDER --on here:0,attic --samples 128 --size 3840x2160
    python kit.py run farm_share build.py OUT_FOLDER --on here,attic,cellar --light 26,250,0,0,1.2,9     pure light
    python kit.py run render_film --look OUT_FOLDER                            how far is it?

    --on NAMES        here = this computer. NAME:0+1 = these cards, NAME:cpu = its processor; alone: the cards of the
                      settings, or its processor if none are named there
    --batch 24        pictures for one program at a time; left out: about ten minutes of work
    --shots 1-120,121-300       every shot is drawn by one computer alone (see below)
    --limit 1.5       how much a computer may differ from the first one, in steps of 255
    --no-exam         does not compare them
    --also PATH,PATH  more files that the scene reads while it moves (a script of yours knows them, farm_remap does not)
    --raw NAME,NAME   these leave the noise in, it is cleaned here ("cleans": false in the settings does the same)
    --clean gpu|cpu   what cleans it here
    and --frames, --first, --samples, --size, --as, --light, --moving, --minutes, --mix, --memory, --no-gate as in
    render_film

An empty file `stop` in OUT_FOLDER: every program finishes its picture, then it ends. `pause`: the same, and it goes on
when the file is deleted. The same command goes on later; what was ready meanwhile is fetched first.

Before the first batch every computer draws the same three pictures (the exam). The same scene with the same noise
differs a little from card to card. Below 0.5 of 255 in the largest block of 32 pixels is usual and cannot be seen. One
scene had a glass edge that was 3 to 5 steps brighter on one card in every picture: mixed, it would have shimmered. Then
that computer is left out, or takes whole shots with --shots (the limit is then four times as wide). Another version of
Blender or a missing file shows here too.

Every picture that arrives has to fit its neighbours (picture_gate). One that does not is put aside (OUT_FOLDER/held)
and drawn again, by another computer if there is one: two that agree are right, the picture is meant so. Four strange
ones in a row, and the computer is left out. drawn_by.txt says who has drawn what.

Not possible: scenes that are moved by code of their own (frame handlers). Draw them with render_film.
Tested on one computer with a made-up second one: sharing, going on, a spoiled picture, an exam that is failed, cleaning
here. With real computers over SSH only an older version was used: three of them, thousands of pictures in 4K.
"""



# kit: runs=python needs=blender card=optional test=test_farm

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import farm
import picture_gate as gate
import render_film as loop

say, span, clock = loop.say, loop.span, loop.clock


class Program:
    """one Blender on one card of one computer"""

    def __init__(self, pc, card, film):
        self.pc, self.card = pc, card
        self.job = ("%s_%s" % (film, card or "cpu"))[:60]
        self.folder = "%s/%s" % (film, card or "cpu")  # in the out folder of the computer
        self.batch, self.since, self.took, self.tries = set(), 0, [], 0

    def pace(self):
        return sum(self.took) / len(self.took) if self.took else None


class Share:
    def __init__(self, a, own):
        self.a, self.o = a, own
        self.film = re.sub(r"[^A-Za-z0-9_-]", "_",
            os.path.basename(a.out))[:30] + "_" + hashlib.sha256(a.out.encode()).hexdigest()[:5]
        self.first = set(loop.done(a.out))
        self.small, self.row, self.out, self.held, self.open = {}, {}, {}, {}, set()
        self.counts, self.late, self.cleaner, self.dirty, self.why, self.away = {}, 0, None, 0, "", {}
        self.notes = a.out + "/share.json"
        self.known = moviekit._read(self.notes)
        self.P = []
        for q in own.on.split(","):
            name, _, cards = q.strip().partition(":")
            p = farm.pc(name)
            p.cards = [] if cards == "cpu" else cards.split("+") if cards else p.cards
            p.raw = name in own.raw.split(",") or not p.cleans and bool(p.cards)
            p.programs = [Program(p, c, self.film) for c in p.cards or [""]]
            p.step, p.trusted = "exam", True
            self.P.append(p)
        if len({p.name for p in self.P}) < len(self.P):
            raise SystemExit("SHARE every computer once: here:0+1, not here:0,here:1")

    # ---- before the start

    def ask(self):
        """opens the scene once here: how many pictures, which files does it need; for pure light the measuring of the light"""
        a = self.a
        j = a.out + "/ask.json"
        with open(j, "w", encoding="utf-8") as f:
            json.dump(loop.job_of(a, task="ask", gpu=False, parent=0), f)
        remap = moviekit.skill("render", "scripts", "farm_remap.py")
        c, e = loop.blender(a.sources, j, a.threads, "-1")
        c[c.index("--") : c.index("--")] = ["-P", remap]
        c += ["--list", a.out + "/needs.json"]
        code = loop.start(c, e, a.out + "/ask.txt").wait()
        os.remove(j)
        n = moviekit._read(a.out + "/needs.json")
        if code or not n:
            raise SystemExit("SHARE the scene does not open; the last words of Blender:\n"
                + loop.tail(a.out + "/ask.txt"))
        if n["missing"]:
            raise SystemExit("SHARE the scene misses files here already, its pictures would be wrong:\n  "
                + "\n  ".join(n["missing"][:20]))
        os.remove(a.out + "/needs.json")
        os.remove(a.out + "/ask.txt")
        d = moviekit._read(a.out + "/film.json")
        self.F, self.size = d["frames"], (d["width"], d["height"])
        return n["files"]

    def prepare(self, files):
        """brings everything to everybody; who does not answer is left out for now"""
        for p in self.P:
            try:
                p.bring_kit()
                p.send([*self.a.sources, *files, *[q for q in self.o.also.split(",") if q],
                        *[q for q in p.extra if os.path.isfile(q)]])
                busy = [q.job for q in p.programs if p.state_of(q.job) == "running"]
                if busy:
                    say("%s still draws for the last start: its programs finish their picture first" % p.name)
                    for q in p.programs:
                        self.order(q, "stop")
                    t = time.time()
                    while any(p.state_of(q) == "running" for q in busy) and time.time() - t < 1800:
                        time.sleep(1)
            except farm.Trouble as e:
                self.leave(p, str(e))

    def leave(self, p, why, trust=True):
        """nothing more for this computer; trust: what it has drawn already may still go into the film"""
        p.trusted = p.trusted and trust
        if p.step != "out":
            p.step = "out"
            self.out[p.name] = why
            say("%s IS LEFT OUT: %s" % (p.name, why))
            for q in p.programs:
                if q.batch:
                    try:
                        self.order(q, "stop")
                    except (farm.Trouble, OSError):
                        pass

    def order(self, q, word, there=True):
        """puts the file stop beside the pictures of a program, or takes it away"""
        p, n = q.pc, q.folder + "/" + word
        if p.out_here:
            f = p.out_here + "/" + n
            if there:
                os.makedirs(os.path.dirname(f), exist_ok=True)
                open(f, "w").close()
            elif os.path.exists(f):
                os.remove(f)
        else:
            p.talk("touch" if there else "remove", names=["out/" + n])

    # ---- pictures come back

    def poll(self, p):
        """{program: (state of its job, [finished files])}"""
        F = {}
        if p.out_here:
            s = p.state([q.job for q in p.programs], 30)
            for q in p.programs:
                d = p.out_here + "/" + q.folder
                F[q] = s[q.job], sorted(os.listdir(d)) if os.path.isdir(d) else []
        else:
            r = p.talk("poll", jobs=[q.job for q in p.programs], lines=30,
                folders=["out/" + q.folder for q in p.programs])
            for q in p.programs:
                F[q] = r["jobs"][q.job], [n for n, size, _ in r["files"]["out/" + q.folder] if size]
        return F

    def fetch(self, q, files):
        """complete pictures of a program into a folder here; raw ones with all their parts, the note last"""
        p = q.pc
        if p.raw:
            want = [n for m in files for s in [re.fullmatch(r"raw_(f?\d+)\.json", m)] if s
                for n in (*[k for k in files if k.startswith("raw_" + s.group(1) + "_")], m)]
            noisy = [n for n in files if re.fullmatch(r"f?\d{4,6}\.(png|exr)", n) and "raw_%s.json" % n[:-4] in files]
            to = "%s/raw/%s" % (self.a.out, p.name)
        else:
            want, noisy, to = [n for n in files if re.fullmatch(r"f?\d{4,6}\.(png|exr)",
                    n)], [], "%s/arrived/%s" % (self.a.out, p.name)
        if not want:
            return
        os.makedirs(to, exist_ok=True)
        if p.out_here:
            d = p.out_here + "/" + q.folder + "/"
            for n in want:
                shutil.copyfile(d + n, to + "/" + n + ".part")
                os.replace(to + "/" + n + ".part", to + "/" + n)
                os.remove(d + n)
            for n in noisy:
                os.remove(d + n)
        else:
            p.fetch(["out/%s/%s" % (q.folder, n) for n in want], to, drop=True)
            if noisy:
                p.talk("remove", names=["out/%s/%s" % (q.folder, n) for n in noisy])

    def number(self, n):
        return int(re.search(r"\d+", os.path.basename(n)).group(0))

    def under_way(self):
        """pictures that are drawn but not in the folder of the film yet"""
        have = set()
        for d in ("raw", "clean", "arrived"):
            for p in self.P:
                f = "%s/%s/%s" % (self.a.out, d, p.name)
                if os.path.isdir(f):
                    have |= {self.number(n) for n in os.listdir(f)
                        if re.fullmatch(r"(raw_)?f?\d{4,6}(_\d+|_part)?\.(png|exr|json)", n)}
        return have

    def deliver(self):
        """everything that has arrived goes into the film, if it fits"""
        n = 0
        for p in self.P:
            for d in ("arrived", "clean"):
                f = "%s/%s/%s" % (self.a.out, d, p.name)
                for m in sorted(os.listdir(f)) if os.path.isdir(f) else []:
                    if re.fullmatch(r"f?\d{4,6}\.(png|exr)", m):
                        self.one(p, self.number(m), f + "/" + m)
                        n += 1
        return n

    def near(self, f, have):
        """the neighbours of a picture as small pictures, kept for a while"""
        out = {}
        for k in (-3, -2, -1, 1, 2, 3):
            if f + k in have:
                if f + k not in self.small:
                    if len(self.small) > 400:
                        self.small.clear()
                    self.small[f + k] = gate.small(self.path(f + k), self.look)
                out[k] = self.small[f + k]
        return out

    def path(self, f):
        return "%s/%s" % (self.a.out, loop.name(self.a.kind) % f)

    def one(self, p, f, path):
        """one picture: into the film, or put aside"""
        have, goal = loop.done(self.a.out), self.path(f)
        exam = "%s/exam/%s/%s" % (self.a.out, p.name, os.path.basename(goal))
        if p.step == "exam" and f in self.exam and p is not self.judge_:
            os.makedirs(os.path.dirname(exam), exist_ok=True)
            return os.replace(path, exam)
        if f in have or not p.trusted:
            self.late += 1
            return os.remove(path)
        x = gate.small(path, self.look)
        why = "%s instead of %d x %d pixels" % (size_of(path),
            *self.size) if x is not None and size_of(path) != "%d x %d" % self.size else gate.judge(x,
            self.near(f, have))
        if why:
            d = self.a.out + "/held"
            os.makedirs(d, exist_ok=True)
            before = self.held.get(f, [])
            agree = x is not None and any(self.alike(q, path) for q, _ in before)
            if not agree:
                q = "%s/%s_%s_%d%s" % (d, os.path.basename(path)[:-4], p.name, len(before), path[-4:])
                os.replace(path, q)
                self.held[f] = before + [(q, p.name)]
                self.row[p.name] = self.row.get(p.name, 0) + 1
                say("PUT ASIDE picture %d of %s: %s" % (f, p.name, why))
                if len(self.held[f]) >= 3:
                    self.open.add(f)
                    say("picture %d came out three times in three ways: look at them in %s" % (f, d))
                if self.row[p.name] >= 4:
                    self.leave(p, "four strange pictures one after the other, see %s" % d, trust=False)
                return
            say("picture %d came out the same a second time: it is meant so" % f)
        os.replace(path, goal)
        self.small[f] = x
        self.row[p.name] = 0
        self.counts[p.name] = self.counts.get(p.name, 0) + 1
        for q, _ in self.held.pop(f, []):
            if os.path.exists(q):
                os.remove(q)
        with open(self.a.out + "/drawn_by.txt", "a", encoding="utf-8") as h:
            h.write("%05d %s\n" % (f, p.name))

    def alike(self, a, b):
        try:
            return gate.compare(a, b, self.look)["soft"] < 0.75
        except OSError:
            return False  # one of them cannot be read

    # ---- the exam

    def choose(self):
        """three pictures, spread over the film, that everybody draws. If some are there already, out of these"""
        have = sorted(set(loop.done(self.a.out)) & set(self.F))
        # with --shots out of the first shot alone: it belongs to the first computer, the others stay free meanwhile
        F = [f for f in self.F if f in next(iter(self.shots))] if self.shots else self.F
        of = have if len(have) >= 3 else loop.order(F, self.a.first)[: max(3, len(F[:: self.a.first[0]]))]
        of = sorted(of)
        self.exam = sorted({of[len(of) * k // 6] for k in (1, 3, 5)})
        # what sets the measure: the pictures that are there, or else the first computer
        self.judge_ = None if len(have) >= 3 else next((p for p in self.P if p.step != "out"), None)
        stamp = json.dumps([self.a.size, self.a.samples, self.a.kind,
                moviekit._read(self.a.out + "/film.json").get("made_from")], sort_keys=True)
        self.stamp = hashlib.sha256(stamp.encode()).hexdigest()[:12]
        for p in self.P:
            if p.step == "exam" and (self.o.no_exam or len(self.P) == 1 or self.known.get(p.name) == self.stamp
                or p is self.judge_):
                p.step = "works"
            elif p.step == "exam":
                shutil.rmtree("%s/exam/%s" % (self.a.out, p.name), ignore_errors=True)  # of an earlier start
        if self.judge_:
            self.passed(self.judge_)

    def passed(self, p):
        """this computer draws this film like the others: it need not show it again at the next start"""
        p.step = "works"
        self.known[p.name] = self.stamp
        with open(self.notes, "w", encoding="utf-8") as f:
            json.dump(self.known, f, indent=1)

    def examine(self, p):
        """compares the pictures of the exam as soon as both are there"""
        have = loop.done(self.a.out)
        files = ["%s/exam/%s/%s" % (self.a.out, p.name, os.path.basename(self.path(f))) for f in self.exam]
        if not all(map(os.path.exists, files)) or not all(f in have for f in self.exam):
            return
        R = [gate.compare(self.path(f), q, self.look) for f, q in zip(self.exam, files)]
        worst = max(range(len(R)), key=lambda k: R[k]["soft"])
        r, limit = R[worst], self.o.limit * (4 if self.shots else 1)
        say(
            "EXAM of %s: pictures %s differ by %.2f of 255 on average, %.2f in the largest soft block (picture %d, at %d,%d)" % (
                p.name, ", ".join(map(str, self.exam)), r["mean"], r["soft"], self.exam[worst], *r["at"]))
        if r["soft"] > limit:
            return self.leave(p,
                "its pictures differ by %.2f of 255, allowed are %g. Compare them: %s/exam/%s. Same Blender, same files? If it is the card: --shots" % (
                    r["soft"], limit, self.a.out, p.name), trust=False)
        self.passed(p)

    # ---- work

    def batch(self, q, have):
        """the next pictures for a program"""
        p = q.pc
        if p.step == "exam":
            if p is self.judge_ or any(k.batch for k in p.programs):
                return []
            return [f for f in self.exam
                if not os.path.exists("%s/exam/%s/%s" % (self.a.out, p.name, os.path.basename(self.path(f))))]
        busy = set().union(*(k.batch for r in self.P if r.step != "exam" or r is self.judge_
                for k in r.programs)) | self.under_way() | set(have) | self.open
        active = [k for r in self.P if r.step == "works" for k in r.programs]
        others = {r.name for r in self.P if r.step != "out"} - {p.name}
        todo = []
        for f in loop.order(self.F, self.a.first):
            if f in busy or others and not self.shots and f in self.held and self.held[f][-1][1] == p.name:
                continue
            todo.append(f)
        if p is self.judge_ and not self.o.no_exam and len(self.P) > 1:
            todo = [f for f in self.exam if f in todo] + [f for f in todo if f not in self.exam]
        if self.shots:
            there = {r.name for r in self.P if r.step != "out"}
            open_ = [(s, own) for s, own in self.shots.items() if any(f in s for f in todo)]
            mine = next((s for s, own in open_ if own == p.name), None)
            mine = mine or next((s for s, own in open_ if own not in there), None)  # nobody's, or of one who is gone
            if mine is None:
                return []
            self.shots[mine] = p.name
            todo = [f for f in todo if f in mine]
        v = q.pace()
        n = self.o.batch or (min(200, max(3, round(600 / v))) if v else 8)
        if v and not self.o.batch and all(k.pace() for k in active):
            # towards the end everybody gets a share that is ready at the same time
            n = min(n, max(1, round(len(todo) / v / sum(1 / k.pace() for k in active))))
        return todo[:n]

    def start(self, q, B):
        p, a = q.pc, self.a
        self.order(q, "stop", False)
        scripts = p.kit + "/skills/render/scripts/"
        job = loop.job_of(a, out=p.out + "/" + q.folder, frames=sorted(B, key=B.index), first=[1], parent=0, until=0,
            gpu=bool(p.cards), begun=True, leave=[])
        c = ["{blender}", "-b", p.place(a.sources[0]), *(["-t", str(p.threads)] if p.threads else []), "--python-exit-code", "1", "-P", scripts + "farm_remap.py", *p.extra,
             *(["-P", scripts + "farm_raw_layers.py"] if p.raw else []), "-P", scripts + "render_film.py", "--", "surroundings"]
        env = dict(RENDER_JOB=json.dumps(job), CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=q.card or "-1")
        p.run(q.job, c, hours=24, env=env)
        q.batch, q.since = set(B), time.time()

    def ended(self, q, s):
        """a program has ended: what it did not draw goes back to the others"""
        have = set(loop.done(self.a.out)) | self.under_way() | set(self.held)
        exam = "%s/exam/%s" % (self.a.out, q.pc.name)
        have |= {self.number(n) for n in os.listdir(exam)} if os.path.isdir(exam) else set()
        n = len(q.batch & have)
        if n:
            q.took = (q.took + [(time.time() - q.since) / n])[-3:]
        if n or s["code"] == 0:
            q.tries = 0
        else:
            q.tries += 1
            lost = re.findall(r"MISSING (.*)", s["words"])
            words = "files of the scene are missing there: " + ", ".join(lost[:5]) if lost else "\n" + "\n".join("  "
                + k for k in s["words"].split("\n")[-8:])
            say("a program on %s has ended with code %s without a picture: %s" % (q.pc.name, s["code"], words))
            if lost or q.tries >= 2:
                self.leave(q.pc, "its programs draw nothing")
        q.batch = set()

    def clean(self):
        """one program here that cleans what the cards of others cannot"""
        raw = self.a.out + "/raw"
        if self.cleaner and self.cleaner.poll() is None or not os.path.isdir(raw):
            return
        wait = [os.path.join(d, n) for d, _, F in os.walk(raw) for n in F if n.endswith(".json")]
        if self.cleaner and self.cleaner.returncode and wait:
            # it has tried each of them four times: these pictures are drawn once more
            self.dirty += 1
            say("%d raw pictures could not be cleaned, they are drawn again; see %s/clean.txt" % (len(wait),
                    self.a.out))
            shutil.rmtree(raw, ignore_errors=True)
            if self.dirty >= 3:
                [self.leave(p, "its raw pictures cannot be cleaned here") for p in self.P if p.raw]
            wait = []
        self.cleaner = None
        if wait:
            c = [moviekit.tool("blender"), "-b", "--factory-startup", "-P",
                moviekit.skill("render", "scripts", "farm_clean.py"), "--", raw, self.a.out + "/clean", "--watch",
                "600", "--drop"]
            c += ["--gpu"] if self.o.clean == "gpu" else []
            self.cleaner = loop.start(c, moviekit.child_env(cpu=self.o.clean == "cpu"), self.a.out + "/clean.txt")

    def leftovers(self):
        """what an interrupted start has left half done here; the other computers still have the whole files"""
        for d in ("arrived", "raw", "clean"):
            for g, _, F in os.walk(self.a.out + "/" + d):
                for n in F:
                    m = re.fullmatch(r"raw_(f?\d+)_\d+\.exr", n)
                    if n.endswith((".part", "stop")) or "_part." in n or m and "raw_%s.json" % m.group(1) not in F:
                        os.remove(os.path.join(g, n))

    def go(self):
        a, out = self.a, self.a.out
        here = lambda w: os.path.exists(out + "/" + w)
        if here("stop"):
            os.remove(out + "/stop")
        self.leftovers()
        with open(out + "/share.run", "w", encoding="utf-8") as f:
            f.write("%d\n%s\n" % (os.getpid(), loop._computer()))
        self.look = gate.table(out)
        self.shots = {}
        if self.o.shots:
            self.shots = {frozenset(gate.numbers(q)): None for q in self.o.shots.split(",")}
            if set(self.F) - set().union(*self.shots):
                raise SystemExit("SHARE --shots leaves pictures out: every picture has to be in one of them")
            if os.path.exists(out + "/drawn_by.txt"):  # begun shots stay with the computer that began them
                with open(out + "/drawn_by.txt", encoding="utf-8") as f:
                    for n, who in (q.split() for q in f.read().splitlines()):
                        self.shots.update({s: who for s in self.shots if int(n) in s})
        self.choose()
        if self.first:
            say("%d pictures are there already, they stay" % len(self.first))
        begin, told, until, ordered, paused = time.time(), (0,
            0), time.time() + 60 * a.minutes if a.minutes else 0, False, False
        moved = time.time()
        while True:
            came = 0
            for p in self.P:
                if self.out.get(p.name) and not any(q.batch for q in p.programs):
                    continue
                try:
                    for q, (s, files) in self.poll(p).items():
                        if files:
                            self.fetch(q, files)
                        if q.batch and s["state"] in ("ended", "lost", "none") and time.time() - q.since > 1:
                            came += self.deliver()
                            self.ended(q, s)
                    self.away.pop(p.name, None)
                except (farm.Trouble, OSError) as e:
                    t = self.away.setdefault(p.name, time.time())
                    if time.time() - t > 600:
                        self.leave(p, "no answer for ten minutes: %s" % e)
                        for q in p.programs:
                            q.batch = set()
            self.clean()
            came += self.deliver()
            for p in self.P:
                if p.step == "exam":
                    self.examine(p)
            have = loop.done(out)
            left = [f for f in self.F if f not in have and f not in self.open]
            busy = [q for p in self.P for q in p.programs if q.batch]
            if not self.why:
                self.why = "stop" if here(
                    "stop") else "time" if until and time.time() > until else "no computer is left" if all(
                    p.step == "out" for p in self.P) else ""
            hold = self.why or here("pause")
            if hold and busy and not ordered:
                ordered = True
                for q in busy:
                    try:
                        self.order(q, "stop")
                    except farm.Trouble:
                        pass
            if came or busy:
                moved = time.time()
            if not left and not busy or self.why and not busy and (not self.under_way() or time.time() - moved > 300):
                break
            if here("pause") and not busy and not paused:
                paused = True
                say("PAUSED: all cards are free. Delete %s/pause and it goes on" % out)
            if not hold:
                if paused:
                    say("going on")
                ordered = paused = False
                for p in self.P:
                    if p.step == "out" or p.name in self.away:
                        continue
                    for q in p.programs:
                        if not q.batch:
                            B = self.batch(q, have)
                            try:
                                if B:
                                    self.start(q, B)
                            except farm.Trouble as e:
                                q.tries += 1
                                say("a program could not be started: %s" % e)
                                if q.tries >= 3:
                                    self.leave(p, "nothing can be started there")
            new = len(set(have) - self.first)
            if new > told[0] and (new in (1, 2, 5) or new - told[0] >= max(1,
                    len(self.F) // 20) or time.time() - told[1] > 600):
                told = new, time.time()
                v = loop.pace([t for f, t in have.items() if f not in self.first])
                say("%d of %d pictures%s; %s" % (len(set(self.F) & set(have)), len(self.F), ", one every %s, ready about %s (in %s)" % (span(v), clock(v * len(left)), span(v * len(left))) if v and left else "",
                    ", ".join("%s %d" % q for q in sorted(self.counts.items()))))
            time.sleep(0.5 if all(p.local for p in self.P) and time.time() - begin < 120 else 5)
        return self.finish(begin)

    def finish(self, begin):
        out, have = self.a.out, loop.done(self.a.out)
        if self.cleaner and self.cleaner.poll() is None:
            open(out + "/raw/stop", "w").close()
            self.cleaner.wait()
        for d in ("raw", "clean", "arrived", "exam"):
            if d != "exam" or not self.out:
                shutil.rmtree(out + "/" + d, ignore_errors=True)
        for n in ("stop", "share.run"):
            if os.path.exists(out + "/" + n):
                os.remove(out + "/" + n)
        if os.path.isdir(out + "/held") and not os.listdir(out + "/held"):
            os.rmdir(out + "/held")
        left = [f for f in self.F if f not in have]
        say("END: %d of %d pictures are there, %d of them drawn now in %s: %s%s%s" % (len(set(self.F) & set(have)), len(self.F), len(set(have) - self.first), span(time.time() - begin),
            ", ".join("%s %d" % q for q in sorted(self.counts.items())) or "nobody", "; too late %d" % self.late if self.late else "", "; ended by: " + self.why if self.why else ""))
        for n, why in self.out.items():
            say("left out: %s, %s" % (n, why))
        if self.open:
            say("not clear: %s, see %s/held" % (", ".join(map(str, sorted(self.open))), out))
        if left:
            say("the same command goes on with the missing ones")
            return 3 if self.why in ("stop", "time") else 1
        if not self.a.no_gate and len(have) >= 5:
            bad = gate.check(out, set(self.F))
            for f, q in bad.items():
                say("LOOK AT picture %d: %s" % (f, q))
            say("every picture was compared with its neighbours: %s" % ("nothing stands out" if not bad
                    else "%d stand out. Is it meant? If not: picture_gate %s --aside, then this command again" % (
                        len(bad), out)))
        if self.a.kind == "light":
            say("next: python kit.py run develop %s OUT.mp4 --camera" % out)
        return 0


def size_of(path):
    """'3840 x 2160' out of the head of a picture"""
    if path.endswith(".exr"):
        import OpenEXR

        with OpenEXR.File(path, header_only=True) as f:
            lo, hi = f.header()["dataWindow"]
        return "%d x %d" % (hi[0] - lo[0] + 1, hi[1] - lo[1] + 1)
    with open(path, "rb") as f:
        b = f.read(24)
    return "%d x %d" % (int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big"))


def main():
    p = argparse.ArgumentParser(prog="farm_share", description="python kit.py show farm_share", add_help=False)
    p.add_argument("--on", default="here")
    p.add_argument("--batch", type=int, default=0)
    p.add_argument("--shots", default="")
    p.add_argument("--limit", type=float, default=1.5)
    p.add_argument("--no-exam", action="store_true")
    p.add_argument("--also", default="")
    p.add_argument("--raw", default="")
    p.add_argument("--clean", choices=("gpu", "cpu"), default="gpu")
    own, rest = p.parse_known_args()
    a = loop.parse(rest)
    os.makedirs(a.out, exist_ok=True)
    frozen = a.out + "/frozen.blend"
    script = len(a.sources) > 1 or not a.sources[0].endswith(".blend")
    cold = script and os.path.exists(frozen) and bool(loop.done(a.out))
    loop.same_film(a.out, a.sources, dict(size=a.size, samples=a.samples, kind=a.kind, light=a.light), a.mix, cold)
    if script:
        if not cold:
            loop.freeze(a, frozen)
        a.sources = [frozen]
    S = Share(a, own)
    files = S.ask()
    say("%d pictures, %d files besides the scene, computers: %s" % (len(S.F), len(files),
            ", ".join("%s (%s)" % (q.name, "cards " + "+".join(q.cards) if q.cards else "processor") for q in S.P)))
    S.prepare(files)
    sys.exit(S.go())


if __name__ == "__main__":
    main()
