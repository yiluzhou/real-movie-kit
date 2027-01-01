"""Do the lips meet where an m, b or p is, is the mouth shut in a pause, and do Blender's keys follow?

    python kit.py test test_mouths             about 4 s; must end with ALL RIGHT
"""

# kit: runs=blender

import os
import random
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import mouths

bad = []


def say(good, text, more=""):
    print("TEST %s  %s  %s" % ("ok " if good else "BAD", text, more))
    good or bad.append(text)


S = lambda w: " ".join(s for s, _ in mouths.sounds(w))
for w, want in (("mama", "closed open closed open"), ("food", "lip pucker teeth"), ("cake", "teeth open teeth"), ("home", "round closed"),
                ("you", "pucker"), ("five", "lip wide lip"), ("show", "round"), ("apple", "open closed tongue")):
    say(S(w) == want, "the word %s" % w, S(w))
fps, n = 24, 120
words = [["Mama", .5, 1.0], ["bought", 1.0, 1.4], ["five", 1.4, 1.9], ["bumblebees", 3.0, 3.5]]
loud = np.array([.8 if any(a <= i / fps < b for _, a, b in words) else 0 for i in range(n)])
row, o = mouths.shapes(words, loud, fps, n)
say(all(s == "rest" for s in row[:10] + row[50:68] + row[90:]), "shut in the pauses")
first = row.index("closed") / fps
say(abs(first - (.5 - mouths.EARLY)) < 1.1 / fps, "the first m, .05 s before its sound", "%.3f s" % first)
closings = sum(a != "closed" and b == "closed" for a, b in zip(row, row[1:]))
say(closings == 2 + 1 + 3, "every m, b, p closes the lips: two in Mama, one in bought, three in bumblebees", closings)
runs = [len(q) for q in "".join("x" if a == b else "x " for a, b in zip(row, row[1:])).split()]
single = [s for i, s in enumerate(row[1:-1], 1) if s != row[i - 1] and s != row[i + 1]]
say(all(s == "closed" for s in single), "no other shape stands for a single picture", single)
say(all(q == 0 for s, q in zip(row, o) if s in ("rest", "closed")) and min(q for s, q in zip(row, o) if s not in ("rest", "closed")) >= .15, "open only when the shape is open")
six, _ = mouths.shapes(words, loud, fps, n, less=True)
say(set(six) <= {"rest", "closed", "teeth", "open", "wide", "pucker"}, "with six shapes", sorted(set(six)))
sung, _ = mouths.shapes([["moon", 1.0, 3.0]], np.ones(n), fps, n, sung=True)
say(sung.count("pucker") > 40, "a long sung note keeps its vowel", "%d of 48 pictures" % sung.count("pucker"))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add()
h = bpy.context.object
for k in ("Basis", "rest", "closed", "teeth", "open", "wide", "pucker"):
    h.shape_key_add(name=k)
mouths.drive(h, dict(fps=fps, shapes=row, open=o), first=1)
K = h.data.shape_keys.key_blocks
wrong = 0
for i, s in enumerate(row):
    bpy.context.scene.frame_set(1 + i)
    want = s if s in K else mouths.LESS[s]
    top = max((k for k in K if k.name != "Basis"), key=lambda k: k.value)
    wrong += top.name != want
say(wrong == 0, "Blender: in every picture the right key is the strongest", "%d wrong" % wrong)
print("ALL RIGHT" if not bad else "WRONG: %d" % len(bad))
