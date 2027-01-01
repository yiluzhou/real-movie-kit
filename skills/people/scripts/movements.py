"""Makes movements that no library has (open this gate, sit on that chair, drink) from key poses, with NVIDIA's Kimodo.

Several versions of each, measured, ranked and drawn on one page. LOOK at the page, then take the best.

    python kit.py run movements OUT_FOLDER open_gate sit_down take_cup [--samples 8] [--seed 0] [--steps 50]
                                        [--size .94] [--table .72] [--cpu]
        writes SCENE_00.bvh ..., SCENE.jpg (every version as a row of stick figures, the best on top) and SCENE.json
    python kit.py run movements list    the scenes: those of keyposes.py and the ones below

In Blender:  m = moves.made(p, "OUT_FOLDER/open_gate_03.bvh", at=(x, y, 0), turn=180); then moves.grip for the handle.

WITHOUT WORDS IT ONLY KNOWS WHAT YOU SHOW. Give the pose at the event AND an upright one about a second before and
after, otherwise the whole way is walked in the bent pose. A hand on a moving thing needs a point about every .3 s.
Stand near: an arm reaches .55 m from the shoulder to the WRIST, the palm is 8 cm further.

A new scene is a function that returns (seconds, constraints, targets): copy one below. Axes: metres, y up, the person
starts at 0,0 and looks along +z, x = to their LEFT. targets: [(second, "Right" or "Left", (x, y, z))] = where the hand
must be, for the measuring.

--size K     how large the person is: moves.size_of(p) * .98. A chair is not smaller for a small person, so the heights
             of the furniture are divided by it. Off by 3 percent: 1.5 cm at the seat, nobody sees it
--table H    height of the table top for talk_at_table and listen_at_table

The measures (all smaller = better): hand = largest distance of the hand from its targets, cm; path = distance from the
way points, cm; slide = how fast a foot that stands still moves, cm/s; float = longest time without a foot on the floor,
s; jerk = hardest jolt of hips and hands, m/s2; still = share of the time in which nothing moves although it should.
Many versions that float mean the pose is wrong: hips, knees and soles must fit together to the centimetre.

Time for one version of 6 s: 2 to 5 s on an RTX 3090 (below 3 GB), 1 minute on the processor with --steps 50.
"""

# kit: runs=kimodo needs=kimodo,kimodo-weights card=optional test=test_people from=kimodo

import sys, os, json, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, keyposes as K
from keyposes import Pose, way, constraint, sit, crouch, J, NAMES, PARENT


def arc(hinge, wide, angle):
    """a point on the free edge of a door that opens towards the person; hinge (x, z), angle in degrees, 0 = shut,
    door plane = constant z, free edge on the person's right"""
    a = math.radians(angle)
    return hinge[0] - wide * math.cos(a), hinge[1] - wide * math.sin(a)


# knob: how far the handle stands out from the gate towards the person
GATE = dict(hinge=(.50, 2.05), wide=.80, high=1.02, knob=.06)


def handle(angle, g=GATE):
    a = math.radians(angle)
    x, z = arc(g['hinge'], g['wide'], angle)
    return np.array([x - g['knob'] * math.sin(a), g['high'], z - g['knob'] * math.cos(a)])


def open_gate():
    """walks to a gate or door (hinge on the left), takes the handle with the right hand, pulls it open past the
    body, lets go, walks through"""
    T = ((1.75, 0, (-.22, 1.66), 0), (2.0, 4, (-.23, 1.62), 2), (2.3, 18, (-.28, 1.44), 5),
        (2.6, 34, (-.33, 1.28), 25), (2.9, 50, (-.19, 1.10), 30), (3.1, 58, (-.11, 1.04), 32))
    P = [(t, Pose(at, hd).reach('Right', handle(an), elbow=(.45, -.9, -.45))) for t, an, at, hd in T]
    return 6.4, [way([(0, 0, 0), (1.0, -.12, .95), (4.2, -.10, 1.75), (4.6, -.02, 2.20), (5.4, .02, 3.05),
                (6.3, .02, 4.05)]), constraint(P, 'right-hand')], [(t, 'Right', handle(an)) for t, an, _, _ in T]


