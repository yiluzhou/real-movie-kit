"""Lets the people of people.py walk any path, sit, reach, hold and drink, with recorded movement and planted feet.

    import people, moves                                            # inside Blender, after import moviekit
    p = people.make("Ann", years=29, sex="f")
    r = moves.walk(p, [(0, 6), (0, 0), (-2, -4)], frame=1, seconds=7)         # a path in metres, corners too;
                                             # r["steps"]: second and foot of every step (for the sound), r["end"]
    moves.act(p, "sit", at=(0, 2, 0), turn=30)                      # a recording as it is: a name below, a .npz, a .bvh
    m = moves.made(p, "open_gate", at=(-2, -1.8, 0), turn=180)      # a movement made by movements.py, its room exact:
                                             # m["where"](x, y, z) = where in the scene the handle is, m["k"] = size
    moves.grip(p, "Right", lambda f: handle_at(f), range(52, 94))   # the palm lies exactly on a handle, moving or not
    moves.above(p, .72, last=192)                                   # hands lie ON the table and not in it
    moves.hold(p, ["Glass", "Beer"], 68, 150)                       # takes the glass, drinks, puts it back
    moves.keep_off(p, leaf, first, last)                            # a free hand stays in front of a door that swings
    moves.palm(p, "Right")                                          # middle of the closed hand, now

Ready (data/clips): recorded sit, turn_and_sit, stool for act; the walk of walk(); made with Kimodo, for made():
open_gate, sit_down, take_cup, carry_box, water_plant, come_home, talk_at_table, talk_at_table_2, listen_at_table,
listen_at_table_2, drink_at_bar, wipe_counter.

walk: flip=True mirrors the recording, phase=0 to 1 begins at another moment of the step, pace=.9 is slower (between .85
and 1.15, or it looks like slow motion). Give every person another phase, pace and flip: two people in step look copied
at once. The feet are pinned AFTER the path has been bent, so tight bends work too (about 1 m radius). Planted feet then
move less than 10 mm from picture to picture, 30 mm in a tight bend (measured; it prints the number).

Recordings: CMU Graphics Lab motion capture library, free for every use; it asks for the line "created with funding from
NSF EIA-0196217". Files of Kimodo or GEM-X (77 joints) are understood as they are.
"""

# kit: runs=module needs=nanolize card=no test=test_people from=nanolize,cmu-mocap,kimodo

import os, sys, math, json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, kit_to_mpfb, soma_to_kit
from walking_kit import clip as _file, mocap
_C = {}


def _shoulders(f):
    """the shoulder bone of the CMU files climbs from the spine: taken as it is, a dressed person pulls the
    shoulders up to the ears"""
    keep = mocap.load_bvh
    def load(p, unit=None):
        s = keep(p, unit)
        o = s['offset'].copy()
        for b in ('shoulder.L', 'shoulder.R'):
            j = s['names'].index(mocap.SOURCE[b])
            k = [i for i, q in enumerate(s['parent']) if q == j]
            o[k] = (mocap.TAIL[mocap.IDX[b]] - mocap.HEAD[mocap.IDX[b]]) / len(k)
        s['offset'] = o
        return s
    mocap.load_bvh = load
    try:
        a = f()
    finally:
        mocap.load_bvh = keep
    for s in 'LR':
        a['quat'][:, mocap.IDX['hand.' + s]] = a['quat'][:, mocap.IDX['forearm.' + s]]
    return a


def cycle(clip='35_01', flip=False):
    k = (clip, flip)
    if k not in _C:
        _C[k] = _shoulders(lambda: mocap.walk_action(_file(clip), flip=flip))
    return _C[k]


