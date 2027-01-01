"""Does screen_time count right? Boxes of known size and distance, one hidden, one outside, one that comes later.

    python kit.py test test_screen_time          2 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=blender

import os
import sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import screen_time

bpy.ops.wm.read_factory_settings(use_empty=True)
bad, sc = [], bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = 1920, 1080, 24


def say(good, text):
    print('TEST %s  %s' % ('ok ' if good else 'BAD', text))
    good or bad.append(text)


def box(name, size, at):
    bpy.ops.mesh.primitive_cube_add(size=size, location=at)
    bpy.context.object.name = name
    return bpy.context.object


cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
sc.camera, cam.data.lens, cam.rotation_euler = cam, 50, (1.5707963, 0, 0)          # looks along +Y
box('Near', 1, (0, 10, 0))
box('Hidden', .5, (0, 14, 0))
box('Beside', 1, (-9, 10, 0))
box('Behind', 1, (0, -10, 0))
late = box('Late', .4, (30, 8, 1))
for f, x in ((1, 30), (12, 30), (13, 2), (24, 2)):
    late.location.x = x
    late.keyframe_insert('location', frame=f)
for c in late.animation_data.action.fcurves:
    for k in c.keyframe_points:
        k.interpolation = 'CONSTANT'
T = screen_time.table(sc, list(range(1, 25)), 3840)
want = 1 / 9.5 * 50 / 36 * 3840                                                    # its front side is 9.5 m away
say(set(T) == {'Near', 'Late'}, 'seen: %s; hidden, beside and behind are not' % ', '.join(sorted(T)))
say(abs(T['Near']['pixels'] - want) < 1, '1 m seen from 9.5 m is %.0f pixels wide in 4K (%.0f)' % (
        T['Near']['pixels'], want))
say(abs(T['Near']['near'] - 9.5) < .01 and abs(T['Near']['seconds'] - 1) < .01, 'its distance and its second')
say(abs(T['Late']['seconds'] - .5) < .01 and T['Late']['at'] == 13,
    'the late one: half a second, largest from picture 13 on')
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.stdout.flush()
os._exit(bool(bad))
