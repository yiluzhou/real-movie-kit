"""Puts library objects, surfaces and skies into a Blender scene, and lets things really fall, bounce and rest.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, objects as lib
    lib.find("model", "beaker")                                   # names; look at sheets/model_01.jpg, choose by eye
    glass = lib.model("nv_labware_beaker_500ml_a01")[0]           # a new object on a shared mesh, its origin under it:
                                                                  # set .location, turn about Z; lod=1 is lighter
    mat = lib.pbr("WALL_plaster", "worn_plaster_wall", scale_m=2.0, variation=0.2)          # real size, needs no UV map
    lib.assign(wall, mat)
    lib.hdri(scene, "kloofendal_48d_partly_cloudy_puresky", floor=1.0, sun_azimuth_deg=250, backdrop_strength=0)
                                                                  # floor: how bright a white floor gets;
                                                                  # backdrop_strength=0: light and reflections only
    lib.fall([glass], [table], first=10)                          # falls, bounces, comes to rest; plain keyframes

Everything but fall() is assets.py of NVlabs' film kit (Apache 2.0), used unchanged with our store; its page
cards/assets.md is worth reading once: scale first, never a repeat the eye can find, a night sky never at 1.0, one sun.
After this module also `import craft, tremble, sky, wet ...` of that kit work. A thing that is not here yet: library.py
find, get. Before a film goes online: library.py credits FILM.blend.

fall() against the formula of falling: right to half a picture, rests 0.2 mm above the table, tips over when it leans
too far; 2 to 5 s for three things. It works without the download, on any mesh object (o["mass_kg"], o["bounce"]).
"""

# kit: runs=module needs=nanolize card=no test=test_fall from=nanolize,polyhaven,ambientcg,simready

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

KIT = moviekit.store('nanolize', 'nano-code2video/harness/kit', must=False)
# its other modules (craft, tremble, sky, wet ...) can be imported by name after this one
if os.path.isdir(KIT) and KIT not in sys.path:
    sys.path.append(KIT)


def _kit():
    """assets.py of NVlabs' film kit with our library as its store; asked for only when something is taken from it"""
    os.environ['C2V_ASSETS'] = moviekit.objects()
    moviekit.store('nanolize', 'nano-code2video/harness/kit')
    import assets
    return assets


def __getattr__(name):
    """find, info, model, pbr, assign, hdri, imperfect, atlas, cards, card_mesh, shaped ... come from there"""
    if name.startswith('__'):
        raise AttributeError(name)
    return getattr(_kit(), name)


def _hull(o, most=900):
    """What the falling is computed with: the outermost points of a thing (some hundred, right to a thousandth of its
    size), moved so that its middle is the origin, and that middle. Blender's solver takes the origin for the centre of
    mass (a thing with its origin at the bottom would right itself like a tumbler toy) and asks every single point at
    every step."""
    import bpy, bmesh, numpy as np
    from mathutils import Vector
    V = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get('co', V)
    V = V.reshape(-1, 3)

    def around(n):
        i = np.arange(n)
        z = 1 - (2 * i + 1) / n
        a = i * np.pi * (3 - 5 ** .5)
        return np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1).astype(np.float32)

    def outermost(D, W):
        R = [(W @ D[k:k + 40].T) for k in range(0, len(D), 40)]
        return np.concatenate([r.argmax(0) for r in R]), np.concatenate([r.max(0) for r in R])
    # to all sides, and 16 points around each of the six flat sides
    D, u = [around(200 if most > 200 else 40)], np.arange(16) * np.pi / 8
    for ax in range(3):
        for s in (1, -1):
            d = np.zeros((16, 3), np.float32)
            d[:, ax], d[:, (ax + 1) % 3], d[:, (ax + 2) % 3] = s, .03 * np.cos(u), .03 * np.sin(u)
            D.append(d)
    keep = np.unique(outermost(np.concatenate(D), V)[0])
    E = around(1600)
    best, far = outermost(E, V)
    good = max(1.5e-4, 1e-3 * float(np.ptp(V, axis=0).max()))
    for _ in range(6):  # more points where the hull is still too tight
        gap = far - outermost(E, V[keep])[1]
        more = best[gap > good]
        if not len(more) or len(keep) > most:
            break
        keep = np.unique(np.concatenate([keep, more[np.argsort(-gap[gap > good])[:200]]]))
    P = V[keep]
    b = bmesh.new()
    [b.verts.new(p) for p in P]
    r = bmesh.ops.convex_hull(b, input=b.verts)
    bmesh.ops.delete(b, geom=[g for g in r['geom_interior'] if isinstance(g, bmesh.types.BMVert)], context='VERTS')
    mid, vol, c = Vector(P.mean(0)), 0.0, Vector()
    for f in b.faces:
        q = [v.co - mid for v in f.verts]
        for j in range(1, len(q) - 1):
            w = abs(q[0].dot(q[j].cross(q[j + 1])))
            vol += w
            c += w * (q[0] + q[j] + q[j + 1]) / 4
    c = mid + c / vol if vol > 1e-15 else mid
    bmesh.ops.translate(b, verts=b.verts, vec=-c)
    me = bpy.data.meshes.new('fall')
    b.to_mesh(me)
    b.free()
    return me, c


