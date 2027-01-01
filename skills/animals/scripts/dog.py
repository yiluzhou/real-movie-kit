"""Makes a furry Shiba dog that walks, trots, lies down, sleeps and greets people like a real dog, for a Blender scene.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, dog      # inside Blender, also without a window
    d = dog.make("Rex")                             # .4 s: skin, fur, eyes, skeleton; 39 cm at the shoulder. hairs=.3
                                                    # for a dog far away. Once before the first use: run build_shiba
    r = dog.go(d, "trot", [(0, 6), (0, 0), (-2, -4)], frame=1, seconds=8, speed=1.2, before=4)        # along any path,
                                                    # metres; walk .85, trot 1.1 to 1.6, canter 2.4, gallop 3.2 m/s;
                                                    # ground=lambda x, y: height
    dog.play(d, "D1_004", start=2, seconds=8, at=(1, 2, 0), turn=30)        # a recording as it is, dog.recordings()
    dog.chain(d, [("D1_061", 20.2, 20.7), ("D1_061", 20.7, 25.6, dict(rate=1.18))], at=(0, 0), to=(0, -1.6), by=3.5,
              straight=1, life=dict(wag=[(0, 0), (3, 1)], ears=[(0, -1), (3, 1)], mouth=[(0, 0)]))       # several
                                                    # recordings as ONE movement: stands, runs, looks up, wags
    dog.act(d, "sitting", at=(1, 2, 0), turn=30, last=120, mouth="closed")  # the model's own movements: standing,
                                                    # sitting, shake (gives paw), rollover, play_dead
    dog.collar(d); dog.leash(d, hand=lambda f: (x, y, z), file="FILM/leash.pc2", length=1.26)         # hangs and swings
                                                    # by its own weight, over the back and never through the dog

r["lands"] says when and where every paw comes down (for the sound), r["slides_mm"] how far a planted paw moves (2 to
5 mm). The dog looks to -Y (turn=0), like the people. Everything it does lies in its bones, so d.rig can still be
moved as a whole. life= adds what no recording has (wagging, looking somewhere, ears, closed eyes, breath, a head laid
on the paws): see alive(). Look at a movement with see_move.py before it goes into a film. Which recording holds what:
references/dog-recordings.md.

Its names belong into the description of the film (dog.CREDIT). The model is by quander, CC BY 4.0. The recorded
movements (go, play, chain) are by H. Zhang, S. Starke, T. Komura and J. Saito, SIGGRAPH 2018, CC BY-NC 4.0: only for
films without money. With act() alone the recordings are not used and dog.MODEL is enough.

Holds up to 250 pixels high in a 1080p picture like a filmed dog, up to 800 from the side or at an angle with the
mouth closed. From the front near by it smiles like a toy.
"""

# kit: runs=module needs=shiba,dog-motion card=no test=test_dog from=shiba,ai4animation

import bpy, os, sys, zipfile, numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import fur
MODEL = 'Dog: "Animated Dog, Shiba Inu" by quander (sketchfab.com), CC BY 4.0, changed.'
MOVES = ('Dog movements: H. Zhang, S. Starke, T. Komura, J. Saito, "Mode-Adaptive Neural Networks for Quadruped Motion '
    'Control" (SIGGRAPH 2018), CC BY-NC 4.0, changed.')
CREDIT = MODEL + ' ' + MOVES
# recording, from, to (seconds), its speed
GAITS = dict(walk=('D1_007_KAN01_001', 1.7, 9.4, 1.08), trot=('D1_009_KAN01_002', 4.4, 8.9, 1.90),
    canter=('D1_010_KAN01_003', .35, 3.0, 3.2), gallop=('D1_010_KAN01_002', .3, 2.4, 4.2))
# one picture in which the real dog stands straight: the bridge between both skeletons
STAND = ('D1_055_KAN01_001', 6390)
FRONT, REAR = .72, .79  # height of our shoulder and hip against those of the recorded dog
# length of our steps against the recorded ones: our dog has a short back, with longer steps the hind paws would kick
# the front ones
STEP = dict(walk=.65, trot=.60, canter=.62, gallop=.62)
# front paws further forward, hind paws further back, hind paws further out (metres)
APART = dict(walk=(.010, .012, 0), trot=(.010, .034, 0), canter=(.015, .015, .022), gallop=(.015, .015, .022))
# hips and shoulders lower than in standing: a moving dog bends its legs
DROP = dict(walk=(.004, .016), trot=(.006, .023), canter=(.010, .026), gallop=(.010, .028))
# from the hip joint down to the skin of the rump of a lying dog (measured in five recordings: 58 to 68 mm)
SIT = .064
# so high above the ground stay the joints of a dog that lies (metres; half the thickness of the leg there, less what
# is pressed flat)
LEAST = dict(shoulder=.045, elbow=.015, wrist=.018, knee=.030, ankle=.010)
MOUTH = ('jaw', 'tongue', 'lip', 'mouth_corner')
# picture 150 of the model's own standing and sitting: the mouth is closed
SHUT = 150
# picture 208: both eyes are closed (it blinks)
CLOSED = 208
# so high above the floor lies the chin of a dog that rests (skin; the fur fills the rest)
CHIN = .010
# so far the shoulder blade glides over the ribs, as in a real dog (it has no collar bone)
GLIDE = .030


class Dog:
    def __init__(s, **k):
        s.__dict__.update(k)


def built():
    """the file with the furred dog; says what to do if it has not been built yet"""
    f = moviekit.made('shiba') + '/shiba.blend'
    if not os.path.isfile(f):
        moviekit.store('shiba', 'shiba.glb')  # not even the model is here: says how to fetch it
        raise moviekit.Missing('The dog has no fur yet. The model is here; the furred dog has to be built out of it '
            'once (under a minute, processor, 140 MB):\n  python "%s/kit.py" run build_shiba' % moviekit.ROOT)
    return f


def make(name='Dog', at=(0, 0, 0), turn=0, hairs=1.0):
    """puts a dog into the scene. hairs: share of its 945,000 hairs, thicker ones instead (.3 far away, .05 for
    tests)"""
    f = built()
    with bpy.data.libraries.load(f, link=False) as (a, b):
        b.collections = ['Shiba']
        b.actions = [x for x in a.actions if x.startswith('Shiba_') and x not in bpy.data.actions]
    c = b.collections[0]
    c.name = name
    bpy.context.scene.collection.children.link(c)
    g = {o.name.split('.')[0].replace('Shiba_', '').replace('Shiba', 'rig'): o for o in c.objects}
    rig = g['rig']
    rig.rotation_mode = 'XYZ'
    rig.location = at
    rig.rotation_euler = (0, 0, np.radians(turn))
    if hairs < 1:
        for o in g.values():
            if o.type == 'CURVES':
                fur.thin(o, round(1 / hairs))
    for o in c.objects:
        o.name = name + '_' + next(k for k, v in g.items() if v is o)
    d = Dog(name=name, rig=rig, skin=g['skin'], eyes=g['eyes'], mouth=g['mouth'],
        coats=[o for o in g.values() if o.type == 'CURVES'], collection=c, K=rig['units'])
    d.rest = {b.name: np.array(b.matrix_local) for b in rig.data.bones}
    d.order = [b.name for b in rig.data.bones]
    d.parent = {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
    return d


# ---------------------------------------------------------------- the recordings
_Z, _C = {}, {}


def recordings():
    """names of the 51 recordings of a real dog"""
    z = zipfile.ZipFile(moviekit.store('dog-motion', 'MotionCapture.zip'))
    return sorted(n[:-4] for n in z.namelist() if n.endswith('.bvh'))


def _bvh(name):
    """places (pictures x joints x 3, metres, Z up) and turns of all joints, 60 a second"""
    if name in _Z:
        return _Z[name]
    full = next((n for n in recordings() if n == name), None) or next((n for n in recordings() if n.startswith(name)),
        None)
    if not full:
        raise SystemExit('no recording %s: %s' % (name, ', '.join(recordings())))
    T = iter(zipfile.ZipFile(moviekit.store('dog-motion', 'MotionCapture.zip')).read(full + '.bvh').decode('ascii',
            'replace').splitlines())
    names, par, off, ch, st = [], [], [], [], []
    for ln in T:
        t = ln.split()
        if not t:
            continue
        if t[0] in ('ROOT', 'JOINT', 'End'):
            names.append(t[1] if t[0] != 'End' else names[-1] + '_end')
            par.append(st[-1] if st else -1)
            off.append(None)
            ch.append([])
        elif t[0] == '{':
            st.append(len(names) - 1)
        elif t[0] == '}':
            st.pop()
        elif t[0] == 'OFFSET':
            off[-1] = [float(x) for x in t[1:4]]
        elif t[0] == 'CHANNELS':
            ch[-1] = t[2:]
        elif t[0] == 'MOTION':
            break
    next(T)
    next(T)
    D = np.array([[float(x) for x in ln.split()] for ln in T if ln.strip()])
    F, J = len(D), len(names)
    P, R = np.zeros((F, J, 3)), np.zeros((F, J, 3, 3))
    c = 0
    for i in range(J):
        t, r = np.tile(off[i], (F, 1)), np.tile(np.eye(3), (F, 1, 1))
        for q in ch[i]:
            v = D[:, c]
            c += 1
            k = 'XYZ'.index(q[0])
            if q.endswith('position'):
                t[:, k] = v
            else:
                a = np.radians(v)
                m = np.zeros((F, 3, 3))
                u, w = (k + 1) % 3, (k + 2) % 3
                m[:, k, k] = 1
                m[:, u, u] = m[:, w, w] = np.cos(a)
                m[:, u, w] = -np.sin(a)
                m[:, w, u] = np.sin(a)
                r = r @ m
        if par[i] < 0:
            P[:, i], R[:, i] = t, r
        else:
            P[:, i] = P[:, par[i]] + np.einsum('fij,fj->fi', R[:, par[i]], t)
            R[:, i] = R[:, par[i]] @ r
    A = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]])
    _Z[name] = _Z[full] = (np.einsum('ij,fkj->fki', A, P) / 100, np.einsum('ij,fkjl->fkil', A, R),
        {n: i for i, n in enumerate(names)})
    return _Z[name]


def _smooth(a, n):
    n = int(n) | 1
    if n < 3:
        return a
    w = np.hanning(n + 2)[1:-1]
    w /= w.sum()
    h = n // 2
    a = np.asarray(a, float)
    b = a.reshape(len(a), -1)
    p = np.concatenate([2 * b[:1] - b[h:0:-1] if len(b) > h else np.repeat(b[:1], h, 0), b,
            2 * b[-1:] - b[-2:-h - 2:-1] if len(b) > h + 1 else np.repeat(b[-1:], h, 0)])
    return np.stack([np.convolve(p[:, i], w, 'valid') for i in range(b.shape[1])], 1)[:len(a)].reshape(a.shape)


def _rz(a):
    a = np.asarray(a, float)
    c, s, o = np.cos(a), np.sin(a), np.zeros_like(a)
    return np.stack([np.stack([c, -s, o], -1), np.stack([s, c, o], -1), np.stack([o, o, o + 1], -1)], -2)


def _rx(a):
    a = np.asarray(a, float)
    c, s, o = np.cos(a), np.sin(a), np.zeros_like(a)
    return np.stack([np.stack([o + 1, o, o], -1), np.stack([o, c, -s], -1), np.stack([o, s, c], -1)], -2)


def _ry(a):
    a = np.asarray(a, float)
    c, s, o = np.cos(a), np.sin(a), np.zeros_like(a)
    return np.stack([np.stack([c, o, s], -1), np.stack([o, o + 1, o], -1), np.stack([-s, o, c], -1)], -2)


def _turn(ax, a):
    c, s = np.cos(a)[:, None, None], np.sin(a)[:, None, None]
    x, y, z = ax.T
    o = np.zeros_like(x)
    K = np.stack([np.stack([o, -z, y], -1), np.stack([z, o, -x], -1), np.stack([-y, x, o], -1)], -2)
    return np.eye(3) + s * K + (1 - c) * K @ K


def _ortho(R):
    u, _, v = np.linalg.svd(R)
    d = np.linalg.det(u @ v)
    u[..., :, 2] *= d[..., None]
    return u @ v


def _mix(A, B, w):
    return _ortho(A * (1 - w) + B * w)


