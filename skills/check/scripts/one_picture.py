"""Finds things that look wrong in ONE picture only, for 1/24 of a second, also small ones and beside quick movement.

A thing that is black, unlit, missing or doubled for a single picture. Stills do not show it, because all neighbours are
right, and in motion one only has the feeling that something flashed.

    python kit.py run one_picture FOLDER|FILM.mp4 [--sheet OUT.jpg] [--from 0 --to 5263] [--n 40] [--cuts CUTS.json]
        [--jobs 2] [--name "%05d.png"]

    FOLDER        numbered pictures of any size. Repeat it while pictures arrive: small copies are kept in the store
    --sheet       before / the picture / after for the strongest spots. Look at every one: a fault is a thing with a
                  wrong colour; sparks, blinking lamps and things that really appear are listed as well
    --cuts        the picture numbers at which a new shot begins, counted like the pictures (film_pages writes such a
                  list for a film). Without it a fault in the first or last picture of a shot can be missed
    --n 40        how many spots are listed and shown           --jobs 2     so many programs at the same time

How: colours of a picture that are nowhere near in the one before and nowhere near in the one after, and colours of both
neighbours that are nowhere near in the picture. Things that only move do not count, however quick they are.
It found a golden weathercock that was black for one picture in the middle of a good shot: it had just come to rest in a
shot in which nothing else changed. Cure: let such a thing swing on invisibly, by .05 degrees.
Measured: .2 s a picture and job, .4 s the first time, when 4K pictures have to be made small. Strength 9 is the floor;
in the test a black thing of 24 pixels in a picture 640 wide has 130, a missing ball 76, the good row 13 to 16.
"""

# kit: runs=python card=no test=test_pictures

import argparse
import json
import os
import sys
from multiprocessing import Pool

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import pictures

WIDE, FLOOR = 480, 9


def far(A, B, r=22, step=2):
    """for every point of A: how far its colour is from the most similar one of B within r points. What moved gives 0"""
    h, w = A.shape[:2]
    P = [c.copy() for c in cv2.split(cv2.copyMakeBorder(B, r, r, r, r, cv2.BORDER_REPLICATE))]
    Q, m = cv2.split(A), np.full((h, w), 255, np.uint8)
    D = [np.empty((h, w), np.uint8) for _ in range(3)]
    for y in range(0, 2 * r + 1, step):
        for x in range(0, 2 * r + 1, step):
            for c in range(3):
                cv2.absdiff(Q[c], P[c][y:y + h, x:x + w], D[c])
            cv2.max(D[0], D[1], D[0])
            cv2.max(D[0], D[2], D[0])
            cv2.min(m, D[0], m)
    return m.astype(np.float32)


def stretch(job):
    """the spots of some neighbouring pictures: (strength, size, picture, x, y as shares of the picture)"""
    path, name, lo, hi, cuts = job
    cv2.setNumThreads(1)
    P, V, out = pictures.Pictures(path, name), {}, []
    shot = lambda g: sum(c <= g for c in cuts)

    def get(g):
        if g not in V:
            x = P.small(g) if g >= 0 else None
            V[g] = None if x is None else cv2.GaussianBlur(cv2.resize(x, (WIDE, round(WIDE * x.shape[0] / x.shape[1])),
                    interpolation=cv2.INTER_AREA), (0, 0), .8)
        return V[g]

    near = lambda f, steps: [g for g in (f + k for k in steps) if shot(g) == shot(f) and get(g) is not None]
    for f in range(lo, hi + 1):
        V.pop(f - 3, None)
        n = near(f, (-1, 1))
        if get(f) is None or not n:
            continue
        new, gone = [far(V[f], V[g]) for g in n], [far(V[g], V[f]) for g in n]
        if len(n) == 1:  # first or last picture of a shot: the next one but one has to help
            new += [far(V[f], V[g]) for g in near(f, (-2, 2))]
        for kind, L in (('new', new), ('gone', gone)):
            if kind == 'gone' and len(n) == 1:
                continue
            k = cv2.blur(np.minimum.reduce(L), (5, 5))
            h, w = k.shape
            for _ in range(2):
                m = k.max()
                if m < FLOOR:
                    break
                y, x = np.unravel_index(k.argmax(), k.shape)
                box = np.s_[max(0, y - 30):y + 30, max(0, x - 30):x + 30]
                out.append((float(m), int((k[box] > FLOOR).sum()), f, x / w, y / h))
                k[box] = 0
    return out


def sheet(P, spots, out):
    """before, the picture, after; three spots in a row"""
    cells = []
    for m, size, f, x, y in spots:
        row = []
        for g in (f - 1, f, f + 1):
            im = P.small(g) if g >= 0 else None
            if im is None:
                im = np.zeros_like(P.small(f))
            h, w = im.shape[:2]
            x0, y0 = min(max(int(x * w) - 90, 0), max(w - 180, 0)), min(max(int(y * h) - 60, 0), max(h - 120, 0))
            row.append(cv2.resize(im[y0:y0 + 120, x0:x0 + 180], (270, 180), interpolation=cv2.INTER_CUBIC))
        row = np.hstack(row)
        cv2.putText(row, '%05d  %.0f' % (f, m), (5, 16), 0, .5, (0, 0, 255), 1, cv2.LINE_AA)
        row[:, -4:] = 255
        cells.append(row)
    while len(cells) % 3:
        cells.append(np.zeros_like(cells[0]))
    page = np.vstack([np.hstack(cells[i:i + 3]) for i in range(0, len(cells), 3)])
    cv2.imencode('.jpg', page, [1, 90])[1].tofile(out)
    print('look at', os.path.abspath(out).replace('\\', '/'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    A = ap.add_argument
    A('source')
    A('--from', dest='first', type=int)
    A('--to', dest='last', type=int)
    A('--sheet')
    A('--n', type=int, default=40)
    A('--cuts')
    A('--jobs', type=int, default=2)
    A('--name')
    a = ap.parse_args()
    P = pictures.Pictures(a.source, a.name)
    lo = P.numbers[0] if a.first is None else a.first
    hi = P.numbers[-1] if a.last is None else a.last
    cuts = sorted(json.load(open(a.cuts, encoding='utf-8'))) if a.cuts else []
    P.prepare(max(lo - 2, 0), min(hi + 2, P.numbers[-1]))
    step = max(24, (hi - lo + 1) // (a.jobs * 4))
    jobs = [(a.source, a.name, i, min(i + step - 1, hi), cuts) for i in range(lo, hi + 1, step)]
    if a.jobs > 1 and len(jobs) > 1:
        with Pool(a.jobs) as pool:
            found = pool.map(stretch, jobs, chunksize=1)
    else:
        found = [stretch(j) for j in jobs]
    R = sorted((s for part in found for s in part), reverse=True)
    print('%d spots in the pictures %d to %d; strength, size (points of %d in a row), picture, left, top' % (
            len(R), lo, hi, WIDE))
    for m, size, f, x, y in R[:a.n]:
        print('%6.1f %5d  %05d  %.2f %.2f' % (m, size, f, x, y))
    if a.sheet and R:
        sheet(P, R[:a.n], a.sheet)


if __name__ == '__main__':
    main()
