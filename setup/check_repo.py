"""Is the kit itself in order? Run it before every commit; GitHub runs it after every push.

    python setup/check_repo.py

Checks without any download: every Python file can be read, every list parses, every tool has a manual and a kit line whose
words exist, names are unique, links in the guides lead somewhere, every skill has a proper head, nothing is too big,
no path of somebody's own computer is left. Ends with ALL RIGHT or the list of what is wrong.
"""

import ast
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
sys.path.insert(0, ROOT)
import kit

MOST = 300_000                                         # bytes of one file
LARGER = {"resources/catalog.json": 600_000, "skills/look/scripts/film/LICENSE": 40_000}
RUNS = {"python", "module-python", "torch", "optics", "voice", "blender", "module", "node", "bash", "kimodo"}
HOME = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!<|NAME|YOU)[A-Za-z]|/home/(?!user|NAME|me/)[a-z]+/|/Users/(?!NAME|you)[a-z]+/")


def files():
    r = subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, encoding="utf-8")
    L = r.stdout.split("\n") if r.returncode == 0 else [os.path.relpath(p, ROOT).replace("\\", "/") for p in glob.glob(ROOT + "/**/*", recursive=True)]
    return [f for f in L if f and os.path.isfile(ROOT + "/" + f)]


def main():
    bad, F = [], files()
    total = 0
    for f in F:
        n = os.path.getsize(ROOT + "/" + f)
        total += n
        if n > LARGER.get(f, MOST):
            bad.append("%s: %d KB is too big" % (f, n // 1000))
        if f.endswith((".png", ".jpg", ".jpeg", ".npz", ".webp", ".gif", ".ply", ".gz")):
            continue
        try:
            t = open(ROOT + "/" + f, encoding="utf-8").read()
        except UnicodeDecodeError:
            bad.append(f + ": not UTF-8 text")
            continue
        if "\r" in t:
            bad.append(f + ": Windows line ends")
        if HOME.search(t) and f != "setup/check_repo.py":
            bad.append("%s: a path of somebody's own computer: %s" % (f, HOME.search(t)[0]))
        if f.endswith(".py"):
            try:
                ast.parse(t)
            except SyntaxError as e:
                bad.append("%s: %s" % (f, e))
        if f.endswith(".json"):
            try:
                json.loads(t)
            except ValueError as e:
                bad.append("%s: %s" % (f, e))
        if f.endswith(".md"):
            for link in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", re.sub(r"```.*?```", "", t, flags=re.S)):
                if not re.match(r"[a-z]+:", link) and not os.path.exists(os.path.normpath(os.path.join(ROOT, os.path.dirname(f), link))):
                    bad.append("%s: link to nothing: %s" % (f, link))
    have = {d["id"] for d in kit.mk.downloads().values()}
    T = kit.scan()
    names = [t["name"] for t in T] + [os.path.splitext(os.path.basename(f))[0] for f in F if re.match(r"skills/[^/]+/(tests|examples)/[^/]+\.(py|mjs)$", f)]
    known = have | set(kit.mk.downloads()) | {"objects"}
    for f in [f for f in F if f.endswith(".md")]:
        for l in open(ROOT + "/" + f, encoding="utf-8"):
            asked = [q for m in re.findall(r"kit\.py get ((?:[a-z0-9-]+ ?)+)", l) for q in m.split() if not q.startswith("-")]
            if f == "docs/SETUP.md" and l.startswith("| ") and "(`" in l.split("|")[1]:
                asked += re.findall(r"`([a-z0-9-]+)`", l.split("|")[2])              # the table: what to fetch for which skill
            bad += ["%s: no download is called %s" % (f, q) for q in asked if q not in known]
    bad += ["two files are called " + n for n in sorted({n for n in names if names.count(n) > 1})]
    for t in T:
        doc, info = kit.head(ROOT + "/" + t["file"])
        if t["runs"] not in RUNS:
            bad.append("%s: kit line says runs=%s" % (t["file"], t["runs"]))
        if len(doc) < 80:
            bad.append(t["file"] + ": no manual in its head")
        bad += ["%s: needs=%s is not in setup/downloads.json" % (t["file"], n) for n in t["needs"] if n not in have]
        if info.get("test") and not info["test"].startswith("self") and not glob.glob("%s/skills/*/tests/%s.*" % (ROOT, info["test"])):
            bad.append("%s: there is no test %s" % (t["file"], info["test"]))
    S = ROOT + "/resources/sources.json"
    ids = {s["id"] for s in json.load(open(S, encoding="utf-8"))} if os.path.exists(S) else set()
    bad += ["%s: from=%s is not in resources/sources.json" % (t["file"], n) for t in T for n in t["sources"] if n not in ids]
    for s in kit.ORDER:
        p = "%s/skills/%s/SKILL.md" % (ROOT, s)
        if not os.path.exists(p):
            bad.append("skills/%s: no SKILL.md" % s)
            continue
        m = re.match(r"---\nname: (\S+)\ndescription: (.+)\n---\n", open(p, encoding="utf-8").read())
        if not m or m[1] != s:
            bad.append("skills/%s: the head of SKILL.md is not name, description" % s)
        elif len(m[2]) > 1400:
            bad.append("skills/%s: description of %d letters is cut off by Claude Code" % (s, len(m[2])))
    r = subprocess.run([sys.executable, ROOT + "/setup/write_pages.py", "check"], capture_output=True, text=True, encoding="utf-8")
    bad += [q for q in r.stdout.split("\n") if q.startswith("BAD")]
    index = open(ROOT + "/index.json", encoding="utf-8").read() if os.path.exists(ROOT + "/index.json") else "[]"
    if json.loads(index) != T:
        bad.append("index.json is old: python kit.py index")
    for b in bad:
        print("WRONG  " + b)
    print("%d files, %.1f MB, %d tools, %d skills" % (len(F), total / 1e6, len(T), len(kit.ORDER)))
    print("ALL RIGHT" if not bad else "WRONG: %d points" % len(bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
