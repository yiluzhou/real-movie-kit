"""Measures every shot of a Blender film without rendering it, so that shots_check can say what a viewer stumbles over.

For every picture the camera, and at some moments of each shot who is where and how large, whether a face can be seen or
what covers it, who holds what, which loose thing stands beside whom, which way a vehicle goes, and the sun.

A .blend file whose shots are timeline markers with cameras (or one single shot):

    python kit.py run shots_measure FILM.blend -- --out shots.json [--who "Anna=Anna_rig:head,Ben=Ben_rig:head"]
        [--things car=Car_body] [--props "bag=Bag,cup=Cup"] [--ground Road] [--only s07,s08,s09] [--mem 6]

    markers     named after the shot, and if the film has several places with the place behind an @: "s07@kitchen". Only
                shots of the same place are compared for empty seats, things that jumped, and the sun
    --who       name=armature:bone of the head, for everybody whose face matters
    --things    vehicles whose way across the picture matters
    --props     loose things that stand or lie beside somebody and must not jump or vanish at a cut
    --ground    the object that carries the landscape, if the vehicle stands still and the world glides past
    --only      these shots: after a correction the shot and both its neighbours. Or a long film in two or three parts
                at the same time, split where the place changes; shots_check reads them as one film
    --mem 6     a hard limit in GB for the main memory (Windows): Blender then fails instead of taking the memory of a
                render beside it

A script of your own that poses the shots:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, shots_measure as sm             # inside Blender
    M = sm.Film(fps=24)
    who = [sm.bone_person("Anna", rig, "head", radius=0.12, tall=1.68)]
    M.shot("s01", scene, camera, f0, f1, people=who, place="kitchen", props={"bag": bag})     # f1: one after the last
    M.write("shots.json")

Then  python kit.py run shots_check shots.json.  Without people it still checks speed, focus, sun and direction.
Measured: 37 shots with ten figures 5 minutes and 3.7 GB, processor only; in three parts at the same time 2 minutes.
"""

# kit: runs=blender card=no test=test_shots from=ai-video-prompting

import argparse
import json
import math
import os
import re
import sys
import time

import bpy
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

NEAR = 0.9  # metres from somebody's head, seen from above: this thing belongs to them
# one looks through these, or they fly past
CLEAR = re.compile(r'glass|window_?pane|windscreen|lens|drop|rain|tear|confetti|petal|flake|spark|star', re.I)


def memory():
    """The most main memory this program has reserved so far, in GB (Windows)."""
    try:
        import ctypes as C
        class M(C.Structure):
            _fields_ = [('cb', C.c_uint32),
                ('faults', C.c_uint32)] + [(k, C.c_size_t) for k in ('peak_ws', 'ws', 'a', 'b', 'c', 'd', 'page',
                    'peak_page')]
        m = M()
        m.cb = C.sizeof(M)
        k = C.windll.kernel32
        k.GetCurrentProcess.restype = C.c_void_p
        k.K32GetProcessMemoryInfo.argtypes = [C.c_void_p, C.c_void_p, C.c_uint32]
        k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), C.byref(m), m.cb)
        return m.peak_page / 2 ** 30
    except Exception:
        return 0.0


def limit(gb):
    """A hard ceiling for the main memory of this program (Windows): beyond it Blender fails instead of taking the memory of a render beside it."""
    import ctypes as C
    class B(C.Structure):
        _fields_ = [('t1', C.c_int64), ('t2', C.c_int64), ('flags', C.c_uint32), ('w1', C.c_size_t),
            ('w2', C.c_size_t), ('n', C.c_uint32), ('aff', C.c_size_t), ('prio', C.c_uint32), ('sched', C.c_uint32)]
    class E(C.Structure):
        _fields_ = [('b', B), ('io', C.c_uint64 * 6), ('proc', C.c_size_t), ('job', C.c_size_t), ('p1', C.c_size_t),
            ('p2', C.c_size_t)]
    k = C.windll.kernel32
    k.CreateJobObjectW.restype = k.GetCurrentProcess.restype = C.c_void_p
    k.SetInformationJobObject.argtypes = [C.c_void_p, C.c_int, C.c_void_p, C.c_uint32]
    k.AssignProcessToJobObject.argtypes = [C.c_void_p, C.c_void_p]
    j = k.CreateJobObjectW(None, None)
    e = E()
    e.b.flags = 0x100
    e.proc = int(gb * 2 ** 30)
    ok = k.SetInformationJobObject(j, 9, C.byref(e), C.sizeof(e)) and k.AssignProcessToJobObject(j,
        k.GetCurrentProcess())
    print('MEMORY LIMIT %.1f GB %s' % (gb, 'set' if ok else 'could NOT be set'), flush=True)
    return ok


