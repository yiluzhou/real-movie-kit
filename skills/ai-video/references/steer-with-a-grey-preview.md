# A grey preview steers the model

The strongest way to keep a generator in hand is to show it the shot. Your 3D scene decides camera, sizes, timing and who stands where; the model only paints surfaces, skin, hair and light on it. *Read on the makers' pages and put together here; the depth recipe was checked on a picture of ours, no model was run.*

## Three ways, from loose to tight

| way | what you give | what stays yours | when |
|---|---|---|---|
| **first and last picture** | two finished stills of your set (rendered, or made with an image model over your render) | the beginning, the end, the light | short, simple moves; one person turns the head |
| **a guide video**: depth, edges or pose | a control film made from the scene, the same length and size | camera and shape in every picture | anything that has to fit between your own shots |
| **a grey layout video** ("layout to render") plus the first picture as it shall look | the grey model itself, moving | camera, places, sizes, rough movement | the nearest thing to "finish my preview" |

Combine the first picture with either guide: the guide holds the camera, the picture holds the look.

## 1. Make the preview

1. Build the set rough but **in true size**, with a real lens and the real height of the camera (skill `start`). People as simple bodies, better as walking figures (skill `people`): pose guides read the joints from them.
2. `python "$KIT/kit.py" run clay -P build.py -- OUT --move` gives the grey film. For a layout guide give things different greys or plain colours: a white wall, a dark coat.
3. **Count pictures as the model wants them:** LTX: 8 x n + 1 (97, 121, 193) at 24 a second. Wan2.2-Fun: 81 at 16 a second. Kandinsky: 5 s. Plan the shot for that length and use its middle.
4. **Sizes:** LTX in steps of 64 (1920 x 1088; 3840 x 2176 for 4K, cut to 2160 afterwards). Wan2.2 5B 1280 x 704. Crop, never squeeze.
5. Calm moves only: one direction, no whip, no roll. Everything that the camera does too fast the model fills with mush.

## 2. Depth: near is bright

Depth guides expect near = bright, far = dark, falling like 1 / distance, **with the same scale in every picture**. If each picture is scaled by itself, the whole set breathes. Out of a shot that was kept as pure light (`render_film --light`, 8 samples are enough, distance has no noise):

```python
import glob, sys, cv2, numpy as np
sys.path.insert(0, KIT + "/lib"); import moviekit, develop           # develop.read gives light, distance, soft-edged distance
F = sorted(glob.glob("LIGHT/f*.exr"))
Z = [np.minimum(develop.read(p)[1], 1e4) for p in F]
near = min(float(np.percentile(z, 1)) for z in Z); far = max(float(np.percentile(z[z < 1e4], 99)) for z in Z)      # one scale for the whole shot
for k, z in enumerate(Z):
    v = (1 / np.maximum(z, near) - 1 / far) / (1 / near - 1 / far)
    cv2.imwrite("DEPTH/%04d.png" % (k + 1), (np.clip(v, 0, 1) * 255 + .5).astype(np.uint8))
```

Then a film without loss of edges: `ffmpeg -framerate 24 -i DEPTH/%04d.png -c:v libx264 -crf 8 -pix_fmt yuv420p depth.mp4`. Look at it: the person must stand out from the wall behind. If everything near is white, raise `near`.

- **Edges** (Canny, straight lines) hold furniture and architecture, and force faces into the shape of your dummy: for rooms yes, for people no.
- **Pose** holds the body and leaves face and clothes free: for people yes. The model's own programs read it out of any clear film of a person, also out of a rendered one.
- **Strength:** start at the makers' value; if the result looks like painted plastic, the guide is too strong or too detailed: blur the depth a little, lower the strength, or let it act only in the first half of the steps.

## 3. The first picture decides the look

Make it from your own render when you can: then light, colours and place are those of your film. Two ways: a finished still of the shot (`render_film --frames 1`), or the still repainted by an image model with the same depth as a guide. Check it like a photo (`ruler`, `greens`, skill `look`) before any video is made from it: every fault in it is in every picture afterwards.

## 4. Putting the result back

- **Only the part you needed.** A generated person in your sharp, built room looks better than a generated room: cut the person out ([filmed-person.md](../../footage/references/filmed-person.md)) and lay them over your shot (`over`, skill `footage`). The camera fits, because both come from the same preview.
- **Sharpness:** a 720p clip in a 4K film is soft. Let it fill half of the width, or make the whole shot a soft medium.
- **Colour:** `cutting colour` (skill `edit`) gives it the colours of a neighbouring shot.
- **Grain last**, one grain over everything (`develop --camera`, `old_camera`).
- LTX can take and give light as EXR (`--hdr`), so a generated shot can be developed with the others. *Read, not tried.*

## 5. Does it still follow?

Lay the grey film half transparent over the result at the first, middle and last picture. A drift of more than 2 % of the width shows at the cut. Then the table "Checking a generated clip" in [SKILL.md](../SKILL.md).
