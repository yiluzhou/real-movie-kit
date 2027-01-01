"""Puts the same view after every single change into one row, with a piece in full size and the numbers of real photos
under it.

For "it looks fake and I cannot say why": add nothing, compare with three real photos of such a place, choose three
differences (one in shape, one in surface, one in light) and change one after the other, from the same camera with the
same fixed exposure.

    python kit.py run row OUT.jpg original.png +dust.png +lamp.png [--crop 0.40,0.45] [--like hall | --photos FOLDER]

    --crop 0.5,0.5     middle of the piece in full size, as shares of the picture
    --like hall        one of the measured kinds of real photos (`ruler kinds`)
    --photos FOLDER    own real photos of such a place

The file names become the labels. Under every picture stands how many of the nine measures of `ruler` lie inside the
range of the real photos, and which do not. It also says how much each picture differs from the first, and EQUAL when
a change did not arrive at all. What makes it worse is taken back.

Same camera, exposure, size and samples for all pictures, at least 960 pixels wide: smaller or noisier pictures seem
to have more fine detail. Pictures of less than twice the width of their column: the piece is shown enlarged, and it
says how much.

Example: a laboratory bench as one usually starts, three soft lamps: 4 of 9 as in real photos; with one sun through a
window, all walls and worn plaster: 9 of 9.
"""

# One change at a time in a row of four: idea from an article by Brucky (@danikkk_wqs). The ruler: see ruler.py.

# kit: runs=python card=no test=test_ruler from=gary-hometown-3d,zero-crew-studio

import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import ruler as R


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out')
    ap.add_argument('pictures', nargs='+')
    ap.add_argument('--crop', default='0.5,0.5')
    ap.add_argument('--like', default='')
    ap.add_argument('--photos', default='')
    a = ap.parse_args()
    ims = [Image.open(p).convert('RGB') for p in a.pictures]
    if len({i.size for i in ims}) > 1:
        sys.exit('the pictures have different sizes: ' + ', '.join('%dx%d' % i.size for i in ims))
    first = np.asarray(ims[0], int)
    for p, im in zip(a.pictures[1:], ims[1:]):  # two results that are equal: the switch did nothing
        q = np.abs(np.asarray(im, int) - first)
        print('ROW %s: %s' % (os.path.basename(p),
                'EQUAL to %s, your change did not arrive' % os.path.basename(a.pictures[0]) if not q.any()
                else 'differs from the first by %.1f of 255 on average, %.0f %% of the picture by more than 4' % (
                    q.mean(), 100 * (q.max(2) > 4).mean())))
    # {measure: (lowest, middle, highest)}
    ref = R.reference(a.like, a.photos)[1] if a.like or a.photos else None
    font = lambda k: ImageFont.truetype(moviekit.font(), k)
    n = len(ims)
    w = min(1100, 2560 // n - 8)
    h, W, H = round(w * ims[0].size[1] / ims[0].size[0]), *ims[0].size
    cx, cy = (float(v) for v in a.crop.split(','))
    # of a small picture the piece in full size would be the whole picture again
    zoom = 1 if W >= 2 * w else 2 if W >= 1.4 * w else 3
    ch, pw, ph = h, w // zoom, h // zoom
    x0, y0 = int(np.clip(cx * W - pw / 2, 0, max(W - pw, 0))), int(np.clip(cy * H - ph / 2, 0, max(H - ph, 0)))
    page = Image.new('RGB', (n * (w + 8) + 8, 40 + h + 8 + ch + (190 if ref is not None else 10)), (24, 26, 30))
    d = ImageDraw.Draw(page)
    for i, (p, im) in enumerate(zip(a.pictures, ims)):
        x, name = 8 + i * (w + 8), os.path.splitext(os.path.basename(p))[0]
        d.text((x + 4, 6), name, font=font(22), fill=(255, 240, 90))
        page.paste(im.resize((w, h), Image.LANCZOS), (x, 40))
        piece = im.crop((x0, y0, min(x0 + pw, W), min(y0 + ph, H)))
        page.paste(piece.resize((piece.size[0] * zoom, piece.size[1] * zoom), Image.LANCZOS) if zoom > 1 else piece,
            (x, 48 + h))
        d.text((x + 6, 50 + h), 'piece, %s' % ('full size' if zoom == 1 else '%d times enlarged' % zoom),
            font=font(15), fill=(255, 240, 90), stroke_width=2, stroke_fill=(0, 0, 0))
        if ref is None:
            continue
        m = R.measure(R.load(p))
        bad = []
        for k, v in m.items():
            lo, _, hi = ref[k]
            if R.outside(v, lo, hi):
                bad.append('%s: %.0f (real %.0f to %.0f)' % (R.WHAT[k][0].split(',')[0], v, lo, hi))
        good = len(m) - len(bad)
        d.text((x + 4, 54 + h + ch), '%d of %d as in real photos' % (good, good + len(bad)), font=font(20),
            fill=(140, 230, 140))
        for j, t in enumerate(bad[:6]):
            d.text((x + 4, 82 + h + ch + 22 * j), t, font=font(16), fill=(240, 170, 120))
        print('ROW %-24s %d of %d as in real photos%s' % (name, good, good + len(bad),
                ('; not: ' + '; '.join(bad)) if bad else ''))
    if ref is not None and W < 960:
        print('ROW the pictures are only %d pixels wide: the counts are rough, take at least 960' % W)
    page.save(a.out, quality=91)
    print('look at', os.path.abspath(a.out).replace('\\', '/'), '%d x %d' % page.size)


if __name__ == '__main__':
    main()