def take_cup():
    """stands before a table, takes a cup, drinks, puts it back"""
    # where the WRIST is: the cup sits 8 cm further on in the palm (table .76 m high, cup 36 cm ahead)
    cup = np.array([-.20, .90, .28])
    mouth = np.array([-.12, 1.42, .20])
    S = lambda p, e=(.5, -1.,
        -.2): (Pose((0, 0), 0).bend('Spine1', x=11).bend('Chest', x=9) if p is cup else Pose((0, 0),
            0)).reach('Right', p, elbow=e)
    T = ((1.1, cup), (1.5, cup), (2.5, mouth), (3.5, mouth), (4.6, cup), (4.9, cup))
    return 6.0, [way([(0, 0, 0), (3, 0, 0), (5.9, 0, 0)]),
        constraint([(t, S(p)) for t, p in T], 'right-hand')], [(t, 'Right', p) for t, p in T]


def water_plant():
    """bends down to a pot on the floor and touches the plant, comes up again and walks on"""
    # upright before and after: with the bent pose alone he walked bent like a gorilla all the way (tested)
    p = crouch((0.0, 1.35), 0, [(.14, .42, .42), (-.14, .42, .42)])
    up, on = Pose((0, 1.30), 0), Pose((.04, 1.40), 12)
    return 6.4, [way([(0, 0, 0), (.8, 0, .75), (6.3, .55, 2.9)]),
        constraint([(1.6, up), (2.7, p), (3.3, p), (4.4, on)])], [(2.7, 'Left', p.world(.14, .42, .42)),
        (2.7, 'Right', p.world(-.14, .42, .42))]


# height of the table top for talk_at_table and listen_at_table; the wrist lies 8.5 cm above it, with 5 the curled
# fingers lay in the wood (measured)
TABLE = .72
# how large the person is, see --size
SIZE = 1.0
E = lambda h: h / SIZE


def seated(seat=.46, ring=0.0, lean=0, turn=0, nod=0, back=0):
    """somebody on a chair: seat height; ring = height of the foot ring of a bar stool (0: feet on the floor);
    lean = trunk forward, turn = head to the LEFT, nod = head down, back = feet pulled back, all in degrees"""
    back = back or (30 if ring else 0)
    thigh = np.linalg.norm(K.OFF[J['LeftShin']])
    # knees higher (+) or lower (-) than the hips, in degrees
    up = 0.0
    # the soles stand on floor or ring and the hips stay over the seat: feet pulled back let the knees sink (forgotten
    # at first, everybody sat 6 cm deep in the chair)
    for _ in range(5):
        p = Pose((0, 0), 0)
        for S, k in (('Left', 1), ('Right', -1)):
            p.L[J[S + 'Leg']] = K.rot((0, 1, 0), k * (9 if ring else 7)) @ K.rot((1, 0, 0), -(90 + up))
            p.bend(S + 'Shin', x=90 + up + back)
            p.bend(S + 'Foot', x=-back)
        P = p.fk()[1]
        p.y += seat + .09 - P[J['LeftLeg'], 1]
        off = p.fk()[1][J['LeftFoot'], 1] - ring - .085
        up -= math.degrees(off / (thigh * math.cos(math.radians(up))))
    assert abs(off) < .002, 'the soles do not reach the floor: %.3f' % off
    p.bend('Spine1', x=-4).bend('Spine2', x=6)
    return p.bend('Spine1', x=lean * .5).bend('Chest', x=lean * .5).bend('Neck1', x=nod - lean * .6, y=turn)


def _hands(p, left, right):
    return p.reach('Left', left, elbow=(.55, -1., -.35)).reach('Right', right, elbow=(.55, -1., -.35))


