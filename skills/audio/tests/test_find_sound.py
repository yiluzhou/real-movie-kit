"""Does find_sound take only what may be used, and write down who made it? Against a small server of its own.

    python kit.py test test_find_sound             3 s, no net, no graphics card; must end with ALL RIGHT
"""

# kit: runs=python

import contextlib
import http.server
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import find_sound
import my_sounds
import numpy as np
import soundfile as sf

bad = []
D = tempfile.mkdtemp(dir=moviekit.temp()).replace("\\", "/")
b = io.BytesIO()
x = np.random.default_rng(1).normal(size=48000) * .001
x[24000:30000] += np.random.default_rng(2).normal(size=6000) * np.exp(-np.arange(6000) / 900) * .2
sf.write(b, x, 48000, format="WAV")
SOUND, ASKED = b.getvalue(), []


def ok(name, good, what=""):
    print("TEST", "ok " if good else "BAD", name, "" if good else what)
    good or bad.append(name)


def one(i, licence, seconds, maker, text):
    return {"id": i, "title": "Door " + i, "license": licence, "duration": seconds * 1000, "creator": maker,
            "filetype": "wav", "url": URL + "file/" + i, "foreign_landing_url": "https://example.org/" + i,
            "attribution": text}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        ASKED.append(s.path)
        if "/file/" in s.path:
            r = SOUND
        elif "?" in s.path:
            r = json.dumps({"result_count": 4, "results": list(ALL.values())}).encode()
        else:
            r = json.dumps(ALL[s.path.strip("/").split("/")[-1]]).encode()
        s.send_response(200)
        s.send_header("Content-Length", str(len(r)))
        s.end_headers()
        s.wfile.write(r)

    def log_message(s, *a):
        pass


v = http.server.HTTPServer(("127.0.0.1", 0), H)
URL = "http://127.0.0.1:%d/" % v.server_port
find_sound.API = URL + "audio/"
ALL = {q["id"]: q for q in (
    one("aaaaaa1", "cc0", 3, "Anna", '"Door aaaaaa1" by Anna is marked with CC0 1.0.'),
    one("bbbbbb2", "by", 4, "Ben", '"Door bbbbbb2" by Ben is licensed under CC BY 4.0.'),
    one("cccccc3", "by-nc", 4, "Carl", '"Door cccccc3" by Carl is licensed under CC BY-NC 4.0.'),
    one("dddddd4", "cc0", 90, "Dora", '"Door dddddd4" by Dora is marked with CC0 1.0.'))}
threading.Thread(target=v.serve_forever, daemon=True).start()
said = io.StringIO()
with contextlib.redirect_stdout(said):
    L = find_sound.find(["old", "door"], long=20.)
    find_sound.get(["aaaaaa1", "bbbbbb2", "cccccc3"], D + "/got")
ok("only CC0 and CC BY, nothing longer than asked", [q["id"] for q in L] == ["aaaaaa1", "bbbbbb2"], L)
q = urllib.parse.parse_qs(urllib.parse.urlparse(ASKED[0]).query)
ok("asks for the words and the licences, nothing else",
    q == {"q": ["old door"], "license": ["cc0,by"], "page_size": ["20"]}, q)
notes = open(D + "/got/CREDITS.md", encoding="utf-8").read()
files = sorted(f for f in os.listdir(D + "/got") if f.endswith(".wav"))
ok("two files came, the one not for every film was left out", len(files) == 2 and "left out" in said.getvalue(), files)
ok("whole, and with maker and page", all(open(D + "/got/" + f, "rb").read() == SOUND for f in files)
    and "Ben" in notes and "https://example.org/bbbbbb2" in notes and "Carl" not in notes, notes)
my_sounds.use(D + "/shelf")
with contextlib.redirect_stdout(said):
    a, c = (my_sounds.add(D + "/got/" + f, "door_%d" % i, "house", "a door") for i, f in enumerate(files))
ok("the shelf takes licence and maker over",
    a["licence"] == "cc0" and c["licence"] == "cc-by" and "Ben" in c["source"], (a, c))
ok("only Ben has to be named", len(my_sounds.credits()) == 1 and "Ben" in my_sounds.credits()[0], my_sounds.credits())
v.shutdown()
shutil.rmtree(D)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