class Person:
    """head(): (centre, direction of the face, up, radius) in the world at the current picture. own: the names of the objects that belong to the body. tall: standing height in metres. carrier: the object that carries them (a vehicle), or None. rig: their armature (what hangs on one of its hand bones is in their hand). face: where eyes, nose and mouth of this head really are, if not as in FACE. lip(f): the lower edge of the open mouth in the world at the picture f."""
    def __init__(s, name, head, own=(), tall=1.7, carrier=None, rig=None, face=None, lip=None):
        s.name, s.head, s.own, s.tall, s.carrier, s.rig, s.face, s.lip = name, head, set(own), tall, carrier, rig, {
            **FACE, **(face or {})}, lip

    def holds(s):
        """What is fastened to a hand and can be seen."""
        return sorted(o.name for o in s.rig.children if o.parent_type == 'BONE' and re.search(r'hand|wrist|fist|palm',
                o.parent_bone, re.I) and not all(q.hide_render for q in (o, *o.children_recursive))) if s.rig else []


def bone_person(name, rig, bone='head', radius=None, tall=1.7, forward=(0, -1, 0), own=None):
    """Somebody with an armature: the face looks along `forward` of the armature's rest pose."""
    b = rig.data.bones[bone]
    rest = b.matrix_local.to_3x3()
    F, U = rest.inverted() @ Vector(forward), rest.inverted() @ Vector((0, 0, 1))
    r = radius or 0.6 * b.length
    mid = Vector((0, b.length / 2, 0))

    def head():
        e = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        M = e.matrix_world @ e.pose.bones[bone].matrix
        R = M.to_3x3()
        k = M.median_scale
        return M @ mid, (R @ F).normalized(), (R @ U).normalized(), r * k
    top = rig
    while top.parent:
        top = top.parent
    return Person(name, head, own or [o.name for o in rig.children_recursive], tall, top if top is not rig else None,
        rig)


def solid(o, cache={}):
    """Does one see this object as something that can cover a face? (hidden in the picture, glass and flying bits: no)"""
    k = o.name
    if k not in cache:
        M = [m.material for m in o.material_slots if m.material]
        see = bool(CLEAR.search(k)) or (bool(M) and all(CLEAR.search(m.name) for m in M))
        for m in M if not see and M else ():
            b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.use_nodes else None
            see = see or (b is not None and len(M) == 1 and not b.inputs['Transmission Weight'].is_linked
                and b.inputs['Transmission Weight'].default_value > 0.5)
        cache[k] = not see
    return cache[k] and not o.hide_render


def free(sc, dg, eye, goal, own, r):
    """'' if one sees the point `goal` from `eye`, else [the name of what is in between, how far before the goal it is in head radii]. Hits on the own head (closer than 1.2 r) do not count, an own arm further in front does."""
    d = goal - eye
    L = d.length
    d = d / L
    a = eye + d * 0.05
    left = L - 0.05
    for _ in range(40):
        ok, p, _n, _i, o, _m = sc.ray_cast(dg, a, d, distance=max(left, 1e-4))
        if not ok:
            return ''
        q = o.original
        mine = q.name in own
        if (mine and (goal - p).length < 1.2 * r) or (goal - p).length < 0.03 * r:
            return ''
        if solid(q):
            return [('own ' if mine else '') + q.name, round((goal - p).length / max(r, 1e-6), 1)]
        a = p + d * 1e-3
        left = L - (a - eye).length
        if left <= 0:
            return ''
    return ''


# to the side, to the front, up; in head radii
FACE = dict(eyeL=(0.36, 0.86, 0.12), eyeR=(-0.36, 0.86, 0.12), nose=(0, 1.0, -0.08), mouth=(0, 0.92, -0.50))


# m2_drum.001 and wait_drum: both are a drum
words = lambda n: {w for w in re.split(r'[^a-z]+', n.lower()) if len(w) > 2}


