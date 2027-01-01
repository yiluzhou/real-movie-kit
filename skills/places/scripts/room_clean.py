"""Takes real names, makers' signs and foreign words out of the pictures of a furnished room; once, after room_unpack.

    python kit.py run room_clean AI57_009            writes ROOM/plain/cleaned.jpg: look at it

What has to go was found by looking at every picture (sheet_*.jpg): real wineries, a real radio maker, a copy of a
famous whiskey label, the makers' own sign, names of beers. Kinds of drink (BOURBON, MERLOT) are no names: they stay
readable as labels. Magazines with real covers and real people are left out of the scene instead (room.py, GONE).
Another room needs its own list here: look at its sheets first.
"""

# kit: runs=python card=no from=evermotion-rooms

import sys, os, json, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import room_list

if len(sys.argv) < 2:
    sys.exit(__doc__)
D = room_list.folder(sys.argv[1]) + '/plain/'
ROOM = json.load(open(D + 'room.json', encoding='utf8'))['room']
if os.path.exists(D + 'cleaned.json'):
    sys.exit('this room is clean already; to do it again run room_unpack first')
P = {p['i']: (n, p) for n, p in json.load(open(D + 'room.json', encoding='utf8'))['pictures'].items()}
SERIF = moviekit.font(bold=True, serif=True)
SANS = moviekit.font(bold=True)
A = {}


def pic(i):
    if i not in A:
        A[i] = cv2.imread(D + P[i][1]['file'], cv2.IMREAD_UNCHANGED)
    return A[i]


def rect(i, r):
    h, w = pic(i).shape[:2]
    return int(r[0] * w), int(r[1] * h), int(r[2] * w), int(r[3] * h)


def fill(i, r, c=None):
    """one even colour, by default the middle colour of the edge of the rectangle, with a little of its own grain"""
    a = pic(i)
    x0, y0, x1, y1 = rect(i, r)
    e = np.concatenate([a[y0, x0:x1], a[y1 - 1, x0:x1], a[y0:y1, x0], a[y0:y1, x1 - 1]]).reshape(-1, a.shape[2])
    c = np.median(e, 0) if c is None else np.array(c)
    g = np.random.default_rng(1).normal(0, 1.5, (y1 - y0, x1 - x0, 1))
    a[y0:y1, x0:x1] = np.clip(c + g, 0, 255).astype(np.uint8)


def label(i, r, lines, paper, ink, turn=0, frame=True, font=SERIF):
    """a plain label with kinds of drink on it; paper and ink as r, g, b"""
    x0, y0, x1, y1 = rect(i, r)
    w, h = x1 - x0, y1 - y0
    W, H = (h, w) if turn in (90, 270) else (w, h)
    s = 4
    m = Image.new('RGB', (W * s, H * s), paper)
    d = ImageDraw.Draw(m)
    k = min(W, H) * s
    if frame:
        [d.rectangle([q * k, q * k, W * s - q * k, H * s - q * k], outline=ink,
                width=max(1, int(z * k))) for q, z in ((.05, .012), (.08, .005))]
    n = len(lines)
    y = H * s * (.5 - .5 * sum(q for _, q in lines) * 1.35)
    for t, q in lines:
        z = int(q * H * s)
        while z > 4 and ImageFont.truetype(font, z).getlength(t) > .80 * W * s:
            z -= 2
        f = ImageFont.truetype(font, z)
        d.text((W * s / 2 - f.getlength(t) / 2, y + (q * H * s - z) / 2), t, font=f, fill=ink)
        y += q * H * s * 1.35
    m = m.resize((W, H), Image.LANCZOS).rotate(turn, expand=True)
    b = np.asarray(m)[..., ::-1]
    a = pic(i)
    a[y0:y1, x0:x1, :3] = b[:y1 - y0, :x1 - x0]


def copy(i, r, dx, dy):
    a = pic(i)
    x0, y0, x1, y1 = rect(i, r)
    h, w = a.shape[:2]
    X, Y = int(dx * w), int(dy * h)
    a[y0:y1, x0:x1] = a[y0 + Y:y1 + Y, x0 + X:x1 + X].copy()


def close(i, r, k):
    """dark signs on a white field disappear, the field keeps its outline"""
    a = pic(i)
    x0, y0, x1, y1 = rect(i, r)
    q = a[y0:y1, x0:x1, :3]
    a[y0:y1, x0:x1, :3] = cv2.morphologyEx(q, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))