def _ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class _Moves:
    """a recording seen from the dog itself: it always looks towards -Y, stands over the origin; how fast it goes
    is kept apart (s: metres along its way, side: heading)"""
    def __init__(m, name, a, b, stride=.6):
        P, R, i = _bvh(name)
        a, b = max(0, int(a)), min(len(P), int(b))
        lo, hi = max(0, a - 60), min(len(P), b + 60)
        P, R = P[lo:hi], R[lo:hi]
        hip, sh = P[:, [i['LeftUpLeg'], i['RightUpLeg']]].mean(1), P[:, [i['LeftArm'], i['RightArm']]].mean(1)
        n = int(stride * 60)
        way = _smooth(((hip + sh) / 2)[:, :2], n)
        f = (sh - hip)[:, :2]
        psi = _smooth(np.unwrap(np.arctan2(f[:, 1], f[:, 0])), n)
        A = _rz(-np.pi / 2 - psi)
        q = P.copy()
        q[..., :2] -= way[:, None]
        k = slice(a - lo, b - lo)
        m.P = np.einsum('fij,fkj->fki', A, q)[k]
        m.R = np.einsum('fij,fkjl->fkil', A, R)[k]
        m.way, m.psi, m.i = way[k], psi[k], i
        m.v = np.linalg.norm(np.gradient(way, axis=0), axis=1)[k] * 60
        paw = P[:, [i['LeftHand_end'], i['RightHand_end'], i['LeftFoot_end'], i['RightFoot_end']]]
        m.low = np.percentile(paw[..., 2], 4, axis=0)
        sp = np.linalg.norm(np.gradient(paw, axis=0)[..., :2], axis=2) * 60
        sp = _smooth(sp, 5)
        m.down = ((sp < np.maximum(.22, .42 * np.linalg.norm(np.gradient(way, axis=0), axis=1) * 60)[:,
                    None]) & (paw[..., 2] < m.low + .035))[k]

    def at(m, t):
        """the recording at any moments t (pictures of 60 a second, also between two)"""
        o = object.__new__(_Moves)
        t = np.clip(t, 0, len(m.P) - 1.001)
        j = t.astype(int)
        w = t - j
        o.i, o.low = m.i, m.low
        o.P = m.P[j] * (1 - w)[:, None, None] + m.P[j + 1] * w[:, None, None]
        o.R = _mix(m.R[j], m.R[j + 1], w[:, None, None, None])
        o.way = m.way[j] * (1 - w)[:, None] + m.way[j + 1] * w[:, None]
        o.psi = m.psi[j] * (1 - w) + m.psi[j + 1] * w
        o.v = m.v[j] * (1 - w) + m.v[j + 1] * w
        o.down = m.down[np.rint(t).astype(int)]
        return o

    def round(m, seconds, blend=12):
        """repeat a steady walk without a jolt: the two moments that look most alike become one. Gives the
        moments and shares to be mixed"""
        q = np.c_[m.P.reshape(len(m.P), -1), np.gradient(m.P, axis=0).reshape(len(m.P), -1) * 8]
        n = len(q)
        best = None
        least = int(.55 * n)
        for a in range(blend, n - least - blend - 1):
            d = np.linalg.norm(q[a + least:n - blend] - q[a], axis=1)
            j = int(d.argmin())
            best = min(best, (d[j], a, a + least + j)) if best else (d[j], a, a + least + j)
        m.loop = best
        return best


def _long(m, count, rate, phase=0.0):
    """count pictures of a gait, `rate` recorded pictures each; repeated as often as needed"""
    n = len(m.P)
    if count * rate + phase * 40 < n - 2:
        return m.at(phase * 40 + np.arange(count) * rate)
    _, a, b = m.round(1)
    L = b - a
    t = a + (phase * 40 + np.arange(count) * rate)
    # in the last quarter second before the seam the beginning fades in
    k = 14.0
    u = (t - a) % L
    o = m.at(a + u)
    near = np.clip((u - (L - k)) / k, 0, 1)
    near = np.where(t - a < L - k, near * (t - a >= L - k), near)
    p = m.at(a + u - L)
    w = _ease(near)
    o.P = o.P * (1 - w)[:, None, None] + p.P * w[:, None, None]
    o.R = _mix(o.R, p.R, w[:, None, None, None])
    o.v = o.v * (1 - w) + p.v * w
    o.down = np.where((w > .5)[:, None], p.down, o.down)
    return o


# ---------------------------------------------------------------- from the recorded dog to ours
LEGS = dict(LF=('L_clavicle L_shoulder L_elbow L_wrist L_hand',
        'LeftShoulder LeftArm LeftForeArm LeftHand LeftHand_end'),
    RF=('R_clavicle R_shoulder R_elbow R_wrist R_hand',
        'RightShoulder RightArm RightForeArm RightHand RightHand_end'),
    LH=('L_hip L_knee L_ankle L_foot', 'LeftUpLeg LeftLeg LeftFoot LeftFoot_end'),
    RH=('R_hip R_knee R_ankle R_foot', 'RightUpLeg RightLeg RightFoot RightFoot_end'))


# 0 = forwards, 90 = up, seen from the side
def _angles(Q):
    d = np.diff(Q, axis=-2)
    return np.arctan2(d[..., 2], -d[..., 1])


def _solve(l, start, goal, stiff, rounds=30, least=None):
    """angles of a leg (seen from the side) whose end lies at the goal and that differ as little as possible from
    the recorded ones. least (pictures x joints between): how high these joints must stay, or the elbow of a lying
    dog goes through the floor"""
    th = start.copy()
    w = 1 / np.asarray(stiff, float)
    reach = l.sum() * .998
    r = np.linalg.norm(goal, axis=1)
    goal = goal * np.minimum(1, reach / np.maximum(r, 1e-9))[:, None]
    n = len(l)
    low = None if least is None else np.tril(np.ones((n, n)))[:n - 1]
    # nobody lies: as before
    if low is not None and not (np.cumsum(l * np.sin(th), axis=1)[:, :-1] < least + .03).any():
        low = None
    if low is not None:
        rounds += 14
    for k in range(rounds):
        e = goal - np.stack([(l * np.cos(th)).sum(1), (l * np.sin(th)).sum(1)], 1)
        J = np.stack([-l * np.sin(th), l * np.cos(th)], 1)
        M = np.einsum('fai,i,fbi->fab', J, w, J) + 1e-7 * np.eye(2)
        d = np.einsum('i,fai,fa->fi', w, J, np.linalg.solve(M, e[..., None])[..., 0])
        if low is not None:  # what is still free after the paw is where it belongs lifts the joints that are too low
            Q = (l * np.cos(th))[:, None] * low[None]
            miss = np.maximum(least - np.cumsum(l * np.sin(th), axis=1)[:, :-1], 0)
            Q = Q * (miss > 0)[..., None]
            free = np.diag(w)[None] - np.einsum('i,fai,fab,fbj,j->fij', w, J, np.linalg.inv(M), J, w)
            G = np.einsum('fai,fij->faj', Q, free)
            d = d + np.einsum('faj,fa->fj', G,
                np.linalg.solve(np.einsum('faj,fbj->fab', G, Q) + 1.5e-4 * np.eye(n - 1),
                    (miss - np.einsum('faj,fj->fa', Q, d) * (miss > 0))[..., None])[..., 0])
        th = th + np.clip(d, -.35, .35)
        # on the way it keeps leaning towards the recorded posture
        if k < rounds - 6:
            th = th + .12 * (start - th) @ np.diag(np.ones(len(l)))
    return th, r - reach


