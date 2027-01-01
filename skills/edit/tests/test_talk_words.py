"""From a spoken talk to the cut one and back: are the words found where they are spoken, and whole after the cut?

    python kit.py test test_talk_words          processor, 4 GB of memory, 2 to 4 minutes; must end with ALL RIGHT

The voice that the computer has built in speaks four sentences with known pauses; a sentence, a false start and a word in
the middle are struck; then the cut talk is written down once more.
"""

# kit: runs=voice needs=whisper-turbo slow=200s

import json, os, re, shutil, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np
import soundfile as sf
import scratch_voice, talk_words

if not scratch_voice.voices():
    print("SKIPPED: this computer has no built-in voice")
    sys.exit(0)
bad, D = [], moviekit.temp("test_talk_words")
shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)


def ok(name, good, what=""):
    print(("ok    " if good else "WRONG ") + name + "  " + str(what), flush=True)
    good or bad.append(name)


SAY = [("So this is the old kitchen of the house.", 1.6), ("The table, the table was made by my grandfather.", 1.1),
    ("It is heavy, and nobody can lift it alone.", .9), ("We still eat here every Sunday.", .6)]
x, T = [np.zeros(8000)], []
for i, (t, p) in enumerate(SAY):
    scratch_voice.speak(t, D + "/%d.wav" % i)
    y, sr = sf.read(D + "/%d.wav" % i)
    k = np.flatnonzero(np.abs(y) > .01)
    y = y[k[0]:k[-1]]
    y = np.interp(np.arange(0, len(y), sr / 16000), np.arange(len(y)), y)
    n = sum(map(len, x))
    T.append((n / 16000, (n + len(y)) / 16000))
    x += [y, np.zeros(int(p * 16000))]
x = np.concatenate(x)
sf.write(D + "/talk.wav", x + np.random.default_rng(1).normal(0, .0008, len(x)), 16000)
bare = lambda w: re.sub(r"\W", "", w).lower()

J = talk_words.words(D + "/talk.wav")
json.dump(J, open(D + "/w.json", "w"))
print(J["words"])
said = [bare(w) for t, _ in SAY for w in t.split()]
got = [bare(w) for w, _, _ in J["words"]]
ok("every word is found", got == said, " ".join(got))
ok("moments only go forward", all(b > a for _, a, b in J["words"]) and all(
        q[1] >= p[1] for p, q in zip(J["words"], J["words"][1:])))

base = [moviekit.python("base"), moviekit.skill("edit", "scripts", "talk.py")]
run = lambda *a: subprocess.run(base + list(a), capture_output=True, text=True, encoding="utf-8", env=moviekit.child_env())
r = run("page", D + "/w.json", D + "/t.txt")
text = open(D + "/t.txt", encoding="utf-8").read()
print(text)
P = [float(q) for q in re.findall(r"\[pause ([\d.]+)", text.split("\n", 2)[2])]
ok("the pauses are as long as they were", len(P) == 5 and max(abs(a - b) for a, b in zip(P[1:], [p for _, p in SAY])) < .15,
    (P, [p for _, p in SAY]))
if got == said:
    a = text.index("It is heavy")
    b = text.index("alone.", a) + 6
    open(D + "/t.txt", "w", encoding="utf-8").write(text[:a].replace("The table, the", "~~The table,~~ the") + "~~" + text[a:b] + "~~" + text[b:].replace("every Sunday", "~~every~~ Sunday"))
    r = run("cut", D + "/t.txt", D + "/out.wav")
    print(r.stdout, r.stderr[-400:])
    json.dump(talk_words.words(D + "/out.wav"), open(D + "/a.json", "w"))
    r = run("proof", D + "/t.txt", D + "/a.json")
    ok("after the cut every word is still whole", r.returncode == 0 and "all heard again" in r.stdout, r.stdout.strip())

print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad))
shutil.rmtree(D, ignore_errors=True) if not bad else print("files in", D)
sys.exit(bool(bad))
