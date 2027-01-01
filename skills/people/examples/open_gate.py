"""Lets a man open a garden gate and go through, to copy from for doors, lids and drawers.

It shows how a movement made by Kimodo and a thing in the scene come together.

    python kit.py run garden -- build W/garden.blend                   once: the garden (1 to 3 minutes, processor)
    python kit.py run open_gate W/garden.blend -- W/gate.blend         this scene, 20 s; then render pictures 1 to 152
                                                [--move MY_GATE.bvh]   another version of the movement

The order that matters:
  1. the person first: its size k decides how large the gate is and how high the handle sits;
  2. cut the gate out of the fence;
  3. the ANGLE of the gate comes from the hand while it holds on, then the gate swings on by itself;
  4. the handle goes where the hand was on average, moves.grip lays the palm exactly on it;
  5. measure that the leaf never comes nearer than 10 cm to the body;
  6. something to see behind the gate (grass that goes on, bushes): an open gate shows what one did not build.
"""

# kit: runs=blender needs=mpfb,makehuman-assets,nanolize card=no from=kimodo,mpfb

import sys, os, json, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, bmesh, numpy as np, people, moves
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]
opt = lambda n, d: type(d)(A[A.index(n) + 1]) if n in A else d
sc = bpy.context.scene
t0 = time.time()
sc.render.fps = 24
Y = .22
# the hinge stands beside the fence post at x = -2.5
HX = -2.44
p = people.make('Max', years=26, sex='m', look='african', clothes='male_casualsuit05', shoes='shoes01',
    hair='short01', height=1.78)
kk = moves.size_of(p) * .98
at = Vector((HX + .50 * kk, Y - .02 - 2.05 * kk, 0))
m = moves.made(p, opt('--move', 'open_gate'), at=at, turn=180)
k, where = m['k'], m['where']
H = where(.50, 0, 2.05)
wide = .80 * k
print('GATE hinge at', [round(v, 3) for v in H], 'wide %.2f' % wide)
# ---- cut the gate out of the fence: loose boards inside, rails cut through
a, b = H.x + .012, H.x + wide - .004
gate = bpy.data.objects.new('Gate', None)
sc.collection.objects.link(gate)
gate.location = (H.x, Y, 0)
bpy.context.view_layer.update()
parts = []
for o in [o for o in sc.objects if o.type == 'MESH'
    and o.name.startswith(('G_FENCE_fence', 'G_FENCE_nails', 'G_FENCE_rails'))]:
    q = [(o.matrix_world @ Vector(c)) for c in o.bound_box]
    if min(v.x for v in q) > b or max(v.x for v in q) < a or abs(o.rotation_euler.z) > .1:
        continue
    new = o.copy()
    new.data = o.data.copy()
    sc.collection.objects.link(new)
    new.name = 'Gate_' + o.name
    M, I = o.matrix_world.copy(), o.matrix_world.inverted()
    for ob, keep in ((o, False), (new, True)):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        seen = set()
        isl = []
        for v in bm.verts:
            if v in seen:
                continue
            st, g = [v], []
            seen.add(v)
            while st:
                w = st.pop()
                g.append(w)
                for e in w.link_edges:
                    u = e.other_vert(w)
                    if u not in seen:
                        seen.add(u)
                        st.append(u)
            isl.append(g)
        dele, long = [], []
        for g in isl:
            X = [(M @ v.co).x for v in g]
            c = (min(X) + max(X)) / 2
            big = max(X) - min(X) > .5
            if big:
                long.append(g)
            elif (a - .02 < c < b + .02) != keep:
                dele += g
        for g in long:  # a rail: cut at both sides of the gate
            L = [v.index for v in g]
            geom = list(g) + list({e for v in g for e in v.link_edges}) + list({f for v in g for f in v.link_faces})
            for x in (a, b):
                r = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=I @ Vector((x, 0, 0)),
                    plane_no=(I.to_3x3() @ Vector((1, 0, 0))).normalized())
                geom = r['geom']
            V = [v for v in geom if isinstance(v, bmesh.types.BMVert)]
            inside = lambda f: a < (M @ f.calc_center_median()).x < b
            F = [f for f in {f for v in V for f in v.link_faces} if inside(f) != keep]
            bmesh.ops.delete(bm, geom=F, context='FACES')
        if dele:
            bmesh.ops.delete(bm, geom=[v for v in dele if v.is_valid], context='VERTS')
        cut = [e for e in bm.edges if e.is_boundary
            and min(abs((M @ v.co).x - x) for v in e.verts for x in (a, b)) < .002
            and max(min(abs((M @ v.co).x - x) for x in (a, b)) for v in e.verts) < .002]
        if cut:  # sawn wood is not hollow, and its end shows wood
            for fc in bmesh.ops.holes_fill(bm, edges=cut, sides=0)['faces']:
                for lp in fc.loops:
                    src = next((q for q in lp.vert.link_loops if q.face is not fc and len(q.face.verts) < 9), None)
                    if src:
                        fc.material_index = src.face.material_index
                        [setattr(lp[u], 'uv', src[u].uv.copy()) for u in bm.loops.layers.uv]
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
    if len(new.data.polygons):
        new.parent = gate
        new.matrix_parent_inverse = gate.matrix_world.inverted()
        parts.append(new)
    else:
        bpy.data.objects.remove(new)
