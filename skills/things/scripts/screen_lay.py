"""Lays the film on a screen, as light, into ONE picture of the scene: a minute of film in seconds instead of hours.

For a camera that stands still and nothing in front of the screen. The one picture is made by screens.plate() in
Blender. Light simply adds up, so this is exact but for the glow of the screen on its surroundings; only the place of
the screen is worked out anew for each picture.

    python kit.py run screen_lay PLATE_FOLDER SCREEN_PICTURES OUT.mp4 [--fps 24] [--camera] [--sound FILE.wav]
    python kit.py run screen_lay PLATE_FOLDER SCREEN_PICTURES OUT_FOLDER               single pictures (16 bit PNG)

    --camera     the slight camera look: corners a quarter stop darker, very fine grain

145 pictures of 1280 x 720 in 18 s. Checked against the fully rendered picture: 1.7 of 255 off on the screen, 1.2
elsewhere.
"""

# kit: runs=python card=no test=test_screen_lay

import sys, os, json, glob, subprocess, numpy as np, cv2, OpenEXR
from scipy.ndimage import map_coordinates

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

LO, HI = -14., 10.
A = sys.argv[1:]
opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
if len(A) < 3:
    sys.exit(__doc__)
J = json.load(open(A[0] + '/plate.json'))
T = np.load(A[0] + '/look.npy')
W, H = J['size']
F = sorted(glob.glob(glob.escape(A[1]) + '/*.png'))
ch = OpenEXR.File(A[0] + '/plate.exr').channels()
P = next(c.pixels for k, c in ch.items() if c.pixels.ndim == 3).astype(np.float32)[:, :,
    :3] if any(c.pixels.ndim == 3
    for c in ch.values()) else np.dstack([ch[k].pixels for k in 'RGB']).astype(np.float32)
assert P.shape[:2] == (H, W) and F
# the box round the screen
o = np.array(J['outline'])
x0, y0 = [max(0, int(q) - 3) for q in o.min(0)]
x1, y1 = [min(n, int(q) + 4) for q, n in zip(o.max(0), (W, H))]
w, h = x1 - x0, y1 - y0
# its edge is drawn 16 times finer, so that it is as soft as every other edge in the picture
K = 16
fill = lambda q: cv2.resize(cv2.fillPoly(np.zeros((h * K, w * K), np.uint8),
        [np.round(((np.array(q) - (x0, y0)) * K - .5) * 16).astype(np.int32)], 255, shift=4), (w, h),
    interpolation=cv2.INTER_AREA).astype(np.float32)[:, :, None] / 255
mask = fill(o) * (1 - fill(J['eye']) if J['eye'] else 1)
i = cv2.imread(F[0])
ih, iw = i.shape[:2]
C = np.float32(J['corners']) - np.float32([x0, y0])
# drawn at twice the size, then made smaller: no stairs in the letters
s = min(1., 2 * max(np.linalg.norm(C[0] - C[1]), np.linalg.norm(C[1] - C[2]) * iw / ih) / iw)
a, b = max(2, round(iw * s)), max(2, round(ih * s))
M = cv2.getPerspectiveTransform(np.float32([[0, 0], [a, 0], [a, b], [0, b]]) - .5, C * 2 - .5)
q = np.arange(256) / 255
lin = np.where(q <= .04045, q / 12.92, ((q + .055) / 1.055) ** 2.4).astype(np.float32)
r = np.random.default_rng(1)
yy, xx = np.mgrid[0:H, 0:W]
d = np.hypot((xx - W / 2) / W, (yy - H / 2) / W) / np.hypot(.5, H / W / 2)
corner = (2 ** (-.25 * d ** 2.5)).astype(np.float32)[:, :, None] if '--camera' in A else np.ones((H, W, 1),
    np.float32)


def develop(I):
    g = (np.clip(np.log2(np.maximum(I, 2 ** LO)), LO, HI) - LO) / (HI - LO) * (T.shape[0] - 1)
    return np.stack([map_coordinates(T[..., j], g.reshape(-1, 3).T, order=1).reshape(I.shape[:2]) for j in range(3)],
        2).astype(np.float32)


O = develop(P * corner)
box = np.s_[y0:y1, x0:x1]
film = A[2].lower().endswith(('.mp4', '.mov', '.mkv'))
last = None
if film:
    pipe = subprocess.Popen([moviekit.tool("ffmpeg"), '-y', '-v', 'error', '-f',
            'rawvideo', '-pix_fmt', 'bgr48le', '-s', '%dx%d' % (W, H), '-r', opt('--fps', '24'), '-i', '-',
            *(['-i', opt('--sound'), '-c:a', 'aac', '-b:a', '192k', '-shortest'] if opt('--sound') else []), '-vf',
            'scale=in_range=full:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int+bicubic,format=yuv420p',
            '-c:v', 'libx264', '-crf', '16', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc',
            'bt709', '-color_range', 'tv', '-movflags', '+faststart', A[2]], stdin=subprocess.PIPE)
else:
    os.makedirs(A[2], exist_ok=True)
for n, f in enumerate(F):
    raw = open(f, 'rb').read()
    if raw != last:
        last = raw
        L = cv2.resize(lin[cv2.imread(f)[:, :, ::-1]], (a, b), interpolation=cv2.INTER_AREA)
        E = cv2.resize(cv2.warpPerspective(L, M, (2 * w, 2 * h), flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_REPLICATE), (w, h), interpolation=cv2.INTER_AREA)
        O[box] = develop((P[box] + E * mask * J['nits'] / 1000) * corner[box])
    G = O + r.standard_normal((H, W, 1),
        np.float32) * .0045 * (1 - .5 * O.mean(2, keepdims=True)) if '--camera' in A else O
    G = (np.clip(G, 0, 1) * 65535 + .5).astype(np.uint16)[:, :, ::-1]
    if film:
        pipe.stdin.write(G.tobytes())
    else:
        cv2.imwrite('%s/%04d.png' % (A[2], n + 1), G)
if film:
    pipe.stdin.close()
    pipe.wait()
print('%d pictures, %s' % (len(F), A[2]))