def _pose(d, m, plant, drop, frames, world, step=.65, face='standing', tail=1.0, head=14.0, under=0.0, life=None,
    settle=1.0):
    """m: _Moves with one entry for every picture; world: turn and place of the way for every picture (F x 3 x 3,
    F x 3); plant(...) gives the paws in the world. step, drop, head: one number or one for every picture. life:
    look, wag, ears, mouth, see `alive`"""
    life = life or {}
    K, i, F = d.K, m.i, len(m.P)
    J = {n: d.rest[n][:3, 3] for n in d.order}
    SP, SR, si = _bvh(STAND[0])
    ref = _Moves(STAND[0], STAND[1], STAND[1] + 2, 1.0)
    T = lambda n: m.R[:, i[n]] @ ref.R[0, i[n]].T
    I = np.tile(np.eye(3), (F, 1, 1))
    Rt = {}
    hips, low, up, neck, head_ = (_ortho(T(n)) for n in ('Hips', 'Spine', 'Spine1', 'Neck', 'Head'))
    Rt.update(COG=hips, pelvis=hips, spine_1=_mix(hips, low, .7), spine_2=_mix(low, up, .55), chest=up,
        neck_base=_mix(up, neck, .55), neck_mid=neck, head=head_)
    # shoulders lower than hips; a Shiba carries its head high
    nod = np.arcsin(np.clip((drop[1] - drop[0]) / (43.2 * K), -.3, .3))
    up_ = np.radians(head)
    for n, a in (('COG', nod), ('pelvis', nod), ('spine_1', nod), ('spine_2', nod), ('chest', nod),
        ('neck_base', nod - .6 * up_), ('neck_mid', -up_), ('head', -.4 * up_)):
        Rt[n] = _rx(a) @ Rt[n]
    hips = Rt['pelvis']
    hipc = (J['L_hip'] + J['R_hip']) / 2
    hs = m.P[:, [i['LeftUpLeg'], i['RightUpLeg']]].mean(1)
    h0 = ref.P[0, [i['LeftUpLeg'], i['RightUpLeg']]].mean(0)
    body = np.linalg.norm(hipc[1] - (J['L_shoulder'] + J['R_shoulder'])[1] / 2)
    mid = body / 2
    # where the middle of both hips is
    C = np.stack([REAR * hs[:, 0], mid + step * (hs[:, 1] - np.median(hs[:, 1])),
            hipc[2] + REAR * (hs[:, 2] - h0[2]) - drop[0]], 1)
    D = {}
    def put(n, R, at):
        M = np.tile(np.eye(4), (F, 1, 1))
        M[:, :3, :3] = R
        M[:, :3, 3] = at - np.einsum('fij,j->fi', R, J[n])
        D[n] = M
        return M
    def point(n, p):
        return np.einsum('fij,j->fi', D[n][:, :3, :3], p) + D[n][:, :3, 3]
    chain = ['spine_1', 'spine_2', 'chest', 'neck_base', 'neck_mid', 'head']
    own = _trunk(d)
    if 'wag' in life:  # the whole rear goes with the tail: hips turn against it, the shoulders stay where they are
        a = -.20 * life['wag']
        back = np.linalg.norm(hipc[1] - J['chest'][1])
        for n, k in (('COG', 1), ('pelvis', 1), ('spine_1', .55), ('spine_2', .2)):
            Rt[n] = _rz(a * k) @ _ry(-.5 * a * k) @ Rt[n]
        hips = Rt['pelvis']
        C[:, 0] -= .62 * back * np.sin(a)
    if 'look' in life:  # neck and head turn towards a place, each its share, never further than a neck can
        L, wl = life['look']
        put('pelvis', hips, C + np.einsum('fij,j->fi', hips, J['pelvis'] - hipc))
        D['COG'] = D['pelvis'].copy()
        for a, b in zip(['COG'] + chain, chain):
            put(b, Rt[b], point(a, J[b]))
        g0 = fur.unit(J['nose'] - J['head'] + np.array([0, 0, .022]))
        g = np.einsum('fij,j->fi', Rt['head'], g0)
        t = fur.unit(np.einsum('fji,fj->fi', world[0], L - world[1]) - point('head', J['head']))
        ch = Rt['chest']
        t = np.einsum('fji,fj->fi', ch, t)
        side, up2 = np.arctan2(t[:, 0], -t[:, 1]), np.arcsin(np.clip(t[:, 2], -1, 1))
        most = lambda x, l: x / (1 + np.abs(x / l) ** 4) ** .25
        side, up2 = most(side, 1.5), most(up2, .95)
        t = np.stack([np.sin(side) * np.cos(up2), -np.cos(side) * np.cos(up2), np.sin(up2)], 1)
        t = np.einsum('fij,fj->fi', ch, t)
        ax = np.cross(g, t)
        sn = np.linalg.norm(ax, axis=1)
        an = np.arctan2(sn, (g * t).sum(1)) * wl
        ax = ax / np.maximum(sn, 1e-6)[:, None]
        d.looks = np.degrees(an)
        for n, k in (('neck_base', .30), ('neck_mid', .62), ('head', 1.0)):
            Rt[n] = _turn(ax, an * k) @ Rt[n]
    lies, down, breast, shift = np.zeros(F), np.zeros(F), _belly(d), {}
    def body_():
        put('pelvis', Rt['pelvis'], C + np.einsum('fij,j->fi', Rt['pelvis'], J['pelvis'] - hipc))
        D['COG'] = D['pelvis'].copy()
        for a, b in zip(['COG'] + chain, chain):
            put(b, Rt[b], point(a, J[b]) + shift.get(b, 0))
    def lowest(P):
        z = np.concatenate([np.einsum('fj,kj->fk', D[n][:, 2, :3], q) + D[n][:, 2, 3:] for n, q in P], 1)
        y = np.concatenate([np.einsum('fj,kj->fk', D[n][:, 1, :3], q) + D[n][:, 1, 3:] for n, q in P], 1)
        k = z.argmin(1)
        f = np.arange(F)
        return z[f, k], y[f, k]
    body_()
    near = lambda z: 1 - _ease((z - .045) / .05)
    # the thighs lie under it, so it is measured from the hip joints
    def rump():
        h = (point('pelvis', J['L_hip']) + point('pelvis', J['R_hip'])) / 2
        return h[:, 2] - SIT, h[:, 1]
    # bones of another dog: its breast would hang 2 to 3 cm above the floor and the sun shine through under it
    if settle and lowest(breast)[0].min() < .09:
        for again in range(4):
            (zf, yf), (zr, yr) = lowest(breast), rump()
            wf = near(zf)
            wr = near(zr) * wf
            a, b = _smooth(np.stack([(-.004 - zf) * wf, (.004 - zr) * wr], 1) * settle, 7).T
            q = np.clip((b - a) / np.maximum(yr - yf, .12), -.25, .25)
            for n in ('COG', 'pelvis', 'spine_1', 'spine_2', 'chest'):
                Rt[n] = _rx(q) @ Rt[n]
            C[:, 2] += b + q * (yr - C[:, 1])
            body_()
        lies, down = np.minimum(wf, wr), wf
    hips = Rt['pelvis']
    d.lies = lies
    # it lays its head down: the neck stretches forward and down until the chin lies on the paws, the head stays
    # nearly level and hardly turns any more
    if 'chin' in life and life['chin'].max() > 0:
        wc = life['chin']
        W = wc[:, None, None]
        f = np.einsum('fij,j->fi', Rt['head'], np.array([0, -1., 0]))
        yaw = _smooth(np.arctan2(f[:, 0], -f[:, 1]), 25)
        q = _ease((wc - .8) / .2)
        yaw = .45 * yaw * (1 - q) + (life['turned'] if 'turned' in life else .45 * np.median(yaw)) * q
        d.turned = float(np.degrees(np.median(yaw[wc > .95]))) if (wc > .95).any() else 0.0
        lay = _rz(yaw) @ _rx(np.full(F, np.radians(12)))
        deep = np.einsum('fj,kj->fk', lay[:, 2], _head(d) - J['head']).min(1)
        joints = ('neck_base', 'neck_mid', 'head')
        L = np.r_[0, np.cumsum([np.linalg.norm(J[b] - J[a]) for a, b in zip(('chest',) + joints, joints)])]
        at0 = {n: point(q_, J[n]) for q_, n in zip(('chest',) + joints, joints)}
        P0 = point('chest', J['chest'])
        down_ = P0[:, 2] - (CHIN - deep)
        reach = np.maximum(1.22 * L[-1], np.hypot(down_, .085))
        ahead = np.sqrt(reach ** 2 - down_ ** 2)
        go_ = np.stack([np.sin(yaw * .7) * ahead, -np.cos(yaw * .7) * ahead, -down_], 1)
        r0 = J['head'] - J['chest']
        bend = np.arctan2(r0[2], -r0[1]) + np.arctan2(down_, ahead)
        mid_ = _rz(.8 * yaw) @ _rx(.92 * bend)
        aim_ = dict(neck_base=_mix(Rt['chest'], mid_, .5), neck_mid=mid_, head=lay)
        for q_, n, u in zip(('chest',) + joints, joints, L[1:] / L[-1]):
            place = P0 + go_ * u + np.array([0, 0, .014]) * 4 * u * (1 - u)
            Rt[n] = _mix(Rt[n], aim_[n], W)
            at_ = at0[n] * (1 - wc[:, None]) + place * wc[:, None]
            shift[n] = at_ - point(q_, J[n])
            put(n, Rt[n], at_)
    for again in (0, 1):
        # a dog that sits or lies: its body rests ON the ground
        body_()
        low = np.min([(np.einsum('fj,kj->fk', D[n][:, 2, :3], own[n]) + D[n][:, 2, 3:]).min(1) for n in own
                if n != 'neck_base' or 'chin' not in life], 0)
        need = np.clip(.008 - .013 * down - low, 0, .25)
        if again or need.max() < .001:
            break
        k = 9
        e = np.pad(need, k, 'edge')
        top = np.array([e[i:i + k].max() for i in range(len(need) + k + 1)])
        w = np.hanning(k + 2)[1:-1]
        C[:, 2] += np.convolve(top, w / w.sum(), 'valid')[1:len(need) + 1]
    d.lifted = need
    if settle:  # a nose that sniffs or a dog that bows: the recorded one touched the floor, ours must not go into it
        dip = np.clip(.004 - (np.einsum('fj,kj->fk', D['head'][:, 2, :3], _head(d)) + D['head'][:, 2, 3:]).min(1), 0,
            .08)
        if dip.max() > .001:
            e = np.pad(dip, 3, 'edge')
            dip = _smooth(np.max([e[k:k + F] for k in range(7)], 0), 5)
            for n, k in (('neck_base', .25), ('neck_mid', .35), ('head', .40)):
                shift[n] = shift.get(n, 0) + np.stack([np.zeros(F), np.zeros(F), k * dip], 1)
            body_()
    # legs: the paws first (they belong to the ground), then every leg is solved. under: 0 = the paws go where they
    # went under the recorded dog, 1 = under OUR shoulders and hips. Our back is shorter: that matters when the dog
    # sits or lies
    m.ours = {}
    for k, sign, mine, his in (('F', -1, point('chest', (J['L_shoulder'] + J['R_shoulder']) / 2)[:, 1:2],
            ('LeftArm', 'RightArm')), ('H', 1, point('pelvis', hipc)[:, 1:2], ('LeftUpLeg', 'RightUpLeg'))):
        g = m.P[:, [i[n] for n in his]].mean(1)[:, 1]
        m.ours[k] = under * _smooth(mine, 5)[:, 0] + (1 - under) * (sign * mid + step * (g - np.median(g)))
    paws, short = plant(m, world, mid, J, K), {}
    for leg, (mine, his) in LEGS.items():
        mine, his = mine.split(), [i[n] for n in his.split()]
        base = 'chest' if leg[1] == 'F' else 'pelvis'
        rest = np.array([J[n] for n in mine])
        l = np.hypot(*np.diff(rest, axis=0)[:, 1:].T)
        xc = rest[-1, 0] - rest[0, 0]
        B = point(base, J[mine[0]])
        G = np.einsum('fji,fj->fi', world[0], paws[leg]['at'] - world[1])
        v = G - B
        if leg[1] == 'F':
            far = np.linalg.norm(v, axis=1)
            g = _smooth(np.clip(far - .975 * l.sum(), 0, GLIDE), 3)
            B = B + v / far[:, None] * g[:, None]
            v = G - B
            d.glide = g
        # still too far away: the heel comes off the ground and the paw rolls over the toes, as in life
        tip = np.array([0, -6.4 * K, -rest[-1, 2]])
        over = np.linalg.norm(v, axis=1) - .992 * l.sum()
        roll = np.arcsin(np.clip(_smooth(np.clip(over, 0, None), 3) / .036, 0, .85))
        roll = np.where(paws[leg]['swing'] > .02, 0, roll)
        G = G + tip - np.einsum('fij,j->fi', _rx(roll), tip)
        v = G - B
        paws[leg]['toe'] = np.maximum(paws[leg]['toe'], roll)
        a0 = _angles(rest[None])[0]
        s0 = _angles(ref.P[:1, his])[0]
        s = np.unwrap(_angles(m.P[:, his]), axis=0)
        s = s - 2 * np.pi * np.round((s[:1] - s0) / 2 / np.pi)
        want = a0 + (s - s0)
        tip = np.array([0, -6.4 * K, -rest[-1, 2]])
        off, high = np.cumsum(np.diff(rest[:, 0]))[:-1], np.array([LEAST[q.split('_')[1]] for q in mine[1:-1]])
        for again in (0, 1, 2):
            rad = np.sqrt(np.maximum(v[:, 0] ** 2 + v[:, 2] ** 2 - xc ** 2, 1e-6))
            side = np.arctan2(v[:, 0], -v[:, 2]) - np.arctan2(xc, rad)
            goal = np.stack([-v[:, 1], -rad], 1)
            th, over = _solve(l, want, goal, (2.6, 1, 1, 1.3) if leg[1] == 'F' else (1, 1, 1.2),
                least=(high - B[:, 2:3] - np.sin(side)[:, None] * off) / np.maximum(np.cos(side), .3)[:,
                    None] if lies.max() > 0 else None)
            tilt = _ry(-side)
            swing, toe = paws[leg]['swing'], np.nan_to_num(paws[leg]['toe'])
            paw = _rz(paws[leg]['yaw']) @ tilt @ _mix(_rx(toe), _rx(-(th[:, -1] - a0[-1]) - .45),
                swing[:, None, None])
            # toes that hang while the paw is still low would dip into the ground: then the paw is carried a little
            # higher
            dip = paws[leg]['over'] + G[:,
                2] - (world[1][:, 2] * 0) - (paws[leg]['at'][:, 2] + 0) + np.einsum('fij,j->fi', paw, tip)[:,
                2] - .001
            if again == 2 or dip[swing > 0].size == 0 or dip[swing > 0].min() > -.0005:
                break
            G = G + np.array([0, 0, 1.]) * (_smooth(np.where(swing > 0, np.clip(-dip, 0, .03), 0),
                    3) * (swing > 0))[:, None]
            v = G - B
        short[leg] = over
        at = B
        for q, n in enumerate(mine[:-1]):
            R = tilt @ _rx(-(th[:, q] - a0[q]))
            put(n, R, at)
            at = point(n, J[mine[q + 1]])
        put(mine[-1], paw, at)
    d.short = short
    d.paws = paws
    # tail: curled as a Shiba carries it, swinging with the recorded tail; face and breath from the model's own
    # standing
    B, n0 = _own(d, face), len(_own(d, face)['head'])
    tl = m.P[:, i['Tail1']] - m.P[:, i['Tail']]
    sway = np.arctan2(tl[:, 0], np.abs(tl[:, 1]) + .04)
    sway = _smooth(np.clip(sway - np.median(sway), -.6, .6), 7) * tail
    wg = [np.interp(np.arange(F) - .45 * q, np.arange(F), life['wag']) * (0, .60, .35, .20, .12, .08, .05,
            .04)[q] for q in range(8)] if 'wag' in life else np.zeros((8, 1))
    lift = np.arctan2(tl[:, 2], np.hypot(tl[:, 0], tl[:, 1]))
    lift = _smooth(np.clip(lift - np.median(lift), -.5, .5), 7) * tail
    k = np.arange(F) % n0
    B2 = _own(d, 'sitting')
    k2 = np.arange(F) % len(B2['head'])
    # 1 when the hips are near the ground, then the tail lies as in the model's own sitting
    sits = 1 - _ease((point('pelvis', hipc)[:, 2] - .15) / .12)
    raised = np.zeros(F)
    for again in range(9):
        above = 'pelvis'
        for q in range(1, 8):
            n = 'tail_%d' % q
            own_ = B[n][k].copy()
            own_[:, :3, :3] = _mix(_ortho(B[n][k][:, :3, :3]), _ortho(B2[n][k2][:, :3, :3]), sits[:, None, None])
            L = np.linalg.inv(d.rest[d.parent[n]]) @ d.rest[n]
            now = D[above] @ d.rest[above] @ L @ own_
            W = .26 / (1 + .35 * q)
            R = _rz(sway * W + .7 * wg[q]) @ _ry(-1.3 * wg[q]) @ _rx(-lift * W + (raised if q == 1 else 0))
            X = np.tile(np.eye(4), (F, 1, 1))
            R = hips @ R @ hips.transpose(0, 2, 1)
            X[:, :3, :3] = R
            p = now[:, :3, 3]
            X[:, :3, 3] = p - np.einsum('fij,fj->fi', R, p)
            now = X @ now
            D[n] = now @ np.linalg.inv(d.rest[n])
            above = n
        # its lowest joint, less the thickness of the tail
        z = np.min([(D['tail_%d' % q] @ d.rest['tail_%d' % q])[:, 2, 3] - (.030 if q > 2 else .018) for q in range(2,
                    8)], 0)
        if z.min() > -.004 or again == 8:
            break
        raised = _smooth(raised + np.where(z < 0, .20, 0), 9)
    WM = np.tile(np.eye(4), (F, 1, 1))
    WM[:, :3, :3], WM[:, :3, 3] = world
    free = {n: B[n][k].copy() for n in d.order if n not in D and (_under(d, n, 'head') or n == 'breathe')}
    if 'ears' in life:  # 1 = laid back and turned outwards (a Shiba that is happy), -1 = pricked forward
        for n in ('L_ear_base', 'R_ear_base', 'L_ear_tip', 'R_ear_tip'):
            e = life['ears'] * (1 if 'base' in n else .35)
            q = 1 if n[0] == 'L' else -1
            w = np.maximum(e, 0)
            X = d.rest[n][:3, :3]
            X = X / np.linalg.norm(X, axis=0)
            free[n][:, :3,
                :3] = X.T @ (_rz(.52 * q * w) @ _rx(-.44 * w + .16 * np.maximum(-e,
                        0)) @ _ry(.30 * q * w - .10 * q * np.maximum(-e, 0))) @ X @ free[n][:, :3, :3]
    if 'mouth' in life:  # 0 = shut, 1 = as the model opens it
        w = np.asarray(life['mouth'], float)[:, None, None]
        for n in free:
            if any(q in n for q in MOUTH):
                shut = np.tile(B[n][SHUT], (F, 1, 1))
                free[n][:, :3, :3] = _mix(_ortho(shut[:, :3, :3]), _ortho(free[n][:, :3, :3]), w)
                free[n][:, :3, 3] = shut[:, :3, 3] * (1 - w[:, 0]) + free[n][:, :3, 3] * w[:, 0]
    if 'eyes' in life:  # 0 = as the model looks and blinks, 1 = closed
        w = np.asarray(life['eyes'], float)[:, None, None]
        for n in free:
            if 'lid' in n:
                shut = np.tile(B[n][CLOSED], (F, 1, 1))
                free[n][:, :3, :3] = _mix(_ortho(free[n][:, :3, :3]), _ortho(shut[:, :3, :3]), w)
                free[n][:, :3, 3] = shut[:, :3, 3] * w[:, 0] + free[n][:, :3, 3] * (1 - w[:, 0])
    if 'breath' in life:
        _lungs(d, life['breath'], frames)
    return _keys(d, {n: WM @ M for n, M in D.items()}, free, frames)


