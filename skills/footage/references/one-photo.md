# One photo as a place

`photo3d` (MoGe-3, Microsoft Research) says how far away everything in ONE photo is, in metres, which lens took it, where the floor lies and how high the camera stood. `photo_in_blender` puts the photo into Blender as a relief in true size. Needs the environment `torch`, the download `moge` and an NVIDIA card (3 GB).

| you want | do |
|---|---|
| **a photo that lives:** the camera really moves some centimetres in a photograph, near things pass before far ones | `read`, `layers`, then `photo_in_blender` |
| up, ground and metres for a solved clip, without reading pixels by hand | `photo3d place CAMERA.json PLACE.json --t 5 --known x1,y1,x2,y2,METRES` |
| a set after a photo: the photo stands there as a grey relief, to build after it | `pb.load(FOLDER)`, `pb.grey(p)` |
| to measure in a photo: distances, height of a table | `page.jpg` of `read`: a grid of one metre on the floor, a person of 1.75 m, flat things with their height |

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; K="python $KIT/kit.py run"; python "$KIT/kit.py" get env-torch moge        # sizes and licences; --yes after your user's yes
$K photo3d read PHOTO.jpg --out work [--lens 26] [--known 410,300,410,980,2.03]      # work/PHOTO/page.jpg: LOOK AT IT
$K photo3d layers work/PHOTO --move .10 --width 3840                                 # cuts and paints; says how wide the uncovered strips get
$K photo_in_blender -- work/PHOTO frames --go 0.02,0.10,0 --seconds 7                # to the right, forward, up. About 2 s a picture in 4K
```

20 to 30 s to start (the very first time 90), then 1 to 4 s a photo: give several photos to one start.

## How exact is it?

Four scenes of ours whose distances are known:

| scene | lens: guessed (true) | shape: half of the picture within | nine tenths within | size, lens told | camera height, lens told (true) | tilt (true) |
|---|---|---|---|---|---|---|
| kitchen | 22.6 (30) mm | 1.4 % | 4.6 % | x 1.07 | 1.40 (1.34) m | 9.2 (9.0) degrees |
| workshop | 24.5 (28) | .8 % | 2.8 % | x .93 | 1.41 (1.52) | 6.2 (6.2) |
| garden | 22.6 (28) | 2.4 % | 8.2 % | x 1.26 | 1.86 (1.60) | 5.8 (6.5) |
| street from a roof | 22.8 (25) | 2.6 % | 5.7 % | x 1.01 | 15.2 (15.6) | 14.9 (15.5) |

- **The shape is excellent,** thin things too (leaves, the arms of a chandelier).
- **It always guessed the lens too wide,** by 9 to 25 %: tell it with `--lens` (phone 24 to 28; it stands in the photo's data). The tool then stretches what the net saw; telling the net itself made the shape three times worse.
- **The size may be off by a quarter:** give one `--known` length (door 2.03 m high, outlet plate .114, letter sheet .279, kitchen counter .91), and a LONG one, a quarter of the picture or more: with an outlet plate (83 pixels) everything came out 4 % too short.
- **`photo3d place` on a solved clip,** one minute, nothing clicked: camera 1.40 m high (true 1.35), tilt 9.3 degrees (9.0), way of the camera 4 % too long. With `place set` by hand: within 1 %. So `photo3d place` to begin at once, by hand when a thing has to stand on a table for minutes.
- These scenes are computed ones. On real photos (living room, street, restaurant) only the look could be judged: right.

## A photo that lives: rules

- `layers` says how wide the strips are that the move uncovers. Up to 40 pixels in 4K they stay clean, above 80 the paint shows. Rule of thumb: travel at most a twentieth of the distance to the nearest thing.
- The photo has to be as large as the film: 3840 pixels wide for 4K. A small photo stays soft.
- People and water stand still: choose photos without them, or keep it to 3 or 4 seconds.
- Two or three seconds are enough to tell a viewer "this is a real place". Slow start and end are built in. `--hand` for a held camera, `--look .5,.6` keeps one spot in the middle while the camera goes round it.
- Whose photo is it? CC0, CC BY, public domain or your user's own ([free-footage.md](free-footage.md)). A real person's photo: do not make them do or be something they were not.

## Licence

Code MIT. **The trained file is CC BY-NC-SA 4.0 (since December 2026): only for films that earn nothing,** and the description of the film names it: "Depth from photographs: MoGe-3, Microsoft Research". Copies of the same file elsewhere still say MIT; the makers' page counts. A freer replacement, read and not tested: the metric model of Depth Anything 3 (Apache 2.0), which wants the lens told.

## What goes wrong

| sign | cause | cure |
|---|---|---|
| NO FLOOR FOUND | the photo shows too little of it | another photo; for a clip another `--t` |
| `they do not agree` after `--known` | one end was read beside the edge, on something behind it | read both ends ON the thing |
| `THEY DO NOT AGREE` from `place` | wrong lens in the solve, or a scene that the net misreads | `place lens`, then solve again |
| `without fine detail (flex_gemm missing ...)` | that package is not there, or triton-windows is newer than 3.7.1.post27 | the exact versions of `kit.py get env-torch` |
| thin things fray in the film | the move is too long for this photo | smaller `--go`, `layers` again with that `--move` |