def talk_at_table():
    """sits at a table (chair .46, table .72 m, its edge 22 cm ahead, feet pulled back because a round table has a
    foot in the middle) and tells something: hands on the table, the right one draws it into the air"""
    h = E(TABLE + .085)
    L, R = (.15, h, .37), (-.15, h, .37)
    T = ((0, 6, 14, 2, L, R), (1.4, 9, 20, 0, L, (-.20, h + .21, .40)),
        (2.3, 10, 22, 2, (.16, h + .03, .38), (-.30, h + .25, .36)), (3.2, 8, 16, 4, L, (-.17, h + .13, .42)),
        (4.4, 5, 10, 6, L, R), (5.8, 7, 24, 0, (.24, h + .18, .38), (-.18, h + .07, .40)), (6.8, 6, 18, 3, L, R),
        (8.4, 4, 12, 4, L, R))
    return 8.5, [way([(0, 0, 0), (8.4, 0, 0)]),
        constraint([(s, _hands(seated(E(.46), lean=a, turn=b, nod=c, back=30), l, r)) for s, a, b, c, l, r in T])], [
        (s, 'Right', r) for s, *_, r in T]


def listen_at_table():
    """sits at the same table, listens, nods, drinks from a cup that stands 40 cm ahead on the right"""
    h = E(TABLE + .085)
    rest = (.13, h, .35)
    cup, mouth = np.array([-.17, h + .02, .36]), np.array([-.12, E(.46) + .68, .20])
    T = ((0, 3, -16, 4, (-.13, h, .34)), (1.6, 3, -20, 8, (-.13, h, .34)), (2.6, 6, -10, 8, cup),
        (3.0, 6, -8, 8, cup), (4.0, 1, -6, -4, mouth), (4.9, 0, -8, -6, mouth), (6.0, 6, -14, 6, cup),
        (6.4, 5, -16, 5, cup), (8.4, 3, -20, 3, (-.13, h, .34)))
    return 8.5, [way([(0, 0, 0), (8.4, 0, 0)]),
        constraint([(s, _hands(seated(E(.46), lean=a, turn=b, nod=c, back=33), rest, r)) for s, a, b, c, r in T])], [
        (s, 'Right', r) for s, *_, r in T]


def drink_at_bar():
    """sits on a bar stool (seat .86, foot ring .33, counter 1.20 m, its edge 24 cm ahead), the left arm on the
    counter, drinks once"""
    h = E(1.25)
    rest = (.10, h, .37)
    glass, mouth = np.array([-.17, h + .01, .38]), np.array([-.11, E(.86) + .66, .20])
    T = ((0, 7, 8, 6, glass), (1.6, 7, 14, 8, glass), (2.6, 2, 6, -6, mouth), (3.7, 1, 6, -8, mouth),
        (4.8, 7, 10, 6, glass), (6.4, 8, 26, 2, glass), (8.4, 7, 20, 4, glass))
    return 8.5, [way([(0, 0, 0), (8.4, 0, 0)]),
        constraint([(s, _hands(seated(E(.86), E(.33), lean=a, turn=b, nod=c), rest, r)) for s, a, b, c, r in T])], [
        (s, 'Right', r) for s, *_, r in T]


def wipe_counter():
    """stands behind a worktop (.88 m high) and wipes it in large slow circles with the right hand, the left one
    leans on it (bent well forward: upright the arms are 11 cm too short, measured)"""
    P = []
    n = 17
    for i in range(n):
        s = 8.4 * i / (n - 1)
        w = 2 * math.pi * s / 2.1
        r = np.array([-.18 + .13 * math.sin(w), E(.88) + .05, .43 + .05 * math.cos(w)])
        P.append((s,
                Pose((0, 0), 0).bend('Spine1', x=20).bend('Spine2', x=6).bend('Chest', x=12).bend('Neck1', x=2,
                    y=-6 if s < 5 else 16).reach('Left', (.24, E(.88) + .06, .36),
                    elbow=(.6, -.9, -.4)).reach('Right', r, elbow=(.7, -.9, -.3))))
    return 8.5, [way([(0, 0, 0), (4, .02, 0), (8.4, 0, 0)]), constraint(P, 'right-hand'),
        constraint([(s, p) for s, p in P[::4]])], [(s, 'Right', p.fk()[1][J['RightHand']]) for s, p in P]


