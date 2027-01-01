"""Does the one command of the kit do what it promises? Plain Python, no download from the net (a small server on this computer).

    python setup/test_kit.py            10 s; must end with ALL RIGHT

Checks: nothing is fetched without --yes; a broken download goes on where it stopped; a file with a wrong checksum is thrown
away; an archive cannot write outside its folder; settings are found in the right order; a missing download says what it is;
search, manual and index work.
"""

import hashlib
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = tempfile.mkdtemp(prefix="test_kit_").replace("\\", "/")
bad = []


def say(what, ok, more=""):
    print("TEST %s  %s %s" % ("ok " if ok else "BAD", what, more))
    if not ok:
        bad.append(what)


# a small copy of the kit with downloads of its own
K = W + "/kit"
os.makedirs(K + "/setup")
os.makedirs(K + "/skills/light/scripts")
shutil.copytree(ROOT + "/lib", K + "/lib", ignore=shutil.ignore_patterns("__pycache__"))
shutil.copy(ROOT + "/kit.py", K)
with open(K + "/skills/light/scripts/hello_lamp.py", "w", encoding="utf-8") as f:
    f.write('"""Switches a green lantern on, for tests only.\n\n    python kit.py run hello_lamp WORD\n"""\n\n# kit: runs=python needs=thing card=no\n\nimport os\nimport sys\n\nsys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))\nimport moviekit\n\nprint("lantern", sys.argv[1], os.path.basename(moviekit.store("thing", "inside.txt")), moviekit.temp() == os.environ["TEMP"].replace("\\\\", "/"))\n')


def packed(names):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n in names:
            z.writestr(n, "x" * 1000)
    return b.getvalue()


FILES = {"/good.zip": packed(["top/inside.txt", "top/deep/b.txt"]), "/evil.zip": packed(["../../outside.txt"]), "/big.bin": os.urandom(3 << 20)}
asked = []


class Server(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        d, r = FILES[self.path], self.headers.get("Range")
        asked.append((self.path, r))
        at = int(r.split("=")[1].split("-")[0]) if r else 0
        self.send_response(206 if r else 200)
        self.send_header("Content-Length", str(len(d) - at))
        self.end_headers()
        if self.path == "/big.bin" and not r:                     # the line breaks in the middle, once
            self.wfile.write(d[:1 << 20])
            self.wfile.flush()
            self.connection.close()
        else:
            self.wfile.write(d[at:])


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d" % server.server_port
sha = lambda n: hashlib.sha256(FILES[n]).hexdigest()
item = lambda i, **k: dict(id=i, name="The " + i, what="for tests", licence="CC0", size="1 KB", **k)
json.dump(dict(items=[
    item("thing", check="inside.txt", files=[dict(url=url + "/good.zip", sha256=sha("/good.zip"), strip=1)]),
    item("evil", files=[dict(url=url + "/evil.zip")]),
    item("wrong", files=[dict(url=url + "/good.zip", sha256="0" * 64)]),
    item("big", files=[dict(url=url + "/big.bin", sha256=sha("/big.bin"))]),
    item("pair", after=["thing"], files=[dict(url=url + "/good.zip", into="sub", strip=1)]),
]), open(K + "/setup/downloads.json", "w"))
env = {k: v for k, v in os.environ.items() if not k.startswith("MOVIEKIT")}
env.update(HOME=W + "/home", USERPROFILE=W + "/home", MOVIEKIT_SETTINGS="", PYTHONUTF8="1")
env.pop("MOVIEKIT_SETTINGS")


def kit(*a, **k):
    r = subprocess.run([sys.executable, K + "/kit.py", *a], capture_output=True, text=True, encoding="utf-8", env={**env, **k}, cwd=W)
    return r.returncode, r.stdout + r.stderr


store = W + "/store"
c, t = kit("setup", "--store", store)
say("setup writes the settings beside the kit", c == 0 and json.load(open(K + "/settings.local.json"))["store"] == store)
c, t = kit("get", "thing")
say("without --yes nothing is fetched", c == 3 and not asked and "CC0" in t and url in t)
c, t = kit("run", "hello_lamp", "on")
say("a tool whose download is missing says what it is", c != 0 and "kit.py\" get thing --yes" in t and "CC0" in t)
c, t = kit("get", "thing", "--yes")
say("fetched, checked, unpacked without its top folder", c == 0 and os.path.exists(store + "/thing/inside.txt") and "checksum right" in t)
kit("use", "env-base", sys.executable)
c, t = kit("run", "hello_lamp", "on")
say("the tool runs, its scratch folder lies in the store", "lantern on inside.txt True" in t, t.strip()[-60:])
c, t = kit("get", "big", "--yes")
say("a broken download goes on where it stopped", c == 0 and ("/big.bin", "bytes=%d-" % (1 << 20)) in asked and open(store + "/big/big.bin", "rb").read() == FILES["/big.bin"])
c, t = kit("get", "wrong", "--yes")
say("a wrong checksum: refused and thrown away", c != 0 and "checksum" in t and not os.path.exists(store + "/wrong/inside.txt"))
c, t = kit("get", "evil", "--yes")
say("an archive cannot write outside its folder", c != 0 and "unsafe" in t and not os.path.exists(W + "/outside.txt") and not os.path.exists(store + "/outside.txt"))
shutil.rmtree(store + "/thing")
c, t = kit("get", "pair", "--yes")
say("what it needs comes first", c == 0 and os.path.exists(store + "/thing/inside.txt") and os.path.exists(store + "/pair/sub/inside.txt"))
c, t = kit("index")
c, t = kit("find", "a", "green", "lantern")
say("find leads to the tool", "hello_lamp" in t.split("PAGES")[0])
c, t = kit("show", "hello_lamp")
say("show prints the manual and what is there", "for tests only" in t and "needs thing: is here" in t)
json.dump(dict(store=W + "/other"), open(W + "/mine.json", "w"))
say("the environment variable wins", kit("where", "store", MOVIEKIT_SETTINGS=W + "/mine.json")[1].strip() == W + "/other")
os.makedirs(W + "/home/.claude/plugins")
shutil.copytree(K, W + "/home/.claude/plugins/kit", ignore=shutil.ignore_patterns("settings.local.json"))
r = subprocess.run([sys.executable, W + "/home/.claude/plugins/kit/kit.py", "setup"], capture_output=True, text=True, env=env, encoding="utf-8")
say("as a plugin it keeps settings and store outside the plugin", os.path.exists(W + "/home/.real-movie-kit/settings.json") and os.path.isdir(W + "/home/real-movie-store"), r.stderr[-200:])
server.shutdown()
shutil.rmtree(W, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(1 if bad else 0)
