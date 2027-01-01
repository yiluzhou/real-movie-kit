"""One picture of the rainforest gorge in Blender, on the processor, with a limit for the memory it may take.

    python kit.py run ravine_build grow RAVINE                      the shapes, 1.9 GB (build: ravine_build export)
    python kit.py run ravine_still -- RAVINE OUT.png 960 48         folder, picture, width, samples: 1 minute

Settings as environment variables: GB=11.8 (limit of memory; 5.5), FINE=1.0 (fineness in pixels; .9), OUTSIDE=.10 (how
coarse what is out of view, metres; .09), MOSS=2.6 (moss shoots within so many metres), CLOUDS=.7 (0 = hard sun),
WINDTEST=1 (also measures the wind and draws a second picture). 1920 wide with 96 samples: GB=11.8 FINE=1.0 OUTSIDE=.10,
6.5 minutes. It stops itself when less than 7 GB are left for all programs.
"""

# kit: runs=blender card=no from=ravine

import sys, os, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

T0 = time.time()
# a hard limit for this program and a watch over the memory that all programs share (Windows only)
import ctypes, threading
from ctypes import wintypes


class _B(ctypes.Structure):
    _fields_ = [('a', ctypes.c_int64), ('b', ctypes.c_int64), ('LimitFlags', wintypes.DWORD), ('c', ctypes.c_size_t),
        ('d', ctypes.c_size_t), ('e', wintypes.DWORD), ('f', ctypes.c_size_t), ('g', wintypes.DWORD),
        ('h', wintypes.DWORD)]


class _E(ctypes.Structure):
    _fields_ = [('Basic', _B), ('io', ctypes.c_uint64 * 6), ('ProcessMemoryLimit', ctypes.c_size_t),
        ('JobMemoryLimit', ctypes.c_size_t), ('p', ctypes.c_size_t), ('q', ctypes.c_size_t)]


class _M(ctypes.Structure):
    _fields_ = [('n', wintypes.DWORD),
        ('load', wintypes.DWORD)] + [(x, ctypes.c_uint64) for x in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'ax')]




def reserve():
    m = _M()
    m.n = ctypes.sizeof(m)
    K.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.apf / 2 ** 30


GB = float(os.environ.get('GB', 5.5))


def limit():
    K.CreateJobObjectW.restype = wintypes.HANDLE
    K.GetCurrentProcess.restype = wintypes.HANDLE
    e = _E()
    e.Basic.LimitFlags = 0x100
    e.ProcessMemoryLimit = int(GB * 2 ** 30)
    J = K.CreateJobObjectW(None, None)
    done = K.SetInformationJobObject(wintypes.HANDLE(J), 9, ctypes.byref(e), ctypes.sizeof(e)) and K.AssignProcessToJobObject(
        wintypes.HANDLE(J), wintypes.HANDLE(K.GetCurrentProcess()))
    print('RAVINE limit of %.1f GB %s; %.1f GB can be reserved' % (GB, 'set' if done else 'NOT set', reserve()), flush=True)


def watch():
    while True:
        r = reserve()
        if r < 7:
            print('RAVINE only %.1f GB left for all: I stop myself' % r, flush=True)
            os._exit(3)
        time.sleep(3)


if os.name == 'nt':
    K = ctypes.WinDLL('kernel32', use_last_error=True)
    limit()
    threading.Thread(target=watch, daemon=True).start()
import bpy, ravine_to_blender as rv, real_light as rl
from mathutils import Vector
F, OUT, W, SPP = sys.argv[-4], os.path.abspath(sys.argv[-3]), int(sys.argv[-2]), int(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.render.resolution_x, sc.render.resolution_y = W, W * 9 // 16
sc.render.fps = 24
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (0, 0, 1.631)
cam.data.sensor_width = 36
cam.data.lens = 18 / math.tan(math.radians(45.75))
cam.rotation_euler = Vector((0, math.cos(.101), math.sin(.101))).to_track_quat('-Z', 'Y').to_euler()
obs = rv.load(sc, F, [tuple(cam.location)], W, float(os.environ.get('FINE', .9)),
    float(os.environ.get('OUTSIDE', .09)))
obs.append(rv.moss(sc, F, cam.location, float(os.environ.get('MOSS', 2.6))))
rv.water(sc)
rv.fall(sc, F)
rv.light(sc, float(os.environ.get('CLOUDS', .7)))
c = sc.cycles
c.device = 'CPU'
sc.render.threads_mode = 'FIXED'
sc.render.threads = 6
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 8, 5, 2, 5, 8
c.caustics_reflective = c.caustics_refractive = False
c.sample_clamp_indirect = 12
print('RAVINE %.0f s, meter ...' % (time.time() - T0), flush=True)
print('RAVINE', rl.camera(sc, lens=cam.data.lens, f=8, ev='meter', kelvin=5600, over=-.35)['say'], flush=True)
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'
sc.render.use_motion_blur = False
cam.data.dof.use_dof = False
c.samples = SPP
c.use_denoising = True
c.use_adaptive_sampling = True
c.adaptive_threshold = .03
sc.render.filepath = OUT
sc.render.image_settings.file_format = 'PNG'
t = time.time()
bpy.ops.render.render(write_still=True)
print('RAVINE %.0f s, picture in %.0f s' % (time.time() - T0, time.time() - t), flush=True)

import numpy as np
if os.environ.get('WINDTEST'):
    for ob in obs:
        me = ob.data
        n = len(me.vertices)
        a = np.empty(n * 3, np.float32)
        me.vertices.foreach_get('co', a)
        a = a.reshape(-1, 3)
        w = np.empty(n, np.float32)
        me.attributes['bend'].data.foreach_get('value', w)
        for lo, hi in ((.05, .2), (.2, .5), (.5, 1.1)):
            q = np.nonzero((w > lo) & (w <= hi))[0][:200000]
            if len(q):
                d = np.stack([np.linalg.norm(rv.shift(a[q], w[q], x) - rv.shift(a[q], w[q], 0), axis=1) for x in (.25,
                            .5, 1)])
                print(
                    'RAVINE wind %-20s bend %.2f to %.2f: %7d corners, moved after 0.25 s %.1f mm, 0.5 s %.1f mm, 1 s %.1f mm (largest %.0f mm)' % (
                        ob.name, lo, hi, len(q), *(1000 * np.median(d, 1)), 1000 * d.max()))
    t = time.time()
    rv.blow(obs, .5)
    print('RAVINE wind set in %.1f s' % (time.time() - t))
    sc.render.filepath = OUT.replace('.png', '_wind.png')
    bpy.ops.render.render(write_still=True)