def kneeling(at=(0, 0), heading=0, left=(.13, .47, .36), right=(-.13, .47, .36), lean=22, nod=14, turn=0, apart=10,
    twist=0, elbow=(.55, -1., -.35)):
    """down on the right knee, the left foot stands before it. left, right: where the WRISTS are, seen from the
    person (x to its left, height over the floor, ahead); lean: trunk forward; nod: head down; turn: head to the
    LEFT; apart: the front knee outwards (22: room for something small between knee and arm); twist: shoulders to
    the LEFT; all in degrees"""
    p = Pose(at, heading)
    thigh = np.linalg.norm(K.OFF[J['LeftShin']])
    up = 0.0
    # thigh upright, shin and instep on the floor
    p.L[J['RightLeg']] = K.rot((0, 1, 0), -6) @ K.rot((1, 0, 0), 4)
    p.L[J['RightShin']] = K.rot((1, 0, 0), 84)
    p.L[J['RightFoot']] = K.rot((1, 0, 0), 58)
    for _ in range(6):  # the sole in front stands flat, the knee behind lies on the floor
        p.L[J['LeftLeg']] = K.rot((0, 1, 0), apart) @ K.rot((1, 0, 0), -(86 + up))
        p.L[J['LeftShin']] = K.rot((1, 0, 0), 86 + up)
        P = p.fk()[1]
        p.y += .055 - P[J['RightShin'], 1]
        off = p.fk()[1][J['LeftFoot'], 1] - .085
        up -= math.degrees(off / thigh)
    p.bend('Spine1', x=lean * .35).bend('Spine2', x=lean * .30).bend('Chest', x=lean * .35, y=twist).bend('Neck1',
        x=nod, y=turn)
    return p.reach('Left', p.world(*left), elbow=elbow).reach('Right', p.world(*right), elbow=elbow)


# metres of the hall with the front door: she walks to +x; knob: how far it stands out, from the hinge, high; swing:
# (second, degrees) of the door while she pushes. Change these numbers for another door
HOME = dict(start=(-4.66, -.11), hinge=(-4.20, .457), knob=(.098, .854, .965),
    swing=((0, 0), (.25, 0), (.40, 7), (.55, 18), (.65, 26)), stop=(-3.84, -.12))


def come_home():
    """stands outside at her front door (hinge on the left, opens away from her), pushes it by the knob with the
    right hand and lets go (it swings on ahead of her: pushed all the way it would be in the way of her own foot,
    tested), steps in, goes down on one knee and takes the head of a small dog that comes running between her
    hands"""
    # house (x, y, z) -> hers (left, up, ahead)
    x0, y0 = HOME['start']
    G = lambda x, y, z: np.array([E(y - y0), E(z), E(x - x0)])
    a_, b_, h = HOME['knob']
    hx, hy = HOME['hinge']
    T = []
    knob = lambda a: (hx - a_ * math.cos(a) + b_ * math.sin(a), hy - a_ * math.sin(a) - b_ * math.cos(a), h)
    way_ = ((0, x0, y0), (.25, x0 + .05, y0), (.45, x0 + .12, y0), (.65, x0 + .19, y0), (.85, x0 + .32, y0),
        (1.10, x0 + .52, y0 - .01), (1.35, x0 + .69, y0 - .01), (1.65, x0 + .81, y0 - .01))
    at = lambda t: tuple(np.interp(t, [q[0] for q in way_], [q[i] for q in way_]) for i in (1, 2))
    P = []
    for t, deg in HOME['swing']:
        # the wrist is 8.5 cm behind the knob
        k = G(*knob(math.radians(deg))) - np.array([0, -E(.01), E(.085)])
        x, y = at(t)
        q = G(x, y, 0)
        p = Pose((q[0], q[2]), 0).bend('Spine1', x=6).bend('Chest', x=7, y=9).reach('Right', k,
            elbow=(.25, -1., -.35))
        P.append((t, p))
        T.append((t, 'Right', k))
    # below: both wrists from her own middle, in metres of the house. The dog comes a little to her right, so that her
    # front knee and her left arm have room
    s = G(*HOME['stop'], 0)
    s = (s[0], s[2])
    m = lambda q: tuple(E(v) for v in q)
    # second, left wrist, right wrist, trunk forward, head down
    D = ((2.75, (.07, .43, .36), (-.33, .43, .36), 32, 8), (3.25, (.00, .46, .335), (-.255, .46, .335), 34, 14),
        (4.20, (.00, .47, .325), (-.265, .42, .40), 38, 16), (5.10, (.01, .43, .39), (-.25, .47, .325), 37, 14),
        (6.00, (.00, .465, .335), (-.255, .465, .335), 38, 16), (7.00, (.015, .43, .385), (-.27, .43, .385), 43, 22),
        (8.00, (.00, .45, .36), (-.255, .47, .33), 43, 22), (9.00, (.01, .43, .385), (-.265, .43, .39), 41, 19),
        (9.80, (.00, .455, .345), (-.255, .455, .345), 39, 17))
    return 9.9, [way([(t, E(y - y0), E(x - x0)) for t, x, y in way_]), constraint(P, 'right-hand'),
        constraint([(1.80, Pose((s[0], s[1] - .03), 0))]),
        constraint([(t,
                    kneeling(s, 0, m(l), m(r), lean=a, nod=b, turn=-10, apart=24, twist=-9))
                for t, l, r, a, b in D])], T


