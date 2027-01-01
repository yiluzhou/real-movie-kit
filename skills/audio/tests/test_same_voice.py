"""Does same_voice tell two built-in voices of this computer apart, and know one of them again?

    python kit.py test test_same_voice             1 minute, processor; must end with ALL RIGHT
"""

# kit: runs=voice needs=qwen3-tts-base slow=60s

import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import same_voice
import scratch_voice

T = ["The old door opens slowly, and the morning light falls on the kitchen floor.",
     "Nobody had been in this house for many years, but the clock was still ticking.",
     "She put the cup down, looked out of the window and waited for the rain to stop."]
V, D, bad = scratch_voice.voices(), moviekit.temp("test_same_voice_%d" % os.getpid()) + "/", []


def ok(name, good, what=""):
    print("TEST", "ok " if good else "BAD", name, what)
    good or bad.append(name)


if len(V) < 2:
    print("TEST ok  this computer has no two voices: nothing to test")
else:
    for v in (0, 1):
        for i, t in enumerate(T):
            scratch_voice.speak(t, D + "%d_%d.wav" % (v, i), voice=v)
    f = lambda v, i: D + "%d_%d.wav" % (v, i)
    R = same_voice.compare(f(0, 0), [f(0, 1), f(0, 2), f(1, 1), f(1, 2)], [f(1, 0)])
    ok("the same voice with other words: far above 0", min(q[1] for q in R[:2]) > 30, [round(q[1]) for q in R])
    ok("the other voice: near 0", max(abs(q[1]) for q in R[2:]) < 20, [round(q[1]) for q in R])
    ok("pitch: the same within 1.5 half tones, the other one not",
       max(abs(q[2]) for q in R[:2]) < 1.5 < min(abs(q[2]) for q in R[2:]), [round(q[2], 1) for q in R])
shutil.rmtree(D)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
