"""Compares every picture of a finished film with the one it was made from, and names black, missing and doubled ones.

The encoder writes black without an error when a picture cannot be read, for example while main memory is short; and a
list that lost one file shifts everything behind it.

    python kit.py run film_vs_pictures FILM.mp4 FOLDER [--name "%05d.png"] [--part 0,0.1,1,0.7]

    FOLDER     the numbered pictures the film was encoded from: the film begins with the lowest number
    --part     compare only this part (left, top, width, height as shares), for example without captions

Strong differences belong only to fades that the encoding added. The list "looks more like a neighbour" must be empty.
Processor only. The small copies of one_picture are used again, otherwise every picture is read once: 4K about .2 s.
"""

# kit: runs=python card=no test=test_pictures

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import pictures

W = 160


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('film')
    ap.add_argument('folder')
    ap.add_argument('--name')
    ap.add_argument('--part', default='0,0,1,1')
    a = ap.parse_args()
    F, P = pictures.Pictures(a.film), pictures.Pictures(a.folder, a.name)
    H = int(round(W * F.height / F.width))
    left, top, wide, high = (float(v) for v in a.part.split(','))
    cut = np.s_[int(top * H):max(int((top + high) * H), 1), int(left * W):max(int((left + wide) * W), 1)]
    V = [im[cut].astype(np.float32) for _, im in F.run(0, len(F.numbers) + 5, W)]

    def original(f):
        return cv2.resize(P.small(f), (W, H), interpolation=cv2.INTER_AREA)[cut].astype(np.float32)

    with ThreadPoolExecutor(4) as pool:
        T = list(pool.map(original, P.numbers))
    gaps = [b for a_, b in zip(P.numbers, P.numbers[1:]) if b != a_ + 1]
    print('pictures in the film: %d, in the folder: %d%s' % (len(V), len(T),
            '; the folder has gaps before ' + ', '.join(map(str, gaps[:10])) if gaps else ''))
    n = min(len(V), len(T))
    off = lambda x, y: float(np.abs(x - y).mean())
    D = np.array([off(V[i], T[i]) for i in range(n)])
    print('difference: middle %.2f, largest %.2f; strongest: %s' % (np.median(D), D.max(),
            ', '.join('%d (%.1f)' % (P.numbers[i], D[i]) for i in np.argsort(-D)[:12])))
    wrong = [P.numbers[i] for i in range(1, n - 1) if min(off(V[i], T[i - 1]), off(V[i], T[i + 1])) < D[i] - .3]
    alone = [P.numbers[i] for i in range(n) if D[i] > max(8, 6 * np.median(D))]
    print('looks more like a neighbour: %s' % (', '.join(map(str, wrong[:30])) or 'none'))
    print('far from its original: %s' % (', '.join(map(str, alone[:30])) or 'none'))
    good = len(V) == len(T) and not wrong and not alone and not gaps
    print('the film holds every picture, in order' if good else 'LOOK at the numbers above')
    sys.exit(0 if good else 1)


if __name__ == '__main__':
    main()