def _old(f):
    def g():
        s, c = f()
        return s, c, []
    g.__doc__ = f.__doc__
    return g


SCENES = dict({k: _old(v) for k, v in K.SCENES.items()}, open_gate=open_gate, take_cup=take_cup,
    water_plant=water_plant, talk_at_table=talk_at_table, listen_at_table=listen_at_table, drink_at_bar=drink_at_bar,
    wipe_counter=wipe_counter, come_home=come_home)


def measure(X, cons, targets, fps=30):
    """X: joints (pictures, 77, 3)"""
    n = len(X)
    out = {}
    h = lambda t: min(n - 1, int(round(t * fps)))
    out['hand'] = round(100 * max([float(np.linalg.norm(X[h(t), J[s + 'Hand']] - p)) for t, s, p in targets],
            default=0), 1)
    r = X[:, J['Hips'], [0]].reshape(-1), X[:, J['Hips'], [2]].reshape(-1)
    W = [(i, q) for c in cons if c['type'] == 'root2d' for i, q in zip(c['frame_indices'], c['smooth_root_2d'])]
    out['path'] = round(100 * max([math.hypot(r[0][min(i, n - 1)] - q[0], r[1][min(i, n - 1)] - q[1]) for i, q in W],
            default=0), 1)
    F = [X[:, J[s + 'ToeBase']] for s in ('Left', 'Right')], [X[:, J[s + 'Foot']] for s in ('Left', 'Right')]
    low = np.percentile(np.minimum(F[0][0][:, 1], F[0][1][:, 1]), 5)
    sl, up = [], np.ones(n, bool)
    for toe, ank in zip(*F):
        v = np.linalg.norm(np.gradient(toe[:, [0, 2]], axis=0), axis=1) * fps
        down = toe[:, 1] < low + .02
        sl += list(v[down & (np.abs(np.gradient(toe[:, 1])) * fps < .1)])
        up &= toe[:, 1] > low + .045
    out['slide'] = round(100 * float(np.median(sl)) if sl else 0, 1)
    b = k = 0
    for u in up:
        k = k + 1 if u else 0
        b = max(b, k)
    out['float'] = round(b / fps, 2)
    a = [np.linalg.norm(np.diff(np.convolve(X[:, J[q], c], np.ones(3) / 3, 'same')[2:-2], 2)) for q in ('Hips',)
        for c in range(3)]
    A = max(
        float(np.abs(np.diff(np.stack([np.convolve(X[:, J[q], c], np.ones(3) / 3, 'valid') for c in range(3)], 1), 2,
                    axis=0)).max()) * fps * fps for q in ('Hips', 'LeftHand', 'RightHand'))
    out['jerk'] = round(A, 1)
    m = np.linalg.norm(np.gradient(X, axis=0), axis=2).mean(1) * fps
    out['still'] = round(float((m < .02).mean()), 2)
    return out


def score(m):
    return m['hand'] / 3 + m['path'] / 12 + m['slide'] / 6 + 8 * max(0, m['float'] - .1) + max(0,
        m['jerk'] - 18) / 8 + 4 * max(0, m['still'] - .3)


