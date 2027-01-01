"""A part with exact dimensions for Blender (STL) and for CAD programs (STEP): a lens barrel with six screw holes.

    python kit.py run cadquery_part OUT_FOLDER

For machines, tools, housings, laboratory parts: what has a drawing with numbers is exact in CadQuery (Apache 2.0) and
guesswork when modelled by hand. It works in millimetres; in Blender

    bpy.ops.wm.stl_import(filepath="OUT_FOLDER/barrel.stl", global_scale=.001)        # gives metres

Smaller tolerance numbers = rounder curves and more faces. Round every edge a little (.chamfer, .fillet): it catches the
light. Tested with CadQuery 2.8.0 and Blender 4.5.18.
"""

# kit: runs=optics card=no from=cadquery

import os, sys
import cadquery as cq

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
part = (cq.Workplane('XY')
        .circle(20).circle(16).extrude(30)                                  # tube: outside 40 mm, inside 32 mm, 30 mm long
        .faces('>Z').workplane().polarArray(18, 0, 360, 6).hole(1.5, 6)     # six holes, 1.5 mm wide and 6 mm deep
        .edges('%CIRCLE').chamfer(.2))                                      # every round edge broken: it catches the light
assert part.val().isValid()
cq.exporters.export(part, os.path.join(out, 'barrel.stl'), tolerance=.02, angularTolerance=.1)
cq.exporters.export(part, os.path.join(out, 'barrel.step'))
print('volume %.1f mm3, written to %s' % (part.val().Volume(), out))