print('GATE parts', [(o.name, len(o.data.polygons)) for o in parts])


def stuff(n, c, rough, metal=0.0):
    q = bpy.data.materials.new(n)
    q.use_nodes = True
    z = q.node_tree.nodes['Principled BSDF']
    z.inputs['Base Color'].default_value = (*c, 1)
    z.inputs['Roughness'].default_value = rough
    z.inputs['Metallic'].default_value = metal
    return q


iron = stuff('Gate_iron', (.018, .017, .016), .55, .6)


def box(n, lo, hi, mat, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=[(u + v) / 2 for u, v in zip(lo, hi)])
    o = bpy.context.object
    o.name = n
    o.scale = [v - u for u, v in zip(lo, hi)]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    w = o.modifiers.new('B', 'BEVEL')
    w.width = .003
    w.segments = 2
    o.data.materials.append(mat)
    if parent:
        bpy.context.view_layer.update()
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o


wood = next((q.material for o in parts for q in o.material_slots if q.material), None)
front = min((o.matrix_world @ Vector(c)).y for o in parts for c in o.bound_box)
print('GATE front of the boards at y = %.3f' % front)
for z in (.36, 1.52):
    box('Gate_strap', (H.x - .02, front - .006, z - .022), (H.x + .34, front, z + .022), iron, gate)
    bpy.ops.mesh.primitive_cylinder_add(radius=.011, depth=.10, location=(H.x, front - .010, z))
    c = bpy.context.object
    c.data.materials.append(iron)
post = box('Gate_post', (b + .012, Y + .03, 0), (b + .10, Y + .12, 1.80), wood or iron)
# ---- how far is the gate open? the hand decides while it holds on, then the gate swings on by itself
f0, f1 = round(1 + 24 * 1.78), round(1 + 24 * 3.10)
n = round(24 * 6.4) + 1
ang = {}
for f in range(f0, f1 + 1):
    sc.frame_set(f)
    c = moves.palm(p, 'Right')
    d = c - Vector((H.x, Y - .02, 0))
    r = math.hypot(d.x, d.y)
    off = .055 * k
    ang[f] = math.atan2(-d.y, d.x) - math.asin(min(1, off / r))
base = ang[f0]
G = {f: 0.0 for f in range(1, n + 1)}
S = np.array([ang[f] for f in range(f0, f1 + 1)])
S = np.maximum.accumulate(np.clip(np.convolve(np.pad(S, 3, 'edge'), np.ones(7) / 7, 'valid'), 0, None))
S -= S[0] * np.linspace(1, 0, len(S))
w = (S[-1] - S[-4]) / 3 * 24
end = math.radians(104)
c = w / max(end - S[-1], .1)
for i, f in enumerate(range(f0, f1 + 1)):
    G[f] = float(S[i])
x, v = float(S[-1]), w  # a last push with the fingers (.2 s), then it swings on, slower and slower, up to its stop
for f in range(f1 + 1, n + 1):
    for i in range(20):
        tt = (f - 1 - f1 + i / 20) / 24
        v += ((math.radians(95) - w) / .2 if tt < .2 else -2.0 * v) / 480
        x += v / 480
        x, v = (end, -.18 * v) if x > end else (x, v)
    G[f] = x
for f, v in G.items():
    gate.rotation_euler = (0, 0, -v)
    gate.keyframe_insert('rotation_euler', index=2, frame=f)
print(
    'GATE opens: %s degrees at pictures %s; let go with %.0f degrees a second' % ([round(math.degrees(G[f]))
            for f in range(f0, n, 12)], list(range(f0, n, 12)), math.degrees(w)))
