# Marks by hand, 3D scans, a place built again in true size

Three cases in which the automatic way is not enough, and one project for all of them: **[blender-anything](https://github.com/TiElixir/blender-anything)** by TiElixir (MIT, 3 MB). It is fetched and used as it is; its own pages are good, read them.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" get blender-anything            # shows what it is; --yes after your user's yes
A="$(python "$KIT/kit.py" where blender-anything)/skills/blender-anything"; PY="$(python "$KIT/kit.py" where python)"; S="$A/scripts"
# its pages: $A/SKILL.md, $A/references/scene-config.md (marks), $A/references/scans.md (scans), $A/references/light-and-materials.md
```

Its scripts need numpy, scipy and Pillow (the basic environment has them) and, for `frames.py`, ffmpeg and ffprobe on the search path. Its Blender part (`scripts/blender`) was written for Blender 5.x: in 4.5 LTS use the numbers and build with this kit's own light, surfaces and objects.

## A. Automatic following fails: marks by hand

Plain walls, blur, night, too few spots. One marks 8 to 15 corners in each of 20 to 40 sharp pictures, and a solver finds cameras, walls and points together, each with an error in centimetres.

```bash
"$PY" "$S/frames.py" extract CLIP.mp4 work/frames --fps 4
"$PY" "$S/frames.py" sheet work/frames work/sheet.jpg                         # look, choose sharp pictures that overlap
"$PY" "$S/frames.py" grid  work/frames work/grid.jpg 12 40                    # a ruler over the pictures 12 and 40: read corners
"$PY" "$S/frames.py" crop  work/frames work/near.jpg 12:100,680,620,1280 --scale 3       # magnified, the numbers stay those of the whole picture
"$PY" "$S/solve_scene.py" work/scene.json work/solution.json                  # scene.json = surfaces, points, one known size: see its page
```

Measured on its own example, a courtyard (24 pictures, 61 marked points, truth known): typically 2.1 cm off, 6.6 cm at worst; four minutes on a busy processor.

- A good mark is a real point, small and unmistakable: a corner, a screw, where two edges cross. Not the outline of something round, not a reflection, not a shadow.
- One mark misses by 30 pixels and the rest by 2: it names something else in that picture.
- Points that lie on a wall or on the floor: say so, that holds the whole solve together.
- Tiles, bricks, paving are the best ruler; count the joints twice.

## B. Somebody brings a 3D scan (LiDAR of a phone, photogrammetry)

PLY first; OBJ and LAS too; GLB, FBX, USDZ, STL through its `blender/convert_scan.py`.

```bash
"$PY" "$S/scan.py" prepare scan.ply work/scan                                 # cleans, stands the floor at 0, names walls. LOOK at work/scan/plan.png
"$PY" "$S/scan.py" align work/scan work/solution.json                         # a scan against a solve: where do they disagree?
```

| | LiDAR of a phone | photogrammetry |
|---|---|---|
| real size | yes, about 1 % too small | no: one measured distance (`--known`) |
| walls and corners without any pattern | yes | patchy |
| typical error, wall to wall (its makers' measurement) | 2.2 cm | 1.3 cm with good photos |

- A scan is a check and a ruler, seldom a picture: mirrors become rooms that are not there, glass and furniture are its worst parts. Build flat things flat, from the planes, not from the points.
- Sizes a hundred times too large: the file's units, `--scale .01`. Walls come out as slopes: the up axis, `--up y` or `--up z`.
- The map of a robot vacuum is a good check of a floor plan: cells of 5 cm. It shows where the robot could drive, so furniture at a wall looks like wall.
- Coloured points or a mesh of your own (`scan dense` of this kit) as a shadow catcher or as a reference in Blender: `scan.points(FILE)`.

## C. A filmed room, shop or street is built again in Blender

1. **Measure first, model second.** Cameras from `solve`, `scan` or marks; then `place pick`, `place map`, `place wall` of this kit for everything one needs.
2. **Keep the evidence table.** Every thing in the scene says how one knows its size: *measured* (from two places, with its error), *estimated* (one view, usual size), *guessed* (never filmed). Show it to your user; never call a guess a measurement.
3. Large surfaces first, render, lay the render over the picture of the clip, then the details.
4. Surfaces, objects, wear: skills `things`, `places`; light: skill `light`, `place sun`, `over env`.
5. **Their edits come first:** before a .blend of the user is replaced, compare it with your last version and carry their changes over.
6. Nothing of the home that is private gets into the film: screens, letters, photographs, number plates become neutral ones.

Mostly leaves, rocks, water or people? This method wants corners and flat surfaces. Take `splats` ([places-from-photos.md](places-from-photos.md)) or film it.