def _lungs(d, mm, frames):
    """the ribs and the flank go out and in: a shape of the skin (the model's own breathing bone moves next to
    nothing). mm: how far at the widest place, one number for every picture"""
    k = d.skin.data.shape_keys
    if not k or 'breath' not in k.key_blocks:
        me = d.skin.data
        P = np.array([v.co[:] for v in me.vertices])
        N = np.array([v.normal[:] for v in me.vertices])
        g = [q.name for q in d.skin.vertex_groups]
        T = {'spine_1', 'spine_2', 'chest', 'COG', 'pelvis', 'breathe', 'central_corrective'}
        share = np.array([sum(q.weight for q in v.groups if g[q.group] in T) for v in me.vertices])
        y = P[:, 1]
        w = _ease((y + .17) / .13) * (1 - _ease((y - .03) / .13)) * np.clip(share, 0, 1) ** 1.5
        side = np.abs(N[:, 0])
        out = N * (w * (side ** .7 * 1.0 + np.maximum(-N[:, 2], 0) * .55 + np.maximum(N[:, 2], 0) * .22))[:, None]
        out /= np.linalg.norm(out, axis=1).max()
        d.skin.shape_key_add(name='Basis', from_mix=False) if not k else None
        b = d.skin.shape_key_add(name='breath', from_mix=False)
        b.slider_min, b.slider_max = -10, 30
        # value 1 = 1 mm
        b.data.foreach_set('co', (P + out * .001).ravel())
        b.value = 0
        k = d.skin.data.shape_keys
    b = k.key_blocks['breath']
    k.animation_data_clear()
    mm = np.asarray(mm, float)
    b.value = float(mm[0])
    b.keyframe_insert('value', frame=float(frames[0]))
    a = k.animation_data.action
    c = next(c for l in a.layers for s_ in l.strips for bag in s_.channelbags for c in bag.fcurves)
    c.keyframe_points.add(len(mm) - 1)
    q = np.empty(2 * len(mm))
    q[0::2], q[1::2] = np.asarray(frames, float), mm
    c.keyframe_points.foreach_set('co', q)
    c.keyframe_points.foreach_set('interpolation', np.full(len(mm), 1, np.int32))
    c.update()


def _trunk(d):
    """points of the skin that belong to the trunk, bone by bone (rest pose)"""
    if not hasattr(d, 'trunk'):
        g = [q.name for q in d.skin.vertex_groups]
        d.trunk = {}
        for v in d.skin.data.vertices:
            if v.groups:
                n = g[max(v.groups, key=lambda q: q.weight).group]
                n = {'central_corrective': 'pelvis', 'breathe': 'spine_2', 'tail_1': 'pelvis',
                    'neck_fat': 'neck_base'}.get(n, n)
                if n in ('pelvis', 'COG', 'spine_1', 'spine_2', 'chest', 'neck_base'):
                    d.trunk.setdefault(n, []).append(v.co[:])
        d.trunk = {n: np.array(v)[::2] for n, v in d.trunk.items()}
    return d.trunk


def _belly(d):
    """the underside of the breast near its middle, between the elbows (rest pose, bone by bone)"""
    if not hasattr(d, 'belly'):
        d.belly = [(n,
                q) for n, v in _trunk(d).items()
            for q in [v[(np.abs(v[:, 0]) < .05) & (v[:, 2] < .32) & (v[:, 1] > -.30) & (v[:, 1] < -.07)]] if len(q)]
    return d.belly


def _head(d):
    """points of the skin of head and lower jaw (rest pose)"""
    if not hasattr(d, 'skull'):
        g = [q.name for q in d.skin.vertex_groups]
        d.skull = np.array([v.co[:] for v in d.skin.data.vertices if v.groups
                and (lambda n: n in ('head', 'jaw',
                        'nose') or 'lip' in n)(g[max(v.groups, key=lambda q: q.weight).group])])[::2]
    return d.skull


def _under(d, n, top):
    while n:
        if n == top:
            return True
        n = d.parent[n]
    return False


def _own(d, action):
    """what every bone does on its own in one of the model's movements (against its parent), picture by picture"""
    k = 'own_' + action
    if hasattr(d, k):
        return getattr(d, k)
    act = bpy.data.actions['Shiba_' + action]
    n = int(act.frame_range[1])
    t = np.arange(n)
    bag = act.layers[0].strips[0].channelbags[0]
    ch = {}
    for c in bag.fcurves:
        b, w = c.data_path[12:].split('"].')
        ch.setdefault(b, {})[(w, c.array_index)] = np.array([c.evaluate(x) for x in t])
    out = {}
    for b in d.order:
        g = ch.get(b, {})
        q = np.stack([g.get(('rotation_quaternion', i), np.full(n, float(i == 0))) for i in range(4)], 1)
        q /= np.linalg.norm(q, axis=1, keepdims=True)
        w, x, y, z = q.T
        M = np.tile(np.eye(4), (n, 1, 1))
        M[:, :3,
            :3] = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w),
                1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w),
                1 - 2 * (x * x + y * y)], -1).reshape(n, 3, 3)
        for i in range(3):
            M[:, i, 3] = g.get(('location', i), 0)
            M[:, :3, i] *= np.asarray(g.get(('scale', i), 1.0)).reshape(-1,
                1) if np.ndim(g.get(('scale', i), 1.0)) else 1
        out[b] = M
    setattr(d, k, out)
    return out


def _quat(R):
    m = R
    t = np.stack([1 + m[:, 0, 0] + m[:, 1, 1] + m[:, 2, 2], 1 + m[:, 0, 0] - m[:, 1, 1] - m[:, 2, 2],
            1 - m[:, 0, 0] + m[:, 1, 1] - m[:, 2, 2], 1 - m[:, 0, 0] - m[:, 1, 1] + m[:, 2, 2]], 1)
    k = t.argmax(1)
    q = np.zeros((len(m), 4))
    a, b, c = m[:, 2, 1] - m[:, 1, 2], m[:, 0, 2] - m[:, 2, 0], m[:, 1, 0] - m[:, 0, 1]
    d, e, f = m[:, 1, 0] + m[:, 0, 1], m[:, 0, 2] + m[:, 2, 0], m[:, 2, 1] + m[:, 1, 2]
    for i, v in enumerate(((t[:, 0], a, b, c), (a, t[:, 1], d, e), (b, d, t[:, 2], f), (c, e, f, t[:, 3]))):
        s = k == i
        q[s] = np.stack(v, 1)[s]
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    return q


def _keys(d, D, free, frames):
    """turns of the bones in space -> keys. Bones nobody mentions follow their parent"""
    # what the last movement left behind: a neck stretched to the paws would stay stretched in the next one, because
    # only what moves gets keys
    for b in d.rig.pose.bones:
        b.location, b.rotation_quaternion, b.scale = (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)
    F = len(frames)
    pose, act = {}, bpy.data.actions.new(d.name + '_moves')
    ad = d.rig.animation_data or d.rig.animation_data_create()
    ad.action = act
    sl = act.slots.new('OBJECT', d.rig.name)
    ad.action_slot = sl
    bag = act.layers.new('Layer').strips.new(type='KEYFRAME').channelbag(sl, ensure=True)
    fr = np.asarray(frames, float)
    def curve(path, i, v):
        c = bag.fcurves.new(path, index=i)
        c.keyframe_points.add(len(v))
        a = np.empty(2 * len(v))
        a[0::2], a[1::2] = fr if len(v) == F else fr[:len(v)], v
        c.keyframe_points.foreach_set('co', a)
        c.keyframe_points.foreach_set('interpolation', np.full(len(v), 1, np.int32))
        c.update()
    for n in d.order:
        p = d.parent[n]
        L = np.linalg.inv(d.rest[p]) @ d.rest[n] if p else d.rest[n]
        up = pose[p] if p else np.tile(np.eye(4), (F, 1, 1))
        base = up @ L
        if n in D:
            pose[n] = D[n] @ d.rest[n]
            b = np.linalg.inv(base) @ pose[n]
        elif n in free:
            b = free[n]
            pose[n] = base @ b
        else:
            pose[n] = base
            continue
        q, loc = _quat(_ortho(b[:, :3, :3])), b[:, :3, 3]
        path = 'pose.bones["%s"].' % n
        [curve(path + 'rotation_quaternion', i, q[:, i]) for i in range(4)]
        if np.abs(loc).max() > 1e-6:
            [curve(path + 'location', i, loc[:, i]) for i in range(3)]
        sc = np.linalg.norm(b[:, :3, :3], axis=1)
        if n in free and np.abs(sc - 1).max() > 1e-3:
            [curve(path + 'scale', i, sc[:, i]) for i in range(3)]
    d.pose, d.frames = pose, np.asarray(frames)
    return pose


