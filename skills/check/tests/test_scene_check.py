"""Does scene_check find what would spoil a render, and say OK to a clean scene? Faults are built in one by one.

    python kit.py test test_scene_check          10 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=blender

import math
import os
import sys
import tempfile

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

TOOL = moviekit.skill('check', 'scripts', 'scene_check.py')
bad = []


def say(good, text):
    print('TEST %s  %s' % ('ok ' if good else 'BAD', text))
    good or bad.append(text)


def check(*args):
    """runs the tool inside this Blender: (verdict, text)"""
    R = dict(ARGS=list(args), say=lambda t: None, __file__=TOOL)
    exec(compile(open(TOOL, encoding='utf-8').read(), TOOL, 'exec'), R)
    return R['VERDICT'], R['TEXT']


def scene():
    """a clean scene: floor, a box that is moved by keys, one sun, a camera"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.frame_start, s.frame_end = 1, 48
    bpy.ops.mesh.primitive_plane_add(size=10)
    bpy.context.object.name = 'Floor'
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, .5))
    o = bpy.context.object
    o.name = 'Box'
    for f, x in ((1, 0), (48, 1)):
        o.location.x = x
        o.keyframe_insert('location', frame=f)
    m = bpy.data.materials.new('Paint')
    m.use_nodes = True
    o.data.materials.append(m)
    l = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
    s.collection.objects.link(l)
    c = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    s.collection.objects.link(c)
    c.location, c.rotation_euler, s.camera = (0, -6, 1.6), (math.radians(80), 0, 0), c
    return s, o, m


s, o, m = scene()
before = (s.render.engine, s.render.resolution_x, s.frame_current, len(bpy.data.objects))
v, t = check()
say(v == 'OK', 'a clean scene is OK')
say('is the same whichever pictures were made before it' in t, 'its middle picture does not depend on the others')
say('14 triangles' in t, 'counts 12 + 2 triangles')
say(before == (s.render.engine, s.render.resolution_x, s.frame_current, len(bpy.data.objects)),
    'leaves the scene as it was')


def fault(name, level, words, do, *args):
    S = scene()
    do(*S)
    v, t = check(*args)
    line = next((q.strip() for q in t.split('\n') if words in q), 'NOT NAMED')
    say(v == level and words in t, '%s (%s): %s' % (name, v, line[:150]))


def picture_node(m, im, to='Base Color'):
    n = m.node_tree.nodes.new('ShaderNodeTexImage')
    n.image = im
    m.node_tree.links.new(n.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs[to])


def missing(s, o, m):
    im = bpy.data.images.new('wood', 8, 8)
    im.source, im.filepath = 'FILE', '//not/there/wood.jpg'
    picture_node(m, im)


def as_gloss(s, o, m):
    im = bpy.data.images.new('gloss', 8, 8)
    im.filepath_raw, im.file_format = tempfile.gettempdir() + '/scene_check_gloss.png', 'PNG'
    im.save()
    im.source = 'FILE'
    im.colorspace_settings.name = 'sRGB'
    picture_node(m, im, 'Roughness')


def driver(s, o, m):
    d = o.driver_add('location', 2).driver
    d.type = 'SCRIPTED'
    d.expression = 'nothing_of_this_name * 2'
    s.frame_set(5)


def history(s, o, m):
    """what a picture shows depends on the one before: a handler that adds up"""
    def add(scene, *_):
        bpy.data.objects['Box'].scale.z += .01
    bpy.app.handlers.frame_change_post.append(add)


fault('missing picture', 'FAIL', 'will be pink', missing)
fault('node without a picture', 'FAIL', 'picture node without a picture', lambda s, o, m: picture_node(m, None))
fault('colour picture used as gloss', 'WARN', 'set Non-Color', as_gloss)
fault('broken driver', 'FAIL', 'broken drivers', driver)
fault('place that is not a number', 'FAIL', 'not a number', lambda s, o, m: (o.animation_data_clear(),
        setattr(o, 'delta_location', (float('nan'), 0, 0))))
fault('pictures depend on their forerunners', 'FAIL', 'comes out differently', history)
bpy.app.handlers.frame_change_post.clear()
fault('two suns', 'WARN', 'double shadows', lambda s, o, m: s.collection.objects.link(
        bpy.data.objects.new('Sun2', bpy.data.lights.new('Sun2', 'SUN'))))
fault('far away', 'WARN', 'reaches further out', lambda s, o, m: setattr(
        bpy.data.objects['Floor'], 'location', (900, 0, 0)))
# a live cloth is named, and it really comes out differently
fault('live cloth', 'FAIL', 'live simulations', lambda s, o, m: o.modifiers.new('c', 'CLOTH'))
fault('right in front of the lens', 'WARN', 'nearest surface to the camera: 5.0 cm', lambda s, o, m: (
        o.animation_data_clear(), setattr(o, 'location', (0, -5.45, 1.6))))
fault('too heavy', 'WARN', 'triangles and', lambda s, o, m: None, '--million', '0.000001')
fault('no camera', 'FAIL', 'no camera', lambda s, o, m: bpy.data.objects.remove(s.camera))
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.stdout.flush()
os._exit(bool(bad))