def loose(sc, dg, o, seen):
    """A thing that nobody has screwed down: its middle, its half size and how much of it can be seen (0 to 1); None if it is not in the scene."""
    T = [q for q in (o, *o.children_recursive) if q.type == 'MESH' and not q.hide_render]
    if not T:
        return None
    P = np.array([e.matrix_world @ Vector(c) for q in T for e in (q.evaluated_get(dg),) for c in e.bound_box])
    lo, hi = P.min(0), P.max(0)
    c, h = (lo + hi) / 2, (hi - lo) / 2
    r = float(np.linalg.norm(h))
    own = {q.name for q in T}
    # a house, a bus, a crumb
    if not 0.03 < r < 0.75:
        return None
    Q = [c] + [c + 0.6 * h * np.array((x, y, z)) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    return dict(c=[round(float(x), 4) for x in c], r=round(r, 4),
        seen=round(sum(bool(seen(Vector(q), own, r)) for q in Q) / len(Q), 2))


def curve_values(idb, path, fr, start):
    """An animated property at the pictures fr, or None if it is not animated by a plain action."""
    ad = idb.animation_data
    act = ad.action if ad else None
    if not act:
        return None
    bags = [bag for l in act.layers for st in l.strips for bag in st.channelbags] if getattr(act, 'layers',
        None) else [act]
    out, hit = np.repeat(np.atleast_1d(np.asarray(start, float))[None], len(fr), 0), False
    for bag in bags:
        for fc in bag.fcurves:
            if fc.data_path == path:
                out[:, fc.array_index if out.shape[1] > 1 else 0] = [fc.evaluate(float(f)) for f in fr]
                hit = True
    return out if hit else None


class Film:
    def __init__(s, fps=24, aspect=16 / 9, title=''):
        s.D = dict(title=title, fps=fps, aspect=aspect, shots=[])
        s.ghosts, s.left = {}, {}
        s.T = time.time()

    def camera_track(s, sc, cam, fr):
        d = cam.data
        plain = cam.parent is None and not cam.constraints and not (cam.animation_data
            and (cam.animation_data.drivers or cam.animation_data.nla_tracks)) and not (d.animation_data
            and d.animation_data.drivers)
        n = len(fr)
        if plain:
            get = lambda idb, p, v: (lambda x: np.repeat(np.atleast_1d(np.asarray(v, float))[None], n,
                    0) if x is None else x)(curve_values(idb, p, fr, v))
            L = get(cam, 'location', cam.location)
            if cam.rotation_mode == 'QUATERNION':
                from mathutils import Quaternion
                Q = [Quaternion(q) for q in get(cam, 'rotation_quaternion', cam.rotation_quaternion)]
            else:
                from mathutils import Euler
                Q = [Euler(e, cam.rotation_mode).to_quaternion() for e in get(cam, 'rotation_euler',
                        cam.rotation_euler)]
            R = np.array([np.array(q.normalized().to_matrix()) for q in Q])
            lens, foc = get(d, 'lens', d.lens)[:, 0], get(d, 'dof.focus_distance', d.dof.focus_distance)[:, 0]
        else:  # rides on something: every third picture is posed, the rest lies in between
            step = np.unique(np.r_[np.arange(0, n, 3), n - 1])
            A = []
            for i in step:
                sc.frame_set(int(fr[i]))
                e = cam.evaluated_get(bpy.context.evaluated_depsgraph_get())
                M = e.matrix_world.normalized()
                A.append([*M.translation, *np.array(M.to_3x3()).ravel(), e.data.lens, e.data.dof.focus_distance])
            A = np.array(A)
            B = np.stack([np.interp(np.arange(n), step, A[:, k]) for k in range(A.shape[1])], 1)
            L = B[:, :3]
            R = B[:, 3:12].reshape(-1, 3, 3)
            R /= np.linalg.norm(R, axis=1, keepdims=True)
            lens, foc = B[:, 12], B[:, 13]
        if d.dof.use_dof and d.dof.focus_object:
            w = -R[:, :, 2]
            foc = ((np.array(d.dof.focus_object.matrix_world.translation) - L) * w).sum(1)
        return L, R, lens, foc if d.dof.use_dof else None

    def shot(s, sid, sc, cam, f0, f1, people=(), things={}, ground=None, place='', mood='', note='', looks=5,
        props={}):
        """f1: the picture after the last one. things: {'bus': object}: whose way across the picture matters. ground: the object that carries the landscape if the vehicle stands still and the world glides past. props: {'bag': object}: loose things that stand or lie beside somebody and must not jump or vanish at a cut."""
        fr = np.arange(f0, f1)
        L, R, lens, foc = s.camera_track(sc, cam, fr)
        d = cam.data
        vert = d.sensor_width * sc.render.resolution_y / sc.render.resolution_x if d.sensor_fit != 'VERTICAL' else d.sensor_height
        at = sorted({int(x) for x in np.r_[f0, np.linspace(f0, f1 - 1, max(looks, 3)).round(), f1 - 1]})
        J = dict(id=sid, f0=int(f0), f1=int(f1), place=place, mood=mood, note=note, sensor=[d.sensor_width if d.sensor_fit != 'VERTICAL' else d.sensor_height * s.D['aspect'], vert], fstop=d.dof.aperture_fstop if d.dof.use_dof else None, shift=[d.shift_x, d.shift_y],
                 cam=dict(L=L.round(4).tolist(), R=R.round(5).tolist(), lens=lens.round(3).tolist(), focus=None if foc is None else foc.round(3).tolist()), looks=[])
        ghosts, left = s.ghosts.get(place, {}), s.left.get(place, {})
        # the thing in the middle of the picture: a camera that drives along with it stands still for the viewer
        base = np.array((ground.matrix_world if ground else Matrix()).translation)
        mid = at[len(at) // 2]
        sc.frame_set(mid)
        hit = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector(L[mid - f0]), Vector(-R[mid - f0][:, 2]))
        with_ = hit[4].original if hit[0] else None
        # the whole vehicle, not its turning wheel
        while with_ and with_.parent:
            with_ = with_.parent
        for f in at:
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            i = f - f0
            eye = Vector(L[i])
            taken = {w for p in people for q in (*p.own,
                    *p.holds()) if (o := bpy.data.objects.get(q)) and not o.hide_render
                for w in words(q)} if left else ()
            K = dict(f=int(f), people={}, things={}, empty={}, loose={}, lost={})
            ev = lambda o: o.evaluated_get(dg).matrix_world
            seen = lambda c, own, r: s.in_frame(c, eye, R[i], lens[i], J['sensor'], 0.0) and not free(sc, dg, eye, c,
                own, r)
            hit = sc.ray_cast(dg, eye, Vector(-R[i][:, 2]))
            K['ahead'] = round((hit[1] - eye).length, 3) if hit[0] else None
            K['with'] = [[round(x, 5) for x in row] for row in ev(with_).normalized()] if with_ else None
            for p in people:
                c, fw, up, r = p.head()
                side = up.cross(fw).normalized()
                q = dict(c=[round(x, 4) for x in c], fw=[round(x, 4) for x in fw], up=[round(x, 4) for x in up],
                    r=round(r, 4), tall=round(p.tall * (p.rig.matrix_world.median_scale if p.rig else 1.0), 3))
                to = (eye - c)
                front = fw.dot(to.normalized()) > -0.35
                inside = to.length < 1.02 * r
                q['covered'] = {k: free(sc, dg, eye, c + (side * a + fw * b + up * h) * r, p.own, r) for k, (a, b,
                        h) in p.face.items()} if front and not inside and s.in_frame(c, eye, R[i], lens[i],
                    J['sensor']) else None
                _, b, h = p.face['mouth']
                q['mouth'], q['lip'] = ([round(x, 4) for x in v] for v in (c + (fw * b + up * h) * r,
                        (p.lip and p.lip(f)) or c + (fw * (b - 0.04) + up * (h - 0.12)) * r))
                K['people'][p.name] = q
                C = p.carrier
                q['seat'] = [round(x, 4) for x in ((ev(C).inverted() @ c) if C else c)]
            for n, o in things.items():
                M = ev(o)
                K['things'][n] = [round(x,
                        4) for x in M.translation - Vector(base if not ground else ev(ground).translation)]
            # somebody who sat here in the shot before and is not in this one: is the empty place in the picture?
            for n, (local, C, r, was) in ghosts.items():
                if n in {p.name for p in people}:
                    continue
                c = ev(C) @ Vector(local) if C else Vector(local)
                if s.in_frame(c, eye, R[i], lens[i], J['sensor'], 0.0) and not free(sc, dg, eye, c, (), r):
                    K['empty'][n] = [was, [round(x, 4) for x in c], r]
            for n, o in props.items():
                if (q := loose(sc, dg, o, seen)):
                    K['loose'][n] = q
            # a thing stood beside somebody who is still in the same place: is it gone, and nobody has picked it up?
            for n, (c, r, who, seat, was) in left.items():
                q = K['people'].get(who)
                if n not in K['loose'] and not words(n) & set(taken) and q and math.dist(q['seat'],
                    seat) < 0.35 and seen(Vector(c), (), r):
                    K['lost'][n] = [was, who]
            suns = sorted(([o.data.energy,
                        *(o.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()] for o in sc.objects
                    if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render and o.data.energy > 0),
                reverse=True)
            K['sun'] = [round(x, 3) for x in suns[0]] if suns else None
            K['exposure'] = round(sc.view_settings.exposure, 3)
            J['looks'].append(K)
        J['holds'] = {p.name: h for p in people if (h := p.holds())}
        new = {}
        for p in people:  # who can be seen in this shot, and where they sit
            K = [k['people'][p.name] for k in J['looks']]
            P = np.array([k['seat'] for k in K])
            if any(k['covered'] and sum(not v for v in k['covered'].values()) >= 2 for k in K) and np.ptp(P,
                axis=0).max() < 0.35:
                new[p.name] = (P.mean(0).tolist(), p.carrier, K[0]['r'], sid)
        rest = {}
        # what stands still and can be seen, and who is next to it
        for n in {n for k in J['looks'] for n in k['loose']}:
            Q = [k['loose'][n] for k in J['looks'] if n in k['loose']]
            k = J['looks'][-1]
            if n in k['loose'] and np.mean([q['seen'] >= 0.3 for q in Q]) >= 0.5 and np.ptp([q['c'] for q in Q],
                axis=0).max() < 0.35 and k['people']:
                c = Q[-1]['c']
                who = min(k['people'], key=lambda w: math.dist(k['people'][w]['c'][:2], c[:2]))
                math.dist(k['people'][who]['c'][:2],
                    c[:2]) < NEAR and rest.update({n: (c, Q[-1]['r'], who, k['people'][who]['seat'], sid)})
        s.left[place] = {**{n: g for n, g in left.items() if g[4] in s.recent()
                and not any(n in k['loose'] for k in J['looks'])}, **rest}
        s.ghosts[place] = {**{n: g for n, g in ghosts.items() if g[3] in s.recent()}, **new}
        s.D['shots'].append(J)
        print('MEASURED %-6s %3d pictures, %d people, %.0f s' % (sid, f1 - f0, len(people), time.time() - s.T),
            flush=True)

    def recent(s, n=2):
        return {q['id'] for q in s.D['shots'][-n:]}

    def in_frame(s, c, eye, R, lens, sensor, edge=0.06):
        q = np.array(c - eye) @ R
        return q[2] < -1e-3 and abs(q[0] / -q[2] * lens / sensor[0]) < 0.5 + edge and abs(
            q[1] / -q[2] * lens / sensor[1]) < 0.5 + edge

    def write(s, path):
        json.dump(s.D, open(path, 'w', encoding='utf-8'))
        print('WROTE %s: %d shots, %.0f s, main memory at most %.1f GB' % (path, len(s.D['shots']), time.time() - s.T,
                memory()), flush=True)


def blend(a):
    sc = bpy.context.scene
    M = Film(sc.render.fps / sc.render.fps_base, sc.render.resolution_x / sc.render.resolution_y,
        os.path.basename(bpy.data.filepath))
    O = bpy.data.objects
    pair = lambda t: [x.split('=', 1) for x in t.split(',') if '=' in x]
    P = [bone_person(n, O[v.split(':')[0]], (v.split(':') + ['head'])[1]) for n, v in pair(a.who)]
    T = {n: O[v] for n, v in pair(a.things)}
    K = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    cuts = [(m.name, m.camera, m.frame) for m in K] or [('shot', sc.camera, sc.frame_start)]
    only = set(a.only.split(',')) - {''}
    for i, (marker, cam, f) in enumerate(cuts):
        n, _, place = (q.strip() for q in marker.partition('@'))
        if only and n not in only:
            continue
        f1 = cuts[i + 1][2] if i + 1 < len(cuts) else sc.frame_end + 1
        M.shot(n, sc, cam, max(f, sc.frame_start), f1, P, T, O.get(a.ground),
            place=place, props={n: O[v] for n, v in pair(a.props)})
    M.write(a.out)


if __name__ == '__main__' and '--' in sys.argv:
    ap = argparse.ArgumentParser()
    A = ap.add_argument
    A('--out', required=True)
    A('--only', default='')
    A('--who', default='')
    A('--things', default='')
    A('--props', default='')
    A('--ground', default='')
    A('--mem', type=float, default=0)
    a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.out = os.path.abspath(a.out)
    a.mem and (limit(a.mem) or sys.exit(1))
    blend(a)