def _plant(ground=None, step=.65, apart=(0, 0, 0)):
    """paws of the recording -> paws on our ground: while a paw carries weight it does not move at all"""
    def run(m, world, mid, J, K):
        i, F, out = m.i, len(m.P), {}
        for q, (leg, (mine, his)) in enumerate(LEGS.items()):
            end, front = i[his.split()[-1]], leg[1] == 'F'
            g = m.P[:, [i['LeftArm'], i['RightArm']] if front else [i['LeftUpLeg'], i['RightUpLeg']]].mean(1)
            rest = J[mine.split()[-1]]
            p = m.P[:, end]
            lowest = m.low[:, q] if np.ndim(m.low) == 2 else m.low[q]
            local = np.zeros((F, 3))
            local[:, 0] = .72 * p[:, 0] + (0 if front else apart[2]) * (1 if leg[0] == 'L' else -1)
            local[:, 1] = m.ours[leg[1]] + (-apart[0] if front else apart[1]) + step * (p[:, 1] - g[:, 1])
            local[:, 2] = rest[2] + (FRONT if front else REAR) * np.maximum(p[:, 2] - lowest, 0)
            W = np.einsum('fij,fj->fi', world[0], local) + world[1]
            down = m.down[:, q].copy()
            for a, b in _runs(~down):  # a gap of one or two pictures is no step
                if 0 < a and b < F and b - a < 3:
                    down[a:b] = True
            for a, b in _runs(down):
                if b - a < 3 and a > 0 and b < F:
                    down[a:b] = False
            fix = np.zeros((F, 3))
            R = _runs(down)
            key = []
            for a, b in R:
                c = np.median(W[a:b], 0)
                c[2] = rest[2] + (ground(c[0], c[1]) if ground else 0)
                fix[a:b] = c - W[a:b]
                key.append((a, b))
            for (a0, b0), (a1, b1) in zip(key, key[1:]):
                t = _ease((np.arange(b0, a1) - b0 + 1) / (a1 - b0 + 1))[:, None]
                fix[b0:a1] = fix[b0 - 1] * (1 - t) + fix[a1] * t
            if key:
                fix[:key[0][0]] = fix[key[0][0]]
                fix[key[-1][1]:] = fix[key[-1][1] - 1]
            W = W + fix
            low = rest[2] + (np.array([ground(*w[:2]) for w in W]) if ground else np.zeros(F))
            W[:, 2] = np.maximum(W[:, 2], low)
            h = W[:, 2] - low
            L = 6.4 * K
            toe = np.arcsin(np.clip(h / L, 0, .93))
            sw = np.zeros(F)
            for a, b in _runs(~down):  # leaves the ground over the toes, hangs, comes down flat
                u = (np.arange(a, b) - a + 1) / (b - a + 1)
                u = u if a > 0 else .5 + u / 2
                u = u if b < F else u / 2
                sw[a:b] = _ease((u - .10) / .28) * (1 - _ease((u - .62) / .30))
                toe[a:b] = toe[a:b] * (1 - _ease((u - .25) / .3))
            yaw, psi = np.zeros(F), np.unwrap(np.arctan2(world[0][:, 1, 0], world[0][:, 0, 0]))
            # a paw on the ground does not turn with the body
            for a, b in key:
                yaw[a:b] = np.median(psi[a:b]) - psi[a:b]
            for (a0, b0), (a1, b1) in zip(key, key[1:]):
                yaw[b0:a1] = yaw[b0 - 1] * (1 - _ease((np.arange(b0, a1) - b0 + 1) / (a1 - b0 + 1))) + yaw[
                    a1] * _ease((np.arange(b0, a1) - b0 + 1) / (a1 - b0 + 1))
            out[leg] = dict(at=W, down=down, toe=toe, swing=sw, yaw=yaw, over=h + rest[2],
                steps=[(a, b) for a, b in key])
        return out
    return run


def _runs(b):
    e = np.flatnonzero(np.diff(np.r_[0, b.astype(int), 0]))
    return list(zip(e[::2], e[1::2]))


def _road(P, step=.02, r=.5):
    P = np.asarray(P, float)[:, :2]
    d = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.r_[0, np.cumsum(d)]
    t = np.arange(0, s[-1] + step, step)
    q = np.stack([np.interp(t, s, P[:, i]) for i in (0, 1)], 1)
    n = int(2 * r / step) | 1
    if len(P) > 2:
        q = _smooth(q, n)
    return q, np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]


def go(d, gait, path, frame=1, seconds=None, speed=None, phase=0.0, drop=None, ground=None, tail=1.0, head=14.0,
    before=0, life=None, fps=None):
    """trot (or walk, canter, gallop) along a path. speed: metres a second (default: the natural one for its
    size). before: pictures before `frame` that also move (run-up).
    ground: function (x, y) -> height; life: look, wag, ears, mouth, see `alive` (seconds count from the first
    picture that moves). Returns where every paw lands and when (for the sound), and how good it is"""
    fps = fps or bpy.context.scene.render.fps
    clip, a, b, v0 = GAITS[gait]
    m = _Moves(clip, a * 60, b * 60, {'walk': .63, 'trot': .5}.get(gait, .45))
    step = STEP[gait]
    natural = step * v0 / np.sqrt(FRONT)
    speed = speed or natural
    rate = 60 / fps * speed / (step * v0)
    q, l = _road(path)
    seconds = seconds or l[-1] / speed
    n = int(round(seconds * fps)) + before
    o = _long(m, n, rate, phase)
    ds = o.v / 60 * rate * step
    s = np.r_[0, np.cumsum(ds)[:-1]]
    s = s - s[before]
    x = np.stack([np.interp(s, l, q[:, i]) for i in (0, 1)], 1)
    g = np.gradient(q, axis=0)
    g /= np.linalg.norm(g, axis=1, keepdims=True)
    e0, e1 = np.minimum(s, 0), np.maximum(s - l[-1], 0)
    x = x + e0[:, None] * g[0] + e1[:, None] * g[-1]
    h = np.unwrap(np.arctan2(g[:, 1], g[:, 0]))
    psi = _smooth(np.interp(s, l, h), int(.4 * fps))
    z = np.array([ground(*p) for p in x]) if ground else np.zeros(n)
    world = (_rz(psi + np.pi / 2), np.c_[x, z])
    frames = np.arange(n) + frame - before
    _pose(d, o, _plant(ground, step, APART[gait]), drop or DROP[gait], frames, world, step=step, tail=tail, head=head,
        life=alive(n, fps, first=frame - before, **life) if life else None)
    return _report(d, o,
        dict(gait=gait, speed=round(float(ds[before:].sum() / ((n - before) / fps)), 2),
            step_rate=round(float(speed / (step * v0)), 2), end=tuple(np.round(x[-1], 2))), fps)


def play(d, clip, start=0.0, seconds=6, frame=1, at=(0, 0, 0), turn=0, drop=(.004, .010), tail=1.0, head=8.0,
    step=.65, under=.5, life=None, fps=None):
    """any recording as it is (standing, sniffing, sitting down, lying): begins at `at`, looking to `turn`. life:
    look, wag, ears, mouth, see `alive`"""
    fps = fps or bpy.context.scene.render.fps
    m = _Moves(clip, start * 60, (start + seconds) * 60 + 3, 1.2)
    n = int(round(seconds * fps))
    o = m.at(np.arange(n) * 60 / fps)
    w = (o.way - o.way[0]) * step
    r = np.radians(turn) - np.pi / 2 - o.psi[0]
    c, s = np.cos(r), np.sin(r)
    w = w @ np.array([[c, s], [-s, c]])
    world = (_rz(o.psi + r + np.pi / 2), np.c_[w[:, 0] + at[0], w[:, 1] + at[1], np.full(n, float(at[2]))])
    _pose(d, o, _plant((lambda x, y: at[2]) if at[2] else None, step), drop, np.arange(n) + frame, world, step=step,
        tail=tail, head=head, under=under, life=alive(n, fps, first=frame, **life) if life else None)
    return _report(d, o, dict(clip=clip, end=tuple(np.round(world[1][-1], 2))), fps)


# ---------------------------------------------------------------- several recordings joined to one movement
_LEG = {q: v[1].split()[1:] for q, v in LEGS.items()}


def _raw(name):
    """way and heading of a recording, lightly smoothed, once"""
    if ('raw', name) not in _Z:
        P, R, i = _bvh(name)
        hip, sh = P[:, [i['LeftUpLeg'], i['RightUpLeg']]].mean(1), P[:, [i['LeftArm'], i['RightArm']]].mean(1)
        f = (sh - hip)[:, :2]
        m = _Moves(name, 0, len(P), .5)
        _Z['raw', name] = (_smooth(((hip + sh) / 2)[:, :2], 9), _smooth(np.unwrap(np.arctan2(f[:, 1], f[:, 0])), 9),
            m.down)
    return _Z['raw', name]


def _still(name, t):
    """a recording at any moments t (its own pictures, 60 a second, also between two): places, turns, way,
    heading, which paws carry"""
    P, R, i = _bvh(name)
    w, h, down = _raw(name)
    t = np.clip(t, 0, len(P) - 1.001)
    j = t.astype(int)
    u = t - j
    return P[j] * (1 - u)[:, None, None] + P[j + 1] * u[:, None, None], _mix(R[j], R[j + 1],
        u[:, None, None, None]), w[j] * (1 - u)[:, None] + w[j + 1] * u[:,
        None], h[j] * (1 - u) + h[j + 1] * u, down[np.rint(t).astype(int)]


def _seam(A, B, half):
    """A, B: parts. The moment near the end of A and the one near the start of B at which the dog stands and moves
    most alike. Returns both (recorded pictures) and how far the joints are apart (metres, mean)"""
    if A['clip'] == B['clip'] and abs(A['b'] - B['a']) < 1e-6:
        return A['b'] * 60, B['a'] * 60, 0.0
    W = np.linspace(-half, half, 7) * 60
    out = []
    J_ = [n for n in _bvh(A['clip'])[2] if 'Tail' not in n]
    heavy = np.array([3.0 if n.endswith(('Hand_end', 'Foot_end')) else 1.0 for n in J_])
    for X, t0, s in ((A, A['b'] * 60, A['slack']), (B, B['a'] * 60, B['slack'])):
        N = len(_bvh(X['clip'])[0])
        T = np.arange(round(t0 - s * 60), round(t0 + s * 60) + 1)
        T = T[(T >= 0) & (T < N - 1)]
        T = T if len(T) else np.array([min(max(round(t0), 0), N - 2)])
        i = _bvh(X['clip'])[2]
        P, _, w, h, dn = _still(X['clip'], (T[:, None] + W[None] * X['rate']).ravel())
        P = P[:, [i[n] for n in J_]].reshape(len(T), 7, len(J_), 3)
        w, h, dn = w.reshape(len(T), 7, 2), h.reshape(len(T), 7), dn.reshape(len(T), 7, 4)
        Q = P.copy()
        Q[..., :2] -= w[:, 3][:, None, None]
        Q = np.einsum('tij,twkj->twki', _rz(-np.pi / 2 - h[:, 3]), Q)
        out.append((T, Q, dn))
    (Ta, Qa, da), (Tb, Qb, db) = out
    best = None
    for k in range(len(Ta)):
        e = Qa[k][None] - Qb
        e[..., :2] -= e[:, 3:4].mean(2, keepdims=True)[..., :2]
        far = np.linalg.norm(e, axis=3)
        c = (far * heavy).sum(2).mean(1) / heavy.sum() + .012 * (da[k][None] != db).mean((1, 2))
        j = int(c.argmin())
        best = min(best, (c[j], k, j, far[j].mean())) if best else (c[j], k, j, far[j].mean())
    return float(Ta[best[1]]), float(Tb[best[2]]), float(best[3])


