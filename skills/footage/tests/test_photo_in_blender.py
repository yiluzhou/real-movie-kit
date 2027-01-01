"""Does the photo stand in Blender where the photographer saw it, and do near things pass before far ones as they must?

    python kit.py test test_photo_in_blender          15 s, processor only; must end with ALL RIGHT

A drawn photo of 640 x 360: a striped wall 4 m away, a red post 2 m away in front of it. Seen from the photographer's
place the film picture must be the photo; after 10 cm to the right the wall must have moved by f x .1 / 4 and the post
by twice as much, and behind the post the painted wall must go on.
"""

# kit: runs=blender

import json
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy
import numpy as np
import photo_in_blender as pb

os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
W, H, LENS, HIGH = 640, 360, 28.0, 1.5
F = LENS / 36 * W
T = moviekit.temp('test_photo_in_blender')
bad = []


def ok(name, good, what=''):
    print(('TEST ok   ' if good else 'TEST BAD  ') + name + '  ' + str(what))
    good or bad.append(name)


def picture(path, a):
    """a: h x w x 3, screen colours 0 to 1, first row = top"""
    im = bpy.data.images.new('p', W, H)
    im.pixels.foreach_set(np.concatenate([a, np.ones((H, W, 1))], 2)[::-1].astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def read(path):
    im = bpy.data.images.load(path)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1, :, :3]


shutil.rmtree(T, ignore_errors=True)
D = T + '/room'
os.makedirs(D)
# wall: grey with one dark upright stripe at x = 420; post: red, x 250 to 299
wall = np.full((H, W, 3), .7)
wall[:, 418:423] = .1
post = np.zeros((H, W), bool)
post[60:300, 250:300] = True
photo = np.where(post[..., None], [.8, .1, .1], wall)
near = np.where(post, 2.0, 4.0).astype(np.float32)
picture(D + '/near.png', photo)
picture(D + '/behind.png', wall)
np.save(D + '/near.npy', near)
behind = np.full((H, W), np.nan, np.float32)
behind[54:306, 244:306] = 4.006  # a little more than the post hides
np.save(D + '/behind.npy', behind)
np.save(D + '/cut_x.npy', np.diff(near, axis=1) != 0)
np.save(D + '/cut_y.npy', np.diff(near, axis=0) != 0)
M = [[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, HIGH], [0, 0, 0, 1]]  # looks along +y, 1.5 m high
json.dump(dict(lens=LENS, matrix=M), open(D + '/camera.json', 'w'))
json.dump(dict(W=W, H=H), open(D + '/layers.json', 'w'))

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
p = pb.load(D)
c = p.near.matrix_world
z = np.array([c @ v.co for v in p.near.data.vertices])
ok('the wall stands 4 m away, the post 2 m', abs(z[:, 1].max() - 4) < 1e-3 and abs(z[:, 1].min() - 2) < 1e-3)
pb.move(p, seconds=1, go=(.10, 0, 0), fps=10)
pb.film(p, T + '/film', width=W, frames=[1, 10])
a, b = read(T + '/film/0001.png'), read(T + '/film/0010.png')
# the picture is cut a little so that the photo's border never shows: all ways grow by this share
k = p.zoom


def stripe(a, y):
    """middle of the dark stripe in this row"""
    r = 1 - a[y].mean(-1) / .7
    r[:int(W * .55)] = 0
    r[r < .08] = 0  # rounding and dithering of the whole wall would pull the middle to the side
    return float((r * np.arange(W)).sum() / r.sum())


def red(a, y):
    """left and right end of the red post in this row"""
    x = np.flatnonzero((a[y, :, 0] > .5) & (a[y, :, 1] < .35))
    return float(x.min()), float(x.max())


x0, x1 = stripe(a, 180), stripe(b, 180)
want = W / 2 + (420.5 - W / 2) * k - .5  # middle of a pixel = its number + .5
ok('the first picture is the photo, cut to %.1f %%' % (100 / k), abs(x0 - want) < .8,
    'stripe at %.1f, must be %.1f' % (x0, want))
d = F * k * .10 / 4
ok('the wall passes by f x way / 4', abs(x0 - x1 - d) < .6, '%.2f pixels, must be %.2f' % (x0 - x1, d))
l0, r0 = red(a, 180)
l1, r1 = red(b, 180)
d = F * k * .10 / 2
way = (l0 - l1 + r0 - r1) / 2
ok('the post passes twice as fast', abs(way - d) < 1.1, '%.2f pixels, must be %.2f' % (way, d))
gap = b[180, int(r1) + 3:int(r1) + 8].mean()
ok('beside the post the painted wall goes on', abs(gap - .7) < .05, '%.2f, must be .70' % gap)
ok('no border of the photo shows', b[:, [0, -1]].min() > .5 and b[[0, -1]].min() > .05, '%.2f' % b[:, [0, -1]].min())
if not bad:
    shutil.rmtree(T, ignore_errors=True)
print('ALL RIGHT' if not bad else 'WRONG: ' + ', '.join(bad))
sys.stdout.flush()
os._exit(bool(bad))