def draw(rows, out, turn=35, fps=30, k=11):
    """stick figures, seen half from the side: left limbs blue, right ones red; one row for each version. Needs
    only Pillow"""
    from PIL import Image, ImageDraw
    w, h, z = 170, 230, 2
    a = math.radians(turn)
    page = Image.new('RGB', (w * k * z, h * z * len(rows)), (250, 250, 250))
    D = ImageDraw.Draw(page)
    for r, (name, X, m) in enumerate(rows):
        for i in range(k):
            f = min(len(X) - 1, int(round(i / (k - 1) * (len(X) - 1))))
            P = X[f]
            c = P[J['Hips']]
            q = P - [c[0], 0, c[2]]
            x = q[:, 0] * math.cos(a) + q[:, 2] * math.sin(a)
            d = -q[:, 0] * math.sin(a) + q[:, 2] * math.cos(a)
            u = (w * i + w / 2 + x * 112) * z
            v = (h * r + h - 16 - q[:, 1] * 112) * z
            D.line([((w * i + 6) * z, (h * r + h - 16) * z), ((w * i + w - 6) * z, (h * r + h - 16) * z)],
                (190, 190, 190), z)
            for j in np.argsort(-d):
                p = PARENT[j]
                if p < 0 or any(t in NAMES[j] for t in ('Thumb', 'Index', 'Middle', 'Ring', 'Pinky', 'Eye', 'Jaw',
                        'End')):
                    continue
                D.line([(u[p], v[p]), (u[j], v[j])],
                    (40, 110, 200) if 'Left' in NAMES[j] else (210, 60, 40) if 'Right' in NAMES[j] else (70, 70, 70),
                    (4 if any(t in NAMES[j] for t in ('Leg', 'Shin', 'Foot')) else 3) * z)
            hx, hy = u[J['Head']], v[J['Head']] - 8 * z
            D.ellipse([hx - 11 * z, hy - 11 * z, hx + 11 * z, hy + 11 * z], outline=(70, 70, 70), width=2 * z)
            D.text(((w * i + 6) * z, (h * r + h - 14) * z), '%.1f s' % (f / fps), (120, 120, 120), font_size=9 * z)
        D.text((8 * z, (h * r + 3) * z), name + '   ' + '  '.join('%s %s' % q for q in m.items()), (0, 0, 0),
            font_size=11 * z)
    page.resize((w * k, h * len(rows)), Image.LANCZOS).save(out, quality=90)


def main():
    A = sys.argv[1:]
    opt = lambda n, d: type(d)(A[A.index(n) + 1]) if n in A else d
    if not A or A[0] == 'list':
        print(__doc__)
        [print('  %-12s %s' % (n, (f.__doc__ or '').strip())) for n, f in SCENES.items()]
        return
    global SIZE, TABLE
    SIZE, TABLE = opt('--size', 1.0), opt('--table', .72)
    import kimodo_notext as N
    out = A[0]
    os.makedirs(out, exist_ok=True)
    names = [a for a in A[1:] if a in SCENES]
    t = time.time()
    M = N.load()
    print('model ready after %.0f s' % (time.time() - t), flush=True)
    for s in names:
        sec, cons, targets = SCENES[s]()
        json.dump(cons, open('%s/%s.constraints.json' % (out, s), 'w'))
        R = []
        for i in range(opt('--samples', 8)):
            t = time.time()
            r = N.generate(M, cons, sec, steps=opt('--steps', 100), seed=opt('--seed', 0) + i,
                weight=(2.0, opt('--strength', 2.0)))
            N.save(M, r, '%s/%s_%02d' % (out, s, i))
            X = np.asarray(r['posed_joints'])[0]
            m = measure(X, cons, targets)
            R.append(('%s_%02d' % (s, i), X, m))
            print('%s_%02d  %.1f s  %s  -> %.1f' % (s, i, time.time() - t, m, score(m)), flush=True)
        R.sort(key=lambda q: score(q[2]))
        draw(R, '%s/%s.jpg' % (out, s))
        json.dump([dict(name=n, score=round(score(m), 2), **m) for n, _, m in R], open('%s/%s.json' % (out, s), 'w'),
            indent=1)
        print('%s: best %s -> %s/%s.jpg' % (s, R[0][0], out, s), flush=True)


if __name__ == '__main__':
    main()