def _splice(parts):
    """one new recording out of several: laid behind each other at the best moment, faded over, a paw that has to
    stand elsewhere takes a small step. Returns its name, first picture, number of pictures (60 a second of FILM
    time), what was done"""
    X = [dict(clip=next((n for n in recordings() if n == q[0]),
                None) or next(n for n in recordings() if n.startswith(q[0])), a=q[1], b=q[2], rate=1.0, blend=.30,
            slack=.30) | (q[3] if len(q) > 3 else {}) for q in parts]
    joins, T0 = [], 0.0
    for A, B in zip(X, X[1:]):
        A['b'], B['a'], far = _seam(A, B, B['blend'] / 2)
        joins.append(far)
        A['b'] /= 60
        B['a'] /= 60
    for q in X:
        q['t0'] = T0
        T0 += (q['b'] - q['a']) / q['rate']
        q['t1'] = T0
    N, pad = int(round(T0 * 60)), 60
    t = (np.arange(N + 2 * pad) - pad) / 60
    key = repr([(q['clip'], q['a'], q['b'], q['rate'], q['blend']) for q in X])
    P = R = None
    note = []
    for n, q in enumerate(X):
        rec = (q['a'] + (t - q['t0']) * q['rate']) * 60
        p, r, w, h, dn = _still(q['clip'], rec)
        inside = (rec >= 0) & (rec <= len(_bvh(q['clip'])[0]) - 1)
        if n == 0:
            P, R, D, way, head_, lowest = p, r, dn.copy(), w, h, inside.copy()
            names = _bvh(q['clip'])[2]
            continue
        k = int(round(q['t0'] * 60)) + pad
        half = max(1, int(round(q['blend'] * 30)))
        turn = head_[k] - h[k]
        M = _rz(turn)
        p = np.einsum('ij,fkj->fki', M, p - np.r_[w[k], 0]) + np.r_[way[k], 0]
        r = np.einsum('ij,fkjl->fkil', M, r)
        w = (w - w[k]) @ M[:2, :2].T + way[k]
        h = h + turn
        j_ = [names[a] for a in ('LeftUpLeg', 'RightUpLeg', 'LeftArm', 'RightArm')]
        off = np.r_[(P[k, j_] - p[k, j_]).mean(0)[:2], 0]
        p = p + off
        w = w + off[:2]
        g = _ease((np.arange(len(t)) - (k - half)) / (2 * half))
        W = np.repeat(g[:, None], P.shape[1], 1)
        lift = np.zeros((len(t), 4))
        air = np.zeros((len(t), 4), bool)
        steps = []
        for u, (leg, chain_) in enumerate(_LEG.items()):
            e = names[chain_[-1]]
            far = np.linalg.norm((p[k, e] - P[k, e])[:2])
            both = D[k - half:k + half, u].mean() > .6 and dn[k - half:k + half, u].mean() > .6
            # stands here and there: lifts the paw, sets it down at the new place; one after the other
            if both and far > .020:
                m_ = max(7, int(.24 * 60))
                c = k - half + int((2 * half - m_) * dict(LF=0, RH=.33, RF=.67,
                        LH=1)[leg]) if 2 * half > m_ else k - m_ // 2
                x = (np.arange(len(t)) - c) / m_
                W[:, [names[a] for a in chain_]] = _ease(x)[:, None]
                on = (x > 0) & (x < 1)
                lift[on, u] = min(.035, .014 + .25 * far) * np.sin(np.pi * x[on]) ** 2
                air[:, u] = on
                steps.append('%s %.0f cm' % (leg, 100 * far))
        P = P * (1 - W)[..., None] + p * W[..., None]
        R = _mix(R, r, W[..., None, None])
        way, head_ = way * (1 - g)[:, None] + w * g[:, None], head_ * (1 - g) + h * g
        for u, (leg, chain_) in enumerate(_LEG.items()):
            P[:, names[chain_[-1]], 2] += lift[:, u]
            own = W[:, names[chain_[-1]]] > .5
            D[:, u] = np.where(own, dn[:, u], D[:, u]) & ~air[:, u]
        note.append(dict(second=round(q['t0'], 2), leaves='%s %.2f' % (X[n - 1]['clip'][:12], X[n - 1]['b']),
                enters='%s %.2f' % (q['clip'][:12], q['a']), apart_cm=round(100 * joins[n - 1], 1), steps=steps))
    name = 'joined ' + key
    _Z[name] = (P, R, names)
    return name, pad, N, note, D, [dict(q) for q in X]


def alive(n, fps, look=None, wag=None, ears=None, mouth=None, hz=3.4, first=0, chin=None, eyes=None, breath=None,
    sigh=(), rate=19, turned=None):
    """what no recording has. Everything as keys (second, value), in between it glides.
    look: [(second, place or None)], place = (x, y, z) or a function (picture) -> place: neck and head turn there
    (None: as recorded). wag: [(second, 0 to 1)] the tail and with it the hips, `hz` times a second.
    ears: [(second, value)] 1 = laid back, as a Shiba greets its person, 0 = as they are, -1 = pricked. mouth:
    [(second, 0 to 1)] 0 = shut (a dog at rest)
    For a dog that lies: chin: [(second, 0 to 1)] 1 = the head lies on the paws (turned: to which side, degrees,
    else as the recorded one lay; give it when two shots show the same sleep); eyes: [(second, 0 to 1)] 1 =
    closed; breath: how far the ribs go out, mm (4 = at rest, 6 after running), or [(second, mm)]; rate: breaths a
    minute; sigh: [seconds] a deep breath in and a long one out begins there."""
    t = np.arange(n) / fps
    out = {}
    def keys(K, wide):
        x, y = zip(*K)
        return _smooth(np.interp(np.arange(-24, n + 24) / fps, x, y), int(wide * fps))[24:-24]
    if look:
        L, w, last = np.zeros((n, 3)), np.zeros(n), None
        at = lambda g, f: np.asarray(g(f + first) if callable(g) else g, float)
        G = [(s, g) for s, g in look]
        some = next(g for _, g in G if g is not None)
        cur = some
        for q, (s, g) in enumerate(G):
            a = max(0, int(round(s * fps))) if q else 0
            w[a:] = 0 if g is None else 1
            cur = g if g is not None else cur
            L[a:] = [at(cur, f) for f in range(a, n)]
        out['look'] = (_smooth(L, int(.34 * fps)), np.clip(_smooth(w, int(.42 * fps)), 0, 1))
    if wag:
        a = np.clip(keys(wag, .5), 0, 1)
        beat = 1 + .10 * np.sin(2.1 * t + .7) + .06 * np.sin(5.3 * t)
        out['wag'] = a * .70 * np.sin(2 * np.pi * np.cumsum(hz * beat * (.72 + .28 * a)) / fps) * (1
            + .16 * np.sin(3.7 * t + 1))
    if ears:
        out['ears'] = keys(ears, .22)
    if mouth:
        out['mouth'] = np.clip(keys(mouth, .3), 0, 1)
    if chin:
        out['chin'] = np.clip(keys(chin, .5), 0, 1)
    if chin and turned is not None:
        out['turned'] = float(np.radians(turned))
    if eyes:
        out['eyes'] = np.clip(keys(eyes, .12), 0, 1)
    if breath:
        a = keys(breath, .5) if np.ndim(breath) else np.full(n, float(breath))
        p = (np.cumsum(rate / 60 / fps * (1 + .10 * np.sin(1.3 * t) + .06 * np.sin(2.9 * t + 1))) + .35) % 1
        calm = np.where(p < .40, .5 - .5 * np.cos(np.pi * p / .40),
            np.where(p < .86, .5 + .5 * np.cos(np.pi * (p - .40) / .46), 0))
        b = a * calm
        for s in sigh:
            u = t - s
            w = _ease(u / .35) * (1 - _ease((u - 3.6) / .8))
            deep = np.where(u < 1.15, .5 - .5 * np.cos(np.pi * np.clip(u / 1.15, 0, 1)),
                np.where(u < 1.4, 1, (.5 + .5 * np.cos(np.pi * np.clip((u - 1.4) / 1.5, 0, 1))) * 1.22 - .22))
            b = b * (1 - w) + w * a * 2.7 * deep
        out['breath'] = _smooth(b, 3)
    return out


def chain(d, parts, at=(0, 0), turn=0, to=None, by=None, stay=1.0, face=None, frame=1, seconds=None, straight=0.0,
    step=.62, drop=(.004, .013), apart=(.010, .018, 0), ground=None, tail=1.0, head=10.0, under=.5, life=None,
    fps=None, aim=True):
    """several recordings as ONE movement: stands, runs off, stops, looks up. parts: [(recording, from, to (its
    seconds), {rate, blend, slack})]: the next one begins where the dog looks most like at the end of the last
    (searched `slack` seconds to both sides), faded over in `blend` seconds;
    rate 1.18 = as fast as a dog of our size runs (it is smaller than the recorded one), 1 = as recorded. The same
    recording twice, second after second, only changes the rate.
    at, turn: where its body is at the start and where it looks (0 = to -Y, -90 = to -X); to: where its body shall
    be at the end, or at second `by` (when it has arrived; afterwards it shifts its weight and its paws as
    recorded, times `stay`: .3 for a dog that somebody holds); face: where it looks at the end; straight: 1 takes
    out the curves the real dog ran, 0 keeps them; life: dict(look=, wag=, ears=, mouth=, hz=), see `alive`.
    Says where the joints are (seconds, how many centimetres the two postures were apart), how much the way was
    stretched (`stretch`, .8 to 1.25 looks right) and whether paws slide"""
    fps = fps or bpy.context.scene.render.fps
    name, pad, N, joins, D, X = _splice(parts)
    m = _Moves(name, pad, pad + N + 1, .5)
    m.down = D[pad:pad + len(m.P)]
    n = int(round((seconds or N / 60) * fps))
    n = min(n, int((len(m.P) - 1) * fps / 60))
    tt = np.arange(n) * 60 / fps
    o = m.at(tt)
    there = -1 if by is None else min(int(round(by * fps)), n - 1)
    there_ = -1 if by is None else min(int(round(by * 60)), len(m.P) - 1)
    dw = np.gradient(m.way, axis=0)
    vl = np.einsum('fij,fj->fi', _rz(-np.pi / 2 - m.psi)[:, :2, :2], dw)
    fast = np.linalg.norm(vl, axis=1)
    vl = np.stack([vl[:, 0] * (1 - straight),
            vl[:, 1] * (1 - straight) + straight * fast * np.tanh(3 * vl[:, 1] / np.maximum(fast, 1e-6))], 1)
    vl = vl * (1 - (1 - stay) * _ease((np.arange(len(vl)) / 60 - by - .15) / .5))[:, None] if by is not None else vl
    go_ = np.cumsum(np.linalg.norm(vl, axis=1))
    go_ = go_ / max(go_[-1], 1e-6)
    soft = _ease(go_ / .55)
    late = _ease((go_ - .62) / .38)
    own = (m.psi - m.psi[0]) * (1 - straight)
    psi0 = np.radians(turn) - np.pi / 2
    at, want = np.asarray(at, float)[:2], None if to is None else np.asarray(to, float)[:2]
    goal = want
    bend = 0.0
    k = 1.0
    start = at.copy()
    r = None
    long_ = go_[-1] > .5 and np.linalg.norm(vl[:there_].sum(0)) > .25
    lf = alive(n, fps, first=frame, **life) if life else None
    for again in range(5 if aim else 1):
        for it in range(40):
            psi = psi0 + own + bend * soft
            end_ = (np.radians(face) - np.pi / 2 - psi[-1]) if face is not None else 0
            end_ = (end_ + np.pi) % (2 * np.pi) - np.pi
            psi = psi + end_ * late
            way = np.cumsum(np.einsum('fij,fj->fi', _rz(psi + np.pi / 2)[:, :2, :2], vl), 0) * step * k
            way = way - way[0]
            if want is None or not long_:
                break
            a, b = way[there_], want - start
            bend += (np.arctan2(b[1], b[0]) - np.arctan2(a[1], a[0]) + np.pi) % (2 * np.pi) - np.pi
            k *= np.linalg.norm(b) / max(np.linalg.norm(a), 1e-6)
        q = np.stack([np.interp(tt, np.arange(len(way)), way[:, c]) for c in (0, 1)], 1) + start
        ps = np.interp(tt, np.arange(len(psi)), psi)
        z = np.array([ground(*p) for p in q]) if ground else np.zeros(n)
        world = (_rz(ps + np.pi / 2), np.c_[q, z])
        _pose(d, o, _plant(ground, step * k, apart), drop, np.arange(n) + frame, world, step=step * k, tail=tail,
            head=head, under=under, life=lf)
        b = lambda f: (d.pose['pelvis'][f][:2, 3] + d.pose['chest'][f][:2, 3]) / 2
        e0, e1 = at - b(0), (goal - b(there)) if want is not None else np.zeros(2)
        r = (np.linalg.norm(e0), np.linalg.norm(e1))
        if max(r) < .005:
            break
        start = start + e0
        want = want + e1 if want is not None else None
    d.way = world
    out = _report(d, o,
        dict(joins=joins, seconds=round(n / fps, 2), stretch=round(float(k), 2), bend=round(float(np.degrees(bend))),
            start=tuple(np.round(b(0), 3)), end=tuple(np.round(b(there), 3)),
            parts=[(q['clip'][:14], round(q['a'], 2), round(q['b'], 2)) for q in X]), fps)
    return out