# ---- the handle sits where the hand holds on (middle over the pull, in the gate's own room), then the hand is laid
# exactly on it
L = []
for f in range(f0, f1 + 1, 2):
    sc.frame_set(f)
    L.append(gate.matrix_world.inverted() @ moves.palm(p, 'Right'))
L = np.array(L)
hx, hz = float(np.median(L[:, 0])), float(np.median(L[:, 2]))
hy = front - Y - .042
print('GATE handle in the gate at', [round(v, 3) for v in (hx, hy, hz)], 'hand wandered by',
    np.round(1000 * np.ptp(L, axis=0)).tolist(), 'mm')
cu = bpy.data.curves.new('Gate_handle', 'CURVE')
cu.dimensions = '3D'
cu.bevel_depth = .0075
cu.bevel_resolution = 4
s = cu.splines.new('POLY')
P = [(hx, front - Y, hz + .085), (hx, hy + .008, hz + .078), (hx, hy, hz + .06), (hx, hy, hz - .06),
    (hx, hy + .008, hz - .078), (hx, front - Y, hz - .085)]
s.points.add(len(P) - 1)
[setattr(q, 'co', (*v, 1)) for q, v in zip(s.points, P)]
h = bpy.data.objects.new('Gate_handle', cu)
sc.collection.objects.link(h)
cu.materials.append(iron)
h.parent = gate


def hold(f):
    sc.frame_set(f)
    return gate.matrix_world @ Vector((hx, hy, hz))


moves.grip(p, 'Right', hold, range(f0, f1 + 1), blend=7)
# ---- does the leaf ever touch the body? nearest distance of hips and chest to the leaf
near = []
for f in range(1, n + 1, 3):
    sc.frame_set(f)
    g = gate.matrix_world
    e0, e1 = g @ Vector((0, 0, 0)), g @ Vector((wide, 0, 0))
    for nme in ('Hips', 'Spine2', 'LeftUpLeg', 'RightUpLeg', 'LeftFoot', 'RightFoot', 'LeftLeg', 'RightLeg',
        'LeftForeArm', 'LeftHand'):
        c = p.rig.matrix_world @ people.bone(p, nme).head
        u = Vector((e1.x - e0.x, e1.y - e0.y))
        w2 = Vector((c.x - e0.x, c.y - e0.y))
        tt = max(0, min(1, w2.dot(u) / u.length_squared))
        near.append(((w2 - u * tt).length, f, nme))
print('GATE nearest to the body:', [(round(d, 2), f, q) for d, f, q in sorted(near)[:5]])
cam = sc.camera = bpy.data.objects['CAMERA_eye']
shots = json.loads(sc['shots'])
sc.view_settings.exposure = shots['eye']['exposure']
cam.data.lens = 27
cam.rotation_euler.z += math.radians(6)
try:
    import objects, tremble
    print(tremble.bake(cam, frames=n, seed=7, preset='handheld', strength=.8)['say'][:90])
except Exception as e:
    print('no hand', e)
r, c = sc.render, sc.cycles
r.resolution_x, r.resolution_y, r.resolution_percentage = 1280, 720, 100
c.samples = 72
c.use_adaptive_sampling = True
c.adaptive_threshold = .03
c.use_denoising = True
r.use_simplify = True
c.texture_limit_render = '2048'
r.use_motion_blur = True
r.motion_blur_shutter = .5
r.image_settings.file_format = 'PNG'
r.image_settings.color_mode = 'RGB'
r.use_persistent_data = True
sc.frame_start, sc.frame_end = 1, n
# the neighbour's side: grass that goes on, bushes, so that the open gate shows a place and not an empty field
import garden_base as gb, lawn, leaves
lawn.grow(gb.box(-6.5, 1.2, 1.5, 8.0), [], cams=[cam], width=1280, seed=23, clover=.3, weeds=.6, name='LAWN2')
for i, (kind, x, y, h,
    q) in enumerate((('beech', -5.4, 10.5, 2.3, 1.35), ('beech', -3.3, 11.2, 2.7, 1.5),
        ('maple', -1.4, 10.8, 2.2, 1.3), ('beech', .6, 11.5, 2.6, 1.5), ('beech', -7.6, 11.4, 2.9, 1.7))):
    leaves.crown(kind, (x, y, 0), h, q, seed=160 + i)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A[0]))
print('SAVED %.0f s, %d pictures' % (time.time() - t0, n))
sys.stdout.flush()
os._exit(0)