def _road(P, step=.02, r=.6):
    """corner points -> an even chain of points with round corners, its length and its direction"""
    P = np.asarray(P, float)[:, :2]
    d = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.r_[0, np.cumsum(d)]
    t = np.arange(0, s[-1] + step, step)
    q = np.stack([np.interp(t, s, P[:, i]) for i in (0, 1)], 1)
    n = int(2 * r / step) | 1
    if len(P) > 2:
        w = np.hanning(n + 2)[1:-1]
        w /= w.sum()
        e = np.concatenate([q[0] - (q[1] - q[0]) * np.arange(n // 2, 0, -1)[:, None], q,
                q[-1] + (q[-1] - q[-2]) * np.arange(1, n // 2 + 1)[:, None]])
        q = np.stack([np.convolve(e[:, i], w, 'valid') for i in (0, 1)], 1)
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    g = np.gradient(q, axis=0)
    return q, l, np.unwrap(np.arctan2(g[:, 0], -g[:, 1]))


def size_of(p, rig='mixamo'):
    b = p.rig.data.bones
    h = lambda n: np.array((b[n] if n in b else b['mixamorig:' + n]).head_local)
    leg = np.mean([np.linalg.norm(h(s + 'UpLeg') - h(s + 'Leg')) + np.linalg.norm(h(s + 'Leg') - h(s + 'Foot'))
            for s in ('Left', 'Right')])
    i = mocap.IDX
    return leg / (np.linalg.norm(mocap.HEAD[i['thigh.L']] - mocap.HEAD[i['shin.L']])
        + np.linalg.norm(mocap.HEAD[i['shin.L']] - mocap.HEAD[i['foot.L']])) * p.rig.scale[0]


def slide(W, root, contact, fps=24):
    """how far a planted foot still moves, in millimetres (the heel or the ball, whichever carries)"""
    P = mocap.fk(W, root)
    worst = 0
    for j, s in enumerate('LR'):
        pts = mocap.sole_points(W, P, s)
        t = 0
        while t < len(contact):
            if contact[t, j]:
                e = t
                while e + 1 < len(contact) and contact[e + 1, j]:
                    e += 1
                for q in pts:
                    low = q[t:e + 1, 2] < .006
                    v = q[t:e + 1][low][:, :2]
                    if len(v) > 2:
                        d = np.linalg.norm(np.diff(v, axis=0), axis=1)
                        worst = max(worst,
                            float(d[np.diff(np.where(low)[0]) == 1].max()) if (np.diff(np.where(low)[0]) == 1).any()
                            else 0)
                t = e + 1
            else:
                t += 1
    return 1000 * worst


def steps(W, root, contact, frame=1, fps=24):
    """seconds of the film (picture 1 = 0 s) at which a heel lands: for the sound of the steps, left and right in
    turn"""
    P = mocap.fk(W, root)
    out = []
    for j, s in enumerate('LR'):
        c = contact[:, j]
        heel, ball = mocap.sole_points(W, P, s)
        low = np.minimum(heel[:, 2], ball[:, 2])
        for i in np.where(c[1:] & ~c[:-1])[0] + 1:
            k = i
            # the lock begins when the foot rests; the heel touches a little earlier
            while k > 0 and low[k - 1] < .012:
                k -= 1
            out.append(((k / 24.0) + (frame - 1) / fps, s))
    out.sort()
    return [(round(float(t), 3), s) for i, (t, s) in enumerate(out) if i == 0 or t - out[i - 1][0] > .2]


def _soles(W, contact, most=36.0):
    """recordings know nothing about toes (measured: 13 degrees at most, and the wrong way round). A shoe stays
    straight when the heel lands and bends at the ball of the foot when the heel leaves the floor, so that its tip
    stays flat"""
    for j, s in enumerate('LR'):
        F, T = mocap.IDX['foot.' + s], mocap.IDX['toe.' + s]
        pitch = np.degrees(np.arcsin(np.clip((W[:, F] @ np.array([0, -1.0, 0]))[:, 2], -1, 1)))
        flat = np.percentile(pitch[contact[:, j]], 70) if contact[:, j].any() else 0.0
        b = np.where(contact[:, j], np.clip(flat - pitch - 3, 0, most), 0)
        b = np.convolve(np.pad(b, 2, 'edge'), np.array([1, 3, 4, 3, 1]) / 12, 'valid')
        a = np.radians(-b)
        R = np.zeros((len(b), 3, 3))
        R[:, 0, 0] = 1
        R[:, 1, 1] = R[:, 2, 2] = np.cos(a)
        R[:, 1, 2], R[:, 2, 1] = -np.sin(a), np.sin(a)
        W[:, T] = W[:, F] @ R
    return W


def walk(p, path, frame=1, seconds=None, clip='35_01', flip=False, phase=0.0, pace=1.0, z=0.0, fingers=.45, say=True):
    """walks along path (corner points in metres, corners get rounded) at the pace of the recording, which depends
    on the size of the person. z: height of the floor. seconds: left out, until the end of the path. Says the
    speed, how far planted feet slip, and WARNS when somebody arrives early and then walks on the spot"""
    import bpy
    fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    a = cycle(clip, flip)
    k = size_of(p)
    q, l, h = _road(np.asarray(path, float)[:, :2])
    v = float(np.linalg.norm(a['velocity'])) * k * pace
    seconds = seconds or l[-1] / v
    n = int(round(seconds * 24)) + 1
    t = np.arange(n) / 24.0
    T = (len(a['quat']) - 1) / float(a['fps']) / pace
    u = ((t / T + phase) % 1.0) * (len(a['quat']) - 1)
    i = np.minimum(u.astype(int), len(a['quat']) - 2)
    f = (u - i)[:, None]
    A, B = a['quat'][i], a['quat'][i + 1]
    B = B * np.sign((A * B).sum(-1, keepdims=True))
    Q = A * (1 - f[..., None]) + B * f[..., None]
    W = mocap.quat2mat(Q / np.linalg.norm(Q, axis=-1, keepdims=True))
    r = a['root'][i] * (1 - f) + a['root'][i + 1] * f
    s = np.minimum(v * t, l[-1])
    x, y, g = np.interp(s, l, q[:, 0]), np.interp(s, l, q[:, 1]), np.interp(s, l, h)
    c, d = np.cos(g), np.sin(g)
    R = np.zeros((n, 3, 3))
    R[:, 0, 0], R[:, 0, 1], R[:, 1, 0], R[:, 1, 1], R[:, 2, 2] = c, -d, d, c, 1
    root = np.einsum('fij,fj->fi', R, r)
    root[:, 0] += (x - x[0]) / k
    root[:, 1] += (y - y[0]) / k
    W, root, contact, rep = mocap.footlock(np.einsum('fij,fbjk->fbik', R, W), root, fps=24, ground=None)
    W = _soles(W, contact)
    act = dict(quat=mocap.mat2quat(W), root=root, fps=24.0, contact=contact, meta=json.dumps(rep))
    # recorded feet are never quite flat: the shoes would sink 15 mm in the middle
    p.rig.location = (x[0], y[0], z + p.sole + .007)
    p.rig.rotation_euler = (0, 0, 0)
    kit_to_mpfb.drive(p.rig, act, rig='mixamo', frame_start=frame, fingers=fingers)
    ml = slide(W, root, contact) * k
    if say:
        print(
            'WALK %s: %.2f m/s, %.1f m in %.1f s, step cycle %.2f s, planted feet move %.1f mm at most from picture to picture; footlock says %s' % (
                p.name, v, s[-1], seconds, T, ml,
                {q: round(w, 1) for q, w in rep.items() if 'after' in q and isinstance(w, (int, float))}))
    if v * (n - 1) / 24 > l[-1] + .05:
        print(
            'WARNING %s arrives after %.1f s and then walks ON THE SPOT for %.1f s: make the path %.1f m longer or give fewer seconds' % (
                p.name, l[-1] / v, (n - 1) / 24 - l[-1] / v, v * (n - 1) / 24 - l[-1]))
    return dict(end=(float(x[-1]), float(y[-1])), turn=float(math.degrees(g[-1])), speed=v, slide=ml,
        steps=steps(W, root, contact, frame, fps), arrived=v * t[-1] >= l[-1] - .05, last=frame + (n - 1) * fps / 24)


def act(p, clip, frame=1, at=None, turn=0, start=0.0, seconds=None, fingers=.45):
    """a recording as it is. clip: a name or a file; start, seconds: which part of a .bvh (a .npz is taken whole);
    at, turn: where the person begins and looks (degrees, 0 = to -Y)"""
    a, b = start, seconds
    q = _file(clip)
    if q.endswith('.npz'):
        d = q
    elif 'LeftShin' in open(q).read(6000):
        d = soma_to_kit.action(q, a or 0, b)
    else:
        d = soma_to_kit.cmu_action(q, a or 0, b or 6)
    if at is not None:
        p.rig.location = (at[0], at[1], at[2] + p.sole)
    p.rig.rotation_euler = (0, 0, math.radians(turn))
    r = kit_to_mpfb.drive(p.rig, d, rig='mixamo', frame_start=frame, fingers=fingers)
    print('ACT %s: %s, pictures %d to %d' % (p.name, clip, r['first'], r['last']))
    return r


def made(p, file, frame=1, at=(0, 0, 0), turn=0, fingers=.45):
    """a movement of movements.py (Kimodo, .bvh) with its room kept exact: what it reached for stands where it was
    told. Returns where(x, y, z) = a point of ITS room (metres, y up, z ahead, x to the left) as a place in the
    scene, k = how much larger or smaller this person is:
    build the door, the chair, the cup with where() and sizes times k. turn: 0 = its z axis runs along -Y of the
    scene, 180 = along +Y"""
    import bpy
    from mathutils import Matrix, Vector
    f = _file(file)
    keep = mocap.load_bvh
    src = keep(f, soma_to_kit.unit_of(f))
    sec = (src['G'].shape[0] - 1) / src['fps']
    mocap.load_bvh = lambda q, unit=None: soma_to_kit.load_soma(q)
    try:
        W, root, k0 = mocap.retarget(mocap.load_bvh(f), soma_to_kit.TABLE)
        a = mocap.clip_action(f, 0.0, sec, lock=True, face=(0, -1, 0), joints=soma_to_kit.TABLE)
    finally:
        mocap.load_bvh = keep
    r = np.asarray(a['root'], float).copy()
    r[:, :2] += root[0][:2] - r[0, :2]
    # feet on the ring of a bar stool or on a step: the feet lock had set them on the floor
    up = float(np.median(np.asarray(root)[:len(r), 2] - r[:len(root), 2]))
    high = up > .2
    r[:, 2] += up if high else 0
    a['root'] = r
    k = size_of(p) * float(k0)
    p.rig.location = (at[0], at[1], at[2] + p.sole)
    p.rig.rotation_euler = (0, 0, math.radians(turn))
    d = kit_to_mpfb.drive(p.rig, a, rig='mixamo', frame_start=frame, fingers=fingers)
    R = Matrix.Rotation(math.radians(turn), 4, 'Z')
    if .06 < up <= .2:
        print(
            'WARNING %s: in this movement the feet hover %.0f cm above the floor; hips and seat do not fit' % (
                os.path.basename(f), 100 * up))
    if not high:  # the soles stand ON the floor: measured with the shoes this person wears
        n = d['last'] - d['first']
        z = float(np.median(sole(p, [d['first'] + n * i // 6 for i in range(7)]))) / 1000 - at[2]
        p.rig.location.z -= max(-.03, min(.03, z))
        bpy.context.view_layer.update()
    where = lambda x, y, z: Vector(at) + R @ Vector((k * x, -k * z, k * y))
    print('MADE %s: %s, %.1f s, sizes times %.3f, pictures %d to %d, foot slide %s mm' % (p.name, os.path.basename(f),
            sec, k, d['first'], d['last'], [round(v) for q, v in json.loads(a['meta']).items() if 'after' in q]))
    return dict(where=where, k=k, first=d['first'], last=d['last'], seconds=sec, contact=a['contact'])


def palm(p, side, deep=.075):
    """middle of the closed hand in the scene (now): where a handle or a cup lies"""
    import people
    h, m = (p.rig.matrix_world @ people.bone(p, side + n).head for n in ('Hand', 'HandMiddle1'))
    t = p.rig.matrix_world @ people.bone(p, side + 'HandThumb2').head
    u = (m - h).normalized()
    v = (t - h) - u * (t - h).dot(u)
    return h + u * deep * p.scale + v.normalized() * .012


def side_of_palm(p, side):
    """direction out of the palm (the side to which the fingers close)"""
    import people
    h, k, e = (p.rig.matrix_world @ people.bone(p, side + n).head for n in ('Hand', 'HandMiddle1', 'HandMiddle3'))
    u = (k - h).normalized()
    v = (e - k) - u * (e - k).dot(u)
    return v.normalized()


class bones_only:
    """with moves.bones_only(): only skeletons are worked out when the picture changes; skins, clothes and the
    room rest. In a full room one picture takes 2 ms instead of 300"""
    def __enter__(s):
        import bpy
        s.L = [o for o in bpy.data.objects if o.type in ('MESH', 'CURVE', 'CURVES', 'SURFACE', 'FONT',
                'LIGHT') and not o.hide_viewport]
        [setattr(o, 'hide_viewport', True) for o in s.L]
        bpy.context.view_layer.update()
    def __exit__(s, *e):
        import bpy
        [setattr(o, 'hide_viewport', False) for o in s.L]
        bpy.context.view_layer.update()


def _fast(f):
    import functools
    @functools.wraps(f)
    def g(*a, **k):
        with bones_only():
            return f(*a, **k)
    return g


def _reach(p, side, goal):
    """turns upper arm and forearm so that the palm comes to goal (a place in the scene, now); the elbow stays on
    its side"""
    import bpy, people
    from mathutils import Matrix, Vector
    B = [people.bone(p, side + n) for n in ('Arm', 'ForeArm')]
    M = p.rig.matrix_world.inverted()
    g = M @ Vector(goal)
    for _ in range(3):
        bpy.context.view_layer.update()
        S, E = B[0].head.copy(), B[1].head.copy()
        H = M @ palm(p, side)
        l1, l2 = (E - S).length, (H - E).length
        v = g - S
        d = min(max(v.length, abs(l1 - l2) + .01), (l1 + l2) * .998)
        u = v.normalized()
        n = (E - S) - u * (E - S).dot(u)
        n = n.normalized() if n.length > 1e-5 else Vector((0, 0, -1))
        x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        E2 = S + u * x + n * math.sqrt(max(l1 * l1 - x * x, 0))
        q = (E - S).rotation_difference(E2 - S)
        m = B[0].matrix
        B[0].matrix = Matrix.Translation(S) @ q.to_matrix().to_4x4() @ Matrix.Translation(-S) @ m
        bpy.context.view_layer.update()
        E, H = B[1].head.copy(), M @ palm(p, side)
        q = (H - E).rotation_difference(S + u * d - E)
        m = B[1].matrix
        B[1].matrix = Matrix.Translation(E) @ q.to_matrix().to_4x4() @ Matrix.Translation(-E) @ m
    return B


def _low_hand(p, side):
    """lowest point of the hand now (bones of palm and fingers, 9 mm of flesh below them)"""
    import people
    return min(min((p.rig.matrix_world @ e).z for e in (b.head, b.tail))
        for b in (people.bone(p, side + 'Hand' + n) for n in ('Index1', 'Index3', 'Middle1', 'Middle3', 'Ring3',
                'Pinky3', 'Thumb3'))) - .009


@_fast
def above(p, z, last, first=1, gap=.010, sides=('Left', 'Right')):
    """hands lie ON the table and not in it: wherever a hand would be lower than z (height of the table top) the
    arm is lifted, softly. A movement is made for a stick figure; our people have a little longer arms (measured:
    up to 5 cm deep in the wood without this). Call it before hold()"""
    import bpy
    from mathutils import Vector
    sc = bpy.context.scene
    out = {}
    for s in sides:
        need = []
        for f in range(first, last + 1):
            sc.frame_set(f)
            need.append(max(0.0, z + gap - _low_hand(p, s)))
        # never less than needed, and without a jolt
        need = np.array(need)
        q = np.pad(need, 8, 'edge')
        top = np.array([q[i:i + 9].max() for i in range(len(need) + 8)])
        w = np.hanning(11)[1:-1]
        w /= w.sum()
        lift = np.convolve(top, w, 'valid')[:len(need)]
        for f, u in zip(range(first, last + 1), lift):
            sc.frame_set(f)
            B = _reach(p, s, palm(p, s) + Vector((0, 0, float(u)))) if u > 1e-4 else None
            if B:
                [c.keyframe_insert('rotation_quaternion', frame=f) for c in B]
        out[s] = float(lift.max())
    print('ABOVE %s: table %.2f m, arms lifted by up to %s cm' % (p.name, z,
            [round(100 * v, 1) for v in out.values()]))
    return out


@_fast
def keep_off(p, plane, first, last, gap=.03, wide=.95, sides=('Left', 'Right')):
    """a hand stays in front of something flat that moves, a door leaf that swings beside or ahead of the person:
    wherever fingers or palm would come nearer than `gap` the arm is drawn back, softly.
    plane(picture) -> (a point of the face, its normal towards the person, the direction in which the leaf goes on
    from that point); wide: how far it goes on. Call it after grip() for the hand that has let go, with `first` a
    few pictures later"""
    import bpy, people
    from mathutils import Vector
    sc = bpy.context.scene
    out = {}
    N = ['Hand' + n for n in ('', 'Index1', 'Index3', 'Middle1', 'Middle3', 'Ring3', 'Pinky1', 'Pinky3', 'Thumb2',
            'Thumb3')]
    for s in sides:
        a = first[s] if isinstance(first, dict) else first
        F = range(a, last + 1)
        need = []
        for f in F:
            sc.frame_set(f)
            o, n, u = (Vector(v) for v in plane(f))
            P = [p.rig.matrix_world @ e for b in (people.bone(p, s + m) for m in N) for e in (b.head, b.tail)]
            near = [(q - o).dot(n) for q in P if -.03 < (q - o).dot(u) < wide + .03]
            need.append(max(0.0, gap + .010 - min(near)) if near and min(near) > -.30 else 0.0)
        need = np.array(need)
        q = np.pad(need, 6, 'edge')
        top = np.array([q[i:i + 7].max() for i in range(len(need) + 6)])
        w = np.hanning(9)[1:-1]
        w /= w.sum()
        lift = np.convolve(top, w, 'valid')[:len(need)]
        for f, u in zip(F, lift):
            if u < 1e-4:
                continue
            sc.frame_set(f)
            [c.keyframe_insert('rotation_quaternion', frame=f) for c in _reach(p, s,
                    palm(p, s) + Vector(plane(f)[1]) * float(u))]
        out[s] = round(100 * float(lift.max()), 1)
    print('KEEP OFF %s: arms drawn back by up to %s cm' % (p.name, out))
    return out


@_fast
def hold(p, things, first, last, side='Right', blend=9, thick=None, frames=None, on=None):
    """takes a cup or a glass, drinks, puts it back. things = one or more objects that belong together (glass and
    beer), standing upright on the table. They are moved to where the hand comes down; the arm goes down to them
    until the palm lies beside them; from picture `first` they go with the palm, always upright, until `last`, and
    stand again.
    thick = radius of what the fingers close round (default: from the box); on = height of the table top when the
    glass comes from somewhere else (a shelf)"""
    import bpy
    from mathutils import Matrix, Vector
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    L = [bpy.data.objects[n] if isinstance(n,
            str) else n for n in (things if isinstance(things, (list, tuple)) else [things])]
    B = np.array([o.matrix_world @ Vector(c) for o in L for c in o.bound_box])
    lo, hi = B.min(0), B.max(0)
    c = Vector((lo + hi) / 2)
    r = thick if thick is not None else float(min(hi[0] - lo[0], hi[1] - lo[1])) / 2
    z0 = 0 if on is None else on - lo[2]
    c.z += z0
    M0 = [Matrix.Translation((0, 0, z0)) @ o.matrix_world for o in L]
    end = frames or sc.frame_end
    out = lambda: (lambda n: Vector((n.x, n.y, n.z * .3)).normalized() * max(0, r - .012))(side_of_palm(p, side))
    far = []
    for mid in (first, last):  # down to the cup and away from it again
        sc.frame_set(mid)
        P0 = palm(p, side)
        # beside the cup, but the hand stays on the table
        dz = max(c.z - (P0 + out()).z, lo[2] + z0 + .004 - _low_hand(p, side))
        far.append(dz)
        for f in range(max(sc.frame_start, mid - blend), min(end, mid + blend) + 1):
            sc.frame_set(f)
            w = .5 + .5 * math.cos(math.pi * (f - mid) / (blend + 1))
            [b.keyframe_insert('rotation_quaternion', frame=f) for b in _reach(p, side,
                    palm(p, side) + Vector((0, 0, dz * w)))]
    W = {}
    for f in range(first, last + 1):
        sc.frame_set(f)
        W[f] = palm(p, side) + out()
    a, b = W[first], W[last]
    sh, dn = Vector((a.x - c.x, a.y - c.y, 0)), Vector((b.x - c.x, b.y - c.y, 0))
    # a small cup is held a little below the palm; it must not jump up into it
    held = lambda f: (a.z - c.z) + (b.z - a.z) * (f - first) / max(1, last - first)
    for f in range(sc.frame_start, end + 1):
        d = sh if f <= first else dn if f >= last else W[f] - c - Vector((0, 0, held(f)))
        d = Vector((d.x, d.y, max(0, d.z)))
        for o, M in zip(L, M0):
            o.matrix_world = Matrix.Translation(d) @ M
            o.keyframe_insert('location', frame=f)
    print(
        'HOLD %s by %s: pictures %d to %d, moved %.2f m to the hand, the arm went %.1f and %.1f cm further to it' % (
            L[0].name, p.name, first, last, sh.length, 100 * far[0], 100 * far[1]))


@_fast
def grip(p, side, target, frames, blend=6):
    """holds on exactly: turns upper arm and forearm so that the palm lies on target(frame) (a place in the scene)
    in these pictures; fades in and out over `blend` pictures before and after. Says how far it had to pull (more
    than 6 cm: the movement does not fit the thing)"""
    import bpy, people
    from mathutils import Matrix, Quaternion, Vector
    sc = bpy.context.scene
    F = list(frames)
    a, b = F[0], F[-1]
    far = 0
    N = [side + 'Arm', side + 'ForeArm']
    B = [people.bone(p, n) for n in N]
    old = {}
    for f in range(a - blend, b + blend + 1):
        sc.frame_set(f)
        old[f] = (palm(p, side), [q.rotation_quaternion.copy() for q in B])
    for f in sorted(old):
        w = 1.0 if a <= f <= b else (f - a + blend) / blend if f < a else (b + blend - f) / blend
        w = w * w * (3 - 2 * w)
        sc.frame_set(f)
        if w <= 0:
            continue
        goal = target(min(max(f, a), b))
        far = max(far, (goal - palm(p, side)).length if a <= f <= b else 0)
        M = p.rig.matrix_world.inverted()
        g = M @ (palm(p, side).lerp(goal, w))
        _reach(p, side, p.rig.matrix_world @ g)
        for c in B:
            c.keyframe_insert('rotation_quaternion', frame=f)
    e = []
    for f in F:
        sc.frame_set(f)
        e.append((palm(p, side) - target(f)).length)
    print('GRIP %s %s: pictures %d to %d, had to pull up to %.1f cm, now at most %.1f mm off%s' % (p.name, side, a, b,
            100 * far, 1000 * max(e),
            ' (picture %d; further off than 1 cm in %d of %d: the arm is too short, come nearer)' % (
                F[e.index(max(e))], sum(x > .01 for x in e), len(e)) if max(e) > .01 else ''))
    return max(e)


def sole(p, frames):
    """for tests: lowest point of shoes and body at these pictures, in millimetres above the floor"""
    import bpy
    out = []
    for f in frames:
        bpy.context.scene.frame_set(int(f))
        D = bpy.context.evaluated_depsgraph_get()
        z = []
        for o in [p.parts.get('shoes', p.body)]:
            e = o.evaluated_get(D)
            m = e.to_mesh()
            M = np.array(e.matrix_world)
            v = np.empty(3 * len(m.vertices))
            m.vertices.foreach_get('co', v)
            z.append((v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])[:, 2].min())
            e.to_mesh_clear()
        out.append(1000 * min(z))
    return out