def _report(d, o, out, fps):
    """how far planted paws slide (mm), how far a leg is too short (mm), when each paw lands"""
    slip, miss, land = 0, 0, {}
    for leg, (mine, _) in LEGS.items():
        n = mine.split()[-1]
        p = d.paws[leg]
        r = d.rest[n][:3, 3]
        # the tip of the toes: what touches the ground last
        q = np.linalg.inv(d.rest[n]) @ np.array([r[0], r[1] - 6.4 * d.K, 0, 1])
        e = np.einsum('fij,j->fi', d.pose[n], q)[:, :3]
        for a, b in p['steps']:
            if b - a > 2:
                slip = max(slip, np.linalg.norm(e[a:b] - np.median(e[a:b], 0), axis=1).max())
        miss = max(miss, float(d.short[leg].max()))
        land[leg] = [(round(float(d.frames[a]), 1),
                tuple(np.round(p['at'][a, :2], 3))) for a, b in p['steps'] if a > 0]
    out.update(slides_mm=round(slip * 1000, 1), leg_too_short_mm=round(miss * 1000, 1), lands=land)
    return out


def act(d, action, at=(0, 0, 0), turn=0, frame=1, last=None, start=0, mouth=None):
    """one of the model's own movements, repeated: standing, sitting (12 s each, looks about, pants), shake (gives
    paw), rollover, play_dead. last: last picture (then collar and leash know where the neck is); start: picture
    of the movement to begin with; mouth='closed': it stays shut (from near the small open mouth of the model
    shows a comb of teeth)"""
    a = bpy.data.actions['Shiba_' + action]
    if mouth == 'closed':
        a = a.copy()
        a.name = '%s_%s_closed' % (d.name, action)
        bag = a.layers[0].strips[0].channelbags[0]
        shut = SHUT
        for c in bag.fcurves:
            if any(k in c.data_path.split('"')[1] for k in MOUTH):
                v = c.evaluate(shut)
                [setattr(k, 'co_ui', (k.co[0], v)) for k in c.keyframe_points]
                c.update()
    ad = d.rig.animation_data or d.rig.animation_data_create()
    ad.action = None
    [ad.nla_tracks.remove(t) for t in list(ad.nla_tracks)]
    t = ad.nla_tracks.new()
    s = t.strips.new(action, int(frame) - int(start), a)
    s.action_slot = a.slots[0]
    s.repeat = 20
    d.rig.location = at
    d.rig.rotation_euler = (0, 0, np.radians(turn))
    if last:
        d.frames = np.arange(int(frame), int(last) + 1)
        d.pose = _seen(d, d.frames)
    return a.frame_range[1]


SOLID = ('pelvis', 'spine_1', 'spine_2', 'chest', 'neck_base', 'neck_mid',
    'head') + tuple('tail_%d' % i for i in range(1, 8)) + tuple(s + b for s in 'LR' for b in ('_hip', '_knee',
        '_shoulder', '_elbow'))


def _seen(d, frames, bones=SOLID):
    """where the bones are in these pictures, read from Blender"""
    sc = bpy.context.scene
    now = sc.frame_current
    keep = [(o, o.hide_viewport) for o in d.collection.objects if o is not d.rig]
    [setattr(o, 'hide_viewport', True) for o, _ in keep]
    out = {b: [] for b in bones}
    for f in frames:
        sc.frame_set(int(f))
        [out[b].append(np.array(d.rig.pose.bones[b].matrix)) for b in bones]
    [setattr(o, 'hide_viewport', v) for o, v in keep]
    sc.frame_set(now)
    return {b: np.array(v) for b, v in out.items()}


