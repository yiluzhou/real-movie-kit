"""Lists how near each thing comes to the camera, how large and how long it is seen, so that work goes where it pays.

A table top filmed for three seconds at arm's length deserves a surface of its own; a house behind the wall needs an
outline. It also names things that are never seen and things with far too many or too few faces for their size.

    python kit.py run screen_time SCENE.blend -- [--step 6] [--range 1-240] [--w 3840] [--top 40] [--csv OUT.csv]
    python kit.py run screen_time -P build.py -- ...                  a scene that is built by a script

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, screen_time                     # in a Blender script
    T = screen_time.table(scene, frames=range(1, 241, 6), width=3840)         # name -> seconds, pixels, near, at, faces

Nothing is rendered. Hidden behind other meshes counts as not seen (nine rays for each thing). Copies made by geometry
nodes are not listed.
"""

# kit: runs=blender card=no test=test_screen_time from=gary-hometown-3d

import argparse
import collections
import csv
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def table(sc, frames, width=3840):
    fps = sc.render.fps / sc.render.fps_base
    step = frames[1] - frames[0] if len(frames) > 1 else 1
    height = width * sc.render.resolution_y / sc.render.resolution_x
    R = collections.OrderedDict()
    for f in frames:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        cam = sc.camera.evaluated_get(dg)
        M = cam.matrix_world
        inv = M.inverted()
        eye = M.translation
        P = cam.calc_matrix_camera(dg, x=int(width), y=int(height))
        for o in sc.objects:
            if o.type not in ('MESH', 'CURVES', 'CURVE', 'FONT', 'META') or o.hide_render or not o.visible_camera:
                continue
            e = o.evaluated_get(dg)
            try:
                B = [Vector(b) for b in e.bound_box]
            except Exception:
                continue
            W = [e.matrix_world @ b for b in B]
            mid = sum(W, Vector()) / 8
            C = np.array([[*(P @ (inv @ w).to_4d())] for w in W])
            front = C[:, 3] > 1e-3
            if not front.any():
                continue
            N = C[front, :2] / C[front, 3:4]
            lo, hi = np.maximum(N.min(0), -1), np.minimum(N.max(0), 1)
            if not front.all():
                lo, hi = np.maximum(np.where(np.isfinite(lo), -1, lo),
                    -1), np.minimum(np.where(np.isfinite(hi), 1, hi), 1)
            if (hi <= lo).any():
                continue
            seen = False
            for q in [mid] + [mid.lerp(w, .8) for w in W]:
                c = P @ (inv @ q).to_4d()
                if c.w <= 1e-3 or abs(c.x / c.w) > 1 or abs(c.y / c.w) > 1:
                    continue
                d = q - eye
                hit, at, _, _, who, _ = sc.ray_cast(dg, eye + d.normalized() * sc.camera.data.clip_start,
                    d.normalized(), distance=d.length)
                if not hit or who.name == o.name or (at - eye).length > d.length * .995:
                    seen = True
                    break
            if not seen:
                continue
            r = R.setdefault(o.name,
                dict(seconds=0., pixels=0., near=1e9, at=f, faces=len(e.data.polygons) if o.type == 'MESH' else 0))
            r['seconds'] += step / fps
            px = float(max((hi[0] - lo[0]) / 2 * width, (hi[1] - lo[1]) / 2 * height))
            inside = inv @ mid
            box = [min(max((e.matrix_world.inverted() @ eye)[k], min(b[k] for b in B)),
                    max(b[k] for b in B)) for k in range(3)]
            near = (e.matrix_world @ Vector(box) - eye).length
            if px > r['pixels']:
                r['pixels'], r['at'] = px, f
            r['near'] = min(r['near'], near)
    return R


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    A = ap.add_argument
    A('--step', type=int, default=6)
    A('--range', default='')
    A('--w', type=int, default=3840)
    A('--top', type=int, default=40)
    A('--csv', default='')
    a = ap.parse_args(argv)
    sc = bpy.context.scene
    f0, f1 = map(int, a.range.split('-')) if a.range else (sc.frame_start, sc.frame_end)
    T = table(sc, list(range(f0, f1 + 1, a.step)), a.w)
    L = sorted(T.items(), key=lambda q: -q[1]['pixels'] * q[1]['seconds'] ** .5)
    every = {o.name for o in sc.objects if o.type == 'MESH' and not o.hide_render}
    print('%-34s %8s %10s %9s %8s %10s' % ('thing', 'seconds', 'largest px', 'nearest m', 'picture', 'faces'))
    for n, r in L[:a.top]:
        big = max(r['pixels'], 1)
        print('%-34s %8.1f %10.0f %9.2f %8d %10d%s' % (n[:34], r['seconds'], r['pixels'], r['near'], r['at'],
                r['faces'],
                '   few faces for its size' if r['faces'] and r['faces'] < 100 and big > a.w * .25
                else '   many faces for its size' if r['faces'] > 200 * big else ''))
    never = sorted(every - set(T))
    print('%d things are seen, %d meshes never: %s' % (len(T), len(never),
            ', '.join(never[:12]) + (' ...' if len(never) > 12 else '')))
    if a.csv:
        with open(a.csv, 'w', newline='', encoding='utf-8') as h:
            w = csv.writer(h)
            w.writerow(['thing', 'seconds', 'largest_px', 'nearest_m', 'picture', 'faces'])
            w.writerows([n, round(r['seconds'], 2), round(r['pixels']), round(r['near'], 3), r['at'],
                    r['faces']] for n, r in L)