def smear(i, k):
    a = pic(i)
    b = a[..., :3]
    m = cv2.medianBlur(b, 5)
    m = cv2.medianBlur(cv2.resize(m, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), k)
    m = cv2.resize(m, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_CUBIC).astype(float)
    g = cv2.GaussianBlur(np.random.default_rng(2).normal(0, 1, a.shape[:2]), (0, 0), 1.6)
    a[..., :3] = np.clip(m * (1 + .22 * g / g.std() * .35)[..., None], 0, 255).astype(np.uint8)


if ROOM == 'AI57_009':
    for x, y in ((.775, .575), (.915, .865)):  # beer mats
        fill(40, (x - .08, y - .085, x + .08, y + .085))
        a = pic(40)
        h, w = a.shape[:2]
        m = Image.fromarray(a[..., 2::-1])
        d = ImageDraw.Draw(m)
        c = (74, 42, 14)
        R = .062 * w
        [d.ellipse([x * w - q * R, y * h - q * R, x * w + q * R, y * h + q * R], outline=c,
                width=max(1, int(z * R))) for q, z in ((1, .07), (.84, .03))]
        for t, e in (('COLD', -.24), ('BEER', .24)):
            f = ImageFont.truetype(SANS, int(.44 * R))
            d.text((x * w - f.getlength(t) / 2, y * h + e * R - .26 * R), t, font=f, fill=c)
        a[..., :3] = np.asarray(m)[..., ::-1]
    # beer taps
    close(44, (.86, 0, 1, .10), 71)
    close(44, (.69, .15, .91, .43), 71)
    copy(55, (.60, .855, .82, .91), 0, -.0645)  # an old radio's maker
    label(56, (.476, .185, .638, .398), [('KENTUCKY', .10), ('BOURBON', .22), ('WHISKEY', .13), ('STRAIGHT', .08)],
        (201, 192, 148), (32, 26, 18))
    fill(56, (.50, .405, .62, .435))
    for x0, x1, t in ((.095, .215, 'CORN'), (.22, .345, 'CORN'), (.35, .48, 'CORN'), (.49, .61, 'CORN')):
        label(59, (x0, .045, x1, .18), [(t, .26), ('WHISKEY', .20), ('80 PROOF', .10)], (150, 143, 131), (40, 36, 32),
            frame=False)
    fill(61, (.485, .328, .995, .505), (17, 17, 17))
    label(61, (.715, .335, .865, .505), [('RYE', .24), ('WHISKEY', .16), ('90 PROOF', .09)], (18, 18, 18),
        (196, 192, 182), 180)
    for r, t, p, k in (((.762, .655, .862, .765), 'CHARDONNAY', (176, 182, 176), (50, 60, 70)),
        ((.868, .655, .968, .765), 'ZINFANDEL', (196, 176, 122), (60, 40, 20)),
        ((.762, .782, .862, .882), 'PINOT NOIR', (182, 182, 172), (70, 30, 30)),
        ((.868, .782, .968, .882), 'MERLOT', (24, 26, 34), (190, 160, 90)),
        ((.762, .89, .862, .995), 'CABERNET', (22, 14, 12), (176, 60, 40)),
        ((.868, .89, .968, .995), 'SYRAH', (120, 126, 146), (30, 34, 50))):
        label(66, r, [(t, .16), ('CALIFORNIA', .08)], p, k)
    label(69, (.535, .862, .655, .995), [('CANADIAN', .14), ('WHISKY', .20), ('BLENDED', .09)], (206, 176, 96),
        (40, 34, 80))
    fill(73, (.16, .85, .35, .90), (0, 0, 0))
    fill(73, (.895, .34, .94, .43), (0, 0, 0))
    fill(113, (.38, .64, .412, .755))
elif ROOM == 'AI57_010':
    # corks of real wineries
    smear(224, 9)
else:
    raise SystemExit('no list for ' + ROOM + ': look at its sheets first')
for i, a in A.items():
    q = D + P[i][1]['file']
    cv2.imwrite(q, a,
        [cv2.IMWRITE_JPEG_QUALITY, 97, cv2.IMWRITE_JPEG_SAMPLING_FACTOR,
            cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444] if q.endswith('jpg') else [])
json.dump(sorted(A), open(D + 'cleaned.json', 'w'))
T = [cv2.resize(a[..., :3], (620, 620), interpolation=cv2.INTER_AREA) for a in A.values()]
T += [np.zeros((620, 620, 3), np.uint8)] * (-len(T) % 4)
cv2.imwrite(D + 'cleaned.jpg', np.vstack([np.hstack(T[k:k + 4]) for k in range(0, len(T), 4)]), [1, 88])
print('cleaned', sorted(A))