# ---------------------------------------------------------------- collar and leash
def _cloth(name, colour, rough=.75, width=.020):
    """woven strap: fine diagonal threads, a stitched line along both edges, a little worn. uv in metres: along,
    across (middle = 0)"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    T = m.node_tree
    N, L = T.nodes, T.links
    p = N['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    p.inputs['Sheen Weight'].default_value = .25 if max(colour) > .1 else 0
    p.inputs['Specular IOR Level'].default_value = .3
    uv = N.new('ShaderNodeUVMap')
    s = N.new('ShaderNodeSeparateXYZ')
    L.new(uv.outputs[0], s.inputs[0])
    def ma(op, a, b=None, c=None):
        x = N.new('ShaderNodeMath')
        x.operation = op
        for i, v in enumerate((a, b, c)):
            if v is not None:
                L.new(v, x.inputs[i]) if hasattr(v, 'links') else setattr(x.inputs[i], 'default_value', v)
        return x.outputs[0]
    thread = ma('SINE',
        ma('MULTIPLY', ma('ADD', s.outputs[0], ma('MULTIPLY', ma('ABSOLUTE', s.outputs[1]), 1.6)), 5200))
    line = ma('MULTIPLY',
        ma('LESS_THAN', ma('ABSOLUTE', ma('SUBTRACT', ma('ABSOLUTE', s.outputs[1]), width * .37)), .00035),
        ma('LESS_THAN', ma('FRACT', ma('MULTIPLY', s.outputs[0], 260)), .62))
    no = N.new('ShaderNodeTexNoise')
    no.inputs['Scale'].default_value = 70
    no.inputs['Detail'].default_value = 4
    L.new(uv.outputs[0], no.inputs['Vector'])
    v = ma('ADD', ma('MULTIPLY', thread, .10), ma('ADD', ma('MULTIPLY', no.outputs[0], .7), .62))
    d = N.new('ShaderNodeVectorMath')
    d.operation = 'SCALE'
    d.inputs[0].default_value = colour
    L.new(v, d.inputs['Scale'])
    x = N.new('ShaderNodeMix')
    x.data_type = 'RGBA'
    L.new(line, x.inputs[0])
    L.new(d.outputs[0], x.inputs[6])
    x.inputs[7].default_value = tuple(min(.8, c * 1.5 + .16) for c in colour) + (1,)
    L.new(x.outputs[2], p.inputs['Base Color'])
    b = N.new('ShaderNodeBump')
    b.inputs['Distance'].default_value = .00025
    b.inputs['Strength'].default_value = .8
    L.new(thread, b.inputs['Height'])
    L.new(b.outputs[0], p.inputs['Normal'])
    return m


def _metal(name='Steel'):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (.55, .54, .52, 1)
    p.inputs['Metallic'].default_value = 1
    p.inputs['Roughness'].default_value = .28
    return m


def collar(d, colour=(.21, .018, .020), width=.020, tag=True, where=.75, name=None):
    """a woven collar with ring and round tag; the fur under it is pressed down. where: 0 = at the shoulders, 1 =
    right behind the head. name: engraved on the tag (left out: the dog's own, '' = none). d.ring(i) = where the
    leash is hooked in, picture i of the movement"""
    from mathutils.kdtree import KDTree
    name = d.name.upper() if name is None else name
    J = lambda n: d.rest[n][:3, 3]
    me = d.skin.data
    P = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', P)
    P = P.reshape(-1, 3).astype(float)
    a = fur.unit(J('head') - J('neck_base'))
    c = J('neck_base') + (J('head') - J('neck_base')) * where
    right = np.array([1., 0, 0])
    up = np.cross(a, right)
    up = up if up[2] > 0 else -up
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get('vertices', e)
    e = e.reshape(-1, 2)
    h = (P - c) @ a
    k = (h[e[:, 0]] * h[e[:, 1]] < 0) & (np.linalg.norm(P[e[:, 0]] - c, axis=1) < .17)
    w = h[e[k, 0]] / (h[e[k, 0]] - h[e[k, 1]])
    Q = P[e[k, 0]] * (1 - w)[:, None] + P[e[k, 1]] * w[:, None]
    c = c + up * ((Q - c) @ up).max() * .5 + up * ((Q - c) @ up).min() * .5
    Q = Q - c
    ang = np.arctan2(Q @ up, Q @ right)
    r = np.hypot(Q @ up, Q @ right)
    n = 96
    th = np.linspace(-np.pi, np.pi, n, endpoint=False)
    R = np.array([np.percentile(r[np.abs((ang - x + np.pi) % (2 * np.pi) - np.pi) < .30], 80) for x in th])
    R = np.real(np.fft.ifft(np.fft.fft(R) * (np.abs(np.fft.fftfreq(n) * n) < 6))) + .0015
    ring = lambda x, out=0.0, along=0.0: c + (np.interp(x, np.r_[th, np.pi],
            np.r_[R, R[0]]) + out) * (np.cos(x) * right + np.sin(x) * up) + along * a
    prof = [(-.5, .0), (-.46, .0011), (0, .0014), (.46, .0011), (.5, .0), (.46, -.0011), (0, -.0011), (-.46, -.0011)]
    V = [ring(x, o, q * width) for x in th for q, o in prof]
    m = len(prof)
    F = [((i * m + j), (i * m + (j + 1) % m), (((i + 1) % n) * m + (j + 1) % m),
            (((i + 1) % n) * m + j)) for i in range(n) for j in range(m)]
    g = bpy.data.meshes.new(d.name + '_collar')
    g.from_pydata([list(v) for v in V], [], F)
    u = g.uv_layers.new(name='UVMap')
    [setattr(u.data[l], 'uv',
            (((g.loops[l].vertex_index // m) or (n if l // 4 // m == n - 1 else 0)) / n * .42,
                prof[g.loops[l].vertex_index % m][0] * width)) for l in range(len(g.loops))]
    top, low = np.pi / 2, -np.pi / 2
    extra = []
    def loop(at, x, y, ra, rb, thick=.0011, sides=8, k=28):
        s = np.arange(k) / k * 2 * np.pi
        z = np.cross(x, y)
        b = []
        for q in s:
            o = at + x * ra * np.cos(q) + y * rb * np.sin(q)
            t_ = fur.unit(-x * ra * np.sin(q) + y * rb * np.cos(q))
            s1 = np.cross(t_, z)
            b += [o + thick * (np.cos(v) * s1 + np.sin(v) * z) for v in np.arange(sides) / sides * 2 * np.pi]
        return b, [(i * sides + j, i * sides + (j + 1) % sides, ((i + 1) % k) * sides + (j + 1) % sides,
                ((i + 1) % k) * sides + j) for i in range(k) for j in range(sides)]
    extra.append(loop(ring(top, .008), up, right, .0085, .0100))
    tg = ring(low, .006)
    if tag:
        extra.append(loop(tg, -up, a, .0065, .0050, .0008))
        o = tg - up * .0195
        k = 40
        s = np.arange(k) / k * 2 * np.pi
        b = [o + a * .0008 * z + .0125 * (np.cos(q) * up + np.sin(q) * right) for z in (-1, 1) for q in s]
        extra.append((b,
                [tuple(range(k))[::-1],
                    tuple(range(k, 2 * k))] + [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]))
        extra.append(loop(o + a * .0008, up, right, .0119, .0119, .0006, 6, 40))
    if tag and name:  # the name, engraved: flat dark letters just above the metal
        f = bpy.data.curves.new('Name', 'FONT')
        f.body = name
        f.size = .0062
        f.align_x, f.align_y = 'CENTER', 'CENTER'
        q = bpy.data.objects.new('Name', f)
        bpy.context.scene.collection.objects.link(q)
        bpy.context.view_layer.update()
        w_ = bpy.data.meshes.new_from_object(q.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(q)
        wide = max(1e-6, max(v.co.x for v in w_.vertices) - min(v.co.x for v in w_.vertices))
        s_ = min(1, .0195 / wide)
        for v in w_.vertices:
            v.co = Vector(o + a * .00100 - right * (v.co.x * s_) + up * (v.co.y * s_ * 1.1))
        w_.name = d.name + '_name'
        mt = bpy.data.materials.new('Engraved')
        mt.use_nodes = True
        mt.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.03, .03, .03, 1)
        mt.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .7
        letters = [(w_, mt)]
    else:
        letters = []
    objs = [(g, _cloth(d.name + '_collar', colour, width=width))] + letters
    bv, bf = [], []
    for b, f in extra:
        f = [tuple(q + len(bv) for q in x) for x in f]
        bv += [list(v) for v in b]
        bf += f
    g2 = bpy.data.meshes.new(d.name + '_ring')
    g2.from_pydata(bv, [], bf)
    objs.append((g2, _metal()))
    d.collar = []
    for q, mt in objs:
        q.materials.append(mt)
        q.polygons.foreach_set('use_smooth',
            np.array([len(f.vertices) < 5 and (q is g or f.index < 2 * 28 * 8 or f.index >= 2 * 28 * 8 + 42)
                    for f in q.polygons]))
        o = bpy.data.objects.new(q.name, q)
        d.collection.objects.link(o)
        o.parent = d.rig
        for b in ('neck_base', 'neck_mid'):
            o.vertex_groups.new(name=b).add(range(len(q.vertices)), .5, 'REPLACE')
        x = o.modifiers.new('Skeleton', 'ARMATURE')
        x.object = d.rig
        d.collar.append(o)
    hook = np.r_[ring(top, .015), 1]
    d.hook_rest = hook
    d.ring = lambda i: (
        np.array(d.rig.matrix_world) @ (sum(d.pose[b][i] @ np.linalg.inv(d.rest[b]) for b in ('neck_base',
                    'neck_mid')) / 2) @ hook)[:3]
    # the fur: hairs under the band lie flat, those in front of it end there
    for o in d.coats:
        cu = o.data
        K_ = len(cu.points) // len(cu.curves)
        X = np.empty(len(cu.points) * 3, np.float32)
        cu.attributes['position'].data.foreach_get('vector', X)
        X = X.reshape(-1, K_, 3)
        r0 = X[:, 0] - c
        al = r0 @ a
        rad = np.linalg.norm(r0 - al[:, None] * a, axis=1)
        near = rad < .15
        ln = np.linalg.norm(X[:, -1] - X[:, 0], axis=1)
        hw = width / 2
        under = near & (np.abs(al) < hw + .001)
        front = near & (al >= hw + .001) & (al < hw + .05)
        k = np.ones(len(X))
        k[under] = .10
        k[near & (al < -hw) & (al > -hw - .004)] = .5
        g_ = np.random.default_rng(3).random(len(X))
        turn = np.arctan2(r0 @ up, r0 @ right)
        over = .004 + .010 * g_ + .016 * np.clip(np.sin(3 * turn + 1.1) * np.sin(5 * turn + .4) + .25, 0, 1) * g_
        k[front] = np.clip((al[front] - hw + over[front]) / np.maximum(ln[front] * .9, 1e-4), .30, 1)
        X = X[:, :1] + (X - X[:, :1]) * k[:, None, None]
        # what grows in front of the band falls over its edge
        q = X[front] - c
        aq = q @ a
        rq = q - aq[..., None] * a
        dist = np.linalg.norm(rq, axis=2)
        an = np.arctan2(rq @ up, rq @ right)
        out = np.interp(an, np.r_[th, np.pi], np.r_[R, R[0]]) + .0022 + .0030 * g_[front][:, None]
        w = _ease((hw + .022 - aq) / .020)
        w[:, 0] = 0
        X[front] = c + aq[..., None] * a + rq / np.maximum(dist, 1e-6)[..., None] * np.maximum(dist,
            dist * (1 - w) + out * w)[..., None]
        cu.attributes['position'].data.foreach_set('vector', X.astype(np.float32).ravel())
        cu.update_tag()
    return d.collar


def _solid(d):
    """the dog as a handful of round rods, for things that must not go through it: ends A, B (pictures x rods x 3,
    in the scene) and radius, coat included"""
    P = np.array([v.co[:] for v in d.skin.data.vertices])
    g = [q.name for q in d.skin.vertex_groups]
    top = np.array([g[max(v.groups, key=lambda q: q.weight).group] if v.groups else '' for v in d.skin.data.vertices])
    J = lambda n: d.rest[n][:3, 3]
    body = np.isin(top,
        ('pelvis', 'COG', 'spine_1', 'spine_2', 'chest', 'neck_base', 'L_hip', 'R_hip', 'L_clavicle', 'R_clavicle',
            'breathe', 'central_corrective'))
    C = []
    for n, y in (('pelvis', (J('L_hip')[1] + J('pelvis')[1]) / 2), ('spine_1', J('spine_1')[1]),
        ('spine_2', J('spine_2')[1]), ('chest', J('chest')[1])):
        q = P[body & (np.abs(P[:, 1] - y) < .025)]
        up = q[q[:, 2] > np.median(q[:, 2])]
        r = np.percentile(np.abs(up[:, 0]), 96)
        C.append((n, np.array([0, y, q[:, 2].max() - r]), r + .012))
    rods = [(C[i], C[i + 1]) for i in range(3)]
    nk = P[np.isin(top, ('neck_base', 'neck_mid', 'neck_fat'))]
    r = .060
    a, b = (('neck_base', J('neck_base') + [0, 0, -.050], r + .010), ('head', J('head') + [0, 0, -.045], r + .010))
    rods += [(C[3], a), (a, b)]
    rods += [(('tail_%d' % i, J('tail_%d' % i), .040),
            ('tail_%d' % (i + 1), J('tail_%d' % (i + 1)), .040)) for i in range(1, 7)]
    for s in 'LR':
        rods += [((s + '_hip', J(s + '_hip'), .062), (s + '_knee', J(s + '_knee'), .062)),
            ((s + '_shoulder', J(s + '_shoulder'), .046), (s + '_elbow', J(s + '_elbow'), .046))]
    M = np.array(d.rig.matrix_world)
    at = lambda n, p: ((M @ (d.pose[n] @ np.linalg.inv(d.rest[n]))) @ np.r_[p, 1])[:, :3]
    return np.stack([at(a[0], a[1]) for a, b in rods], 1), np.stack([at(b[0], b[1]) for a, b in rods],
        1), np.array([max(a[2], b[2]) for a, b in rods])


def _pc2(file, V, first):
    import struct
    with open(file, 'wb') as f:
        f.write(struct.pack('<12siiffi', b'POINTCACHE2\0', 1, V.shape[1], float(first), 1.0, len(V)))
        f.write(V.astype('<f4').tobytes())


def leash(d, hand, file, colour=(.013, .013, .015), length=None, width=.015, loop=.17, side=(0, 1, 0), seed=1):
    """a strap from the hand to the collar that hangs and swings by its own weight. hand: function (picture) -> x,
    y, z; file: where the movement is kept (.pc2, beside the film)"""
    fr = d.frames
    F = len(fr)
    fps = bpy.context.scene.render.fps
    A, B = np.array([hand(int(f)) for f in fr], float), np.array([d.ring(i) for i in range(F)])
    far = np.linalg.norm(A - B, axis=1).max()
    length = length or 1.22 * far
    n = 44
    seg = length / (n - 1)
    x = A[0] + (B[0] - A[0]) * np.linspace(0, 1, n)[:, None]
    x[:, 2] -= .35 * length * np.sin(np.pi * np.linspace(0, 1, n)) ** 1
    old = x.copy()
    sub = 24
    dt = 1 / fps / sub
    out = np.zeros((F, n, 3))
    g = np.array([0, 0, -9.81])
    RA, RB, rr = _solid(d)
    free = np.ones(n, bool)
    free[[0, -1, -2, -3]] = False
    for f in range(-fps, F):  # one second to come to rest, then the film
        u0, u1 = max(f - 1, 0), max(f, 0)
        a0, a1, b0, b1 = (A[max(f - 1, 0)], A[max(f, 0)], B[max(f - 1, 0)], B[max(f, 0)])
        for q in range(sub):
            w = (q + 1) / sub
            v = (x - old) * (1 - 2.6 * dt)
            old = x.copy()
            x = x + v + g * dt * dt
            x[:, 2] = np.maximum(x[:, 2], .006)
            Aw, Bw = RA[u0] + (RA[u1] - RA[u0]) * w, RB[u0] + (RB[u1] - RB[u0]) * w
            ab = Bw - Aw
            l2 = np.maximum((ab ** 2).sum(1), 1e-9)
            for it in range(14):
                if it % 4 == 2 or it == 13:  # not through the dog: over its back or beside it
                    s_ = np.clip(((x[:, None] - Aw) * ab).sum(2) / l2, 0, 1)
                    e = x[:, None] - (Aw + s_[..., None] * ab)
                    far_ = np.linalg.norm(e, axis=2)
                    deep = rr - far_
                    k = deep.argmax(1)
                    i_ = np.arange(n)
                    m_ = (deep[i_, k] > 0) & free
                    x[m_] += e[i_, k][m_] / np.maximum(far_[i_, k][m_], 1e-6)[:, None] * deep[i_, k][m_][:, None]
                x[0], x[-1] = a0 + (a1 - a0) * w, b0 + (b1 - b0) * w
                for s in (0, 1):  # every second link, then the others: stays stable without a loop over all
                    p, r = x[s:-1:2], x[s + 1::2]
                    m = min(len(p), len(r))
                    e = r[:m] - p[:m]
                    l = np.linalg.norm(e, axis=1, keepdims=True)
                    c = e * (1 - seg / l) / 2
                    p[:m] += c
                    r[:m] -= c
                # a strap does not fold like a thread
                b = x[2:] - x[:-2]
                l = np.linalg.norm(b, axis=1, keepdims=True)
                c = b * np.minimum(l - 1.62 * seg, 0) / l * .10
                x[2:] -= c
                x[:-2] += c
        x[0], x[-1] = a1, b1
        if f >= 0:
            out[f] = x
    # the handle hangs from the hand
    k = 15
    s = np.linspace(0, 1, k)
    L2 = np.stack(
        [
            np.stack([A + np.array(side) * (.028 * np.sin(2 * np.pi * v))
                    + np.array([0, 0, -loop / 2]) * (1 - np.cos(2 * np.pi * v)) / 1.0 for v in s], 1)], 0)[0]
    def strip(C, W):
        t = np.gradient(C, axis=1)
        t = fur.unit(t)
        w = np.cross(t, np.array([0, 0, 1.]))
        w = np.where(np.linalg.norm(w, axis=2, keepdims=True) < .15, np.array(side, float), w)
        w = fur.unit(w)
        w = np.where((w * np.array(side)).sum(2, keepdims=True) < 0, -w, w)
        w = fur.unit(_smooth(np.swapaxes(w, 0, 1), 5).swapaxes(0, 1))
        nn = np.cross(t, w)
        h = W / 2
        z = .0009
        return np.stack([C - w * h - nn * z, C + w * h - nn * z, C + w * h + nn * z, C - w * h + nn * z], 2)
    S1, S2 = strip(out, width), strip(L2, width)
    V = np.concatenate([S1.reshape(F, -1, 3), S2.reshape(F, -1, 3)], 1)
    fc = []
    for base, m in ((0, n), (4 * n, k)):
        fc += [(base + i * 4 + j, base + i * 4 + (j + 1) % 4, base + (i + 1) * 4 + (j + 1) % 4,
                base + (i + 1) * 4 + j) for i in range(m - 1) for j in range(4)] + [(base + 3, base + 2, base + 1,
                base), tuple(base + (m - 1) * 4 + j for j in range(4))]
    me = bpy.data.meshes.new(d.name + '_leash')
    me.from_pydata([list(v) for v in V[0]], [], fc)
    u = me.uv_layers.new(name='UVMap')
    [setattr(u.data[l], 'uv',
            ((me.loops[l].vertex_index // 4) * seg, ((me.loops[l].vertex_index % 4 in (1, 2)) - .5) * width))
        for l in range(len(me.loops))]
    me.materials.append(_cloth(d.name + '_leash', colour, width=width))
    o = bpy.data.objects.new(d.name + '_leash', me)
    bpy.context.scene.collection.objects.link(o)
    _pc2(file, V, fr[0])
    mc = o.modifiers.new('Hangs', 'MESH_CACHE')
    mc.cache_format = 'PC2'
    mc.filepath = file
    mc.frame_start = float(fr[0])
    d.leash = o
    d.leash_way = out
    d.leash_length = length
    b = o.modifiers.new('Round', 'BEVEL')
    b.width = .0005
    b.segments = 1
    return o