def fall(things, onto, first, seconds=3.0, push=None, big=10.0, steps=None):
    """Lets things fall, bounce, roll and come to rest, and leaves plain keyframes behind: no simulation stays in the
    file, every render program sees the same. Returns the picture in which the last one lies still.

    things: objects at the place where they start; mass, friction and bounce come from the library (NVIDIA's things know
    theirs) or from o['mass_kg'], o['friction'], o['bounce']. onto: objects that do not move (table, floor, bowl).
    push: {object: ((x, y, z) metres a second, (x, y, z) turns a second)}.
    It is computed ten times as large (big), because the solver is inaccurate for things of a few centimetres, with a
    light hull around the true middle of each thing. Into a bowl: about 15 s of computing for each second (five fruits):
    start before the shot (first=-150, seconds=4), or do it once in a script of its own and write the resting places
    (o.matrix_world of the last picture) into the film's script as numbers."""
    import bpy
    from mathutils import Matrix, Vector, Euler
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    last = first + round(seconds * fps)
    keep = sc.frame_current, tuple(sc.gravity), sc.use_gravity
    sc.gravity, sc.use_gravity = (0, 0, -9.81 * big), True
    sc.frame_set(first)
    bpy.context.view_layer.update()
    S = Matrix.Scale(big, 4)
    made, start = [], {}
    if sc.rigidbody_world:
        raise RuntimeError('this scene has a rigid body world of its own')
    bpy.ops.rigidbody.world_add()
    w = sc.rigidbody_world
    w.collection = w.collection or bpy.data.collections.new('fall_world')
    w.substeps_per_frame, w.solver_iterations = steps or 160, 60
    w.point_cache.frame_start, w.point_cache.frame_end = first - 2, last

    # every triangle below is tried with every point of the hull: a bowl needs light hulls
    mids, many = {}, len(things) > 3 or sum(len(o.data.polygons) for o in onto) > 1000

    def body(o, kind):
        me, mids[o] = _hull(o, 120 if many else 900) if kind == 'ACTIVE' else (o.data, Vector())
        q = bpy.data.objects.new('fall_' + o.name, me)
        sc.collection.objects.link(q)
        q.matrix_world = S @ o.matrix_world @ Matrix.Translation(mids[o])
        q.hide_render = True
        bpy.context.view_layer.objects.active = q
        [x.select_set(x == q) for x in sc.objects]
        bpy.ops.rigidbody.object_add(type=kind)
        r = q.rigid_body
        info_ = {}
        try:
            info_ = _kit().info(o.data.get('asset_model', '')).get('physics') or {}
        except Exception:
            pass
        get = lambda k, d: float(o.get(k) or info_.get(k) or d)
        r.mass = max(get('mass_kg', 0.2), 0.001)
        r.friction = min(get('friction', 0.5) * 1.2, 1.0)
        r.restitution = min(get('bounce', 0.2), 0.95)
        r.collision_shape = 'CONVEX_HULL' if kind == 'ACTIVE' else 'MESH'
        r.use_margin = True
        r.collision_margin = 0.0001 * big
        r.linear_damping, r.angular_damping = 0.02, 0.15
        made.append(q)
        return q
    if many:
        w.substeps_per_frame, w.solver_iterations = steps or 60, 30
    for o in onto:
        body(o, 'PASSIVE')
    B = {o: body(o, 'ACTIVE') for o in things}
    for o, q in B.items():  # held for two pictures, then let go, with the push it gets
        v, turn = (push or {}).get(o, ((0, 0, 0), (0, 0, 0)))
        L, R, _ = q.matrix_world.decompose()
        q.rotation_mode = 'QUATERNION'
        dt = 1 / fps
        for f, k in ((first - 1, 0.0), (first, 1.0)):
            q.location = L + Vector(v) * big * dt * k
            q.rotation_quaternion = Euler([6.28318 * t * dt * k for t in turn]).to_quaternion() @ R
            q.keyframe_insert('location', frame=f)
            q.keyframe_insert('rotation_quaternion', frame=f)
        for f, k in ((first - 2, True), (first, True), (first + 1, False)):
            q.rigid_body.kinematic = k
            q.rigid_body.keyframe_insert('kinematic', frame=f)
    path = {o: [] for o in things}
    for f in range(first - 2, last + 1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        if f >= first:
            [path[o].append(q.evaluated_get(dg).matrix_world.copy()) for o, q in B.items()]
    bpy.ops.rigidbody.world_remove()
    hulls = [q.data for q in B.values()]
    [bpy.data.objects.remove(q) for q in made]
    [bpy.data.meshes.remove(m) for m in hulls]
    still = first
    for o, M in path.items():
        o.rotation_mode = 'QUATERNION'
        k = o.matrix_world.to_scale()
        inv = (o.parent.matrix_world @ o.matrix_parent_inverse).inverted() if o.parent else Matrix()
        before = None
        for i, m in enumerate(M):
            m = inv @ (S.inverted() @ m @ Matrix.Translation(-mids[o]))
            L, R, _ = m.decompose()
            R = -R if before and R.dot(before) < 0 else R
            before = R
            o.location, o.rotation_quaternion, o.scale = L, R, k
            o.keyframe_insert('location', frame=first + i)
            o.keyframe_insert('rotation_quaternion', frame=first + i)
            if i and (M[i].translation - M[i - 1].translation).length / big > 0.0004:
                still = max(still, first + i)
    sc.gravity, sc.use_gravity = keep[1], keep[2]
    sc.frame_set(keep[0])
    return still
