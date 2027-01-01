# A filmed person in a place of ours

**Read on 2026-12-29, nothing of it tried.** No tool of this kit does this yet. The page says what exists, what its makers measured, and what to ask your user before anybody films. Numbers in this page are the makers' own unless it says otherwise.

Why it matters: faces and hands from near cannot be made by code. A phone can film them in front of any ordinary wall, and new programs cut the person out, hair included, without a green screen.

## The parts

| for | take first | licence | size, speed |
|---|---|---|---|
| the outline of a person through the clip, hair included | [MatAnyone-E](https://github.com/Shuyun-Wang/MatAnyone-E) | S-Lab 1.0: non-commercial, code and weights | 126 MB; on an RTX 3090 4K at 5.7 pictures a second with 6.1 GB, 1080p at 19.8 with 1.6 GB |
| the first mask: one click on the person | [SAM 2.1](https://github.com/facebookresearch/sam2) | Apache 2.0 | *Tiny* 156 MB. In a comparison by EffectCraft on made-up clips as good as *Large* (898 MB), which lost a thing that left and came back |
| the old wall's colour out of hair and edges | [PyMatting](https://github.com/pymatting/pymatting) | MIT | .1 MB, processor |
| clean colours without an empty picture, worse hair | [Robust Video Matting](https://github.com/PeterL1n/RobustVideoMatting) | GPL-3.0 | 108 MB |

- MatAnyone-E needs the mask of the FIRST picture only and works on the full 4K picture. Do not install it with pip (its list asks for packages it never uses); put its folder on the Python path. Write your own loop round its `step()`: its script holds the whole clip in memory (10 s of 4K = 17 GB) and saves 8 bit.
- **It gives the outline, not clean colours.** What it calls foreground is the filmed picture over green. Use only the mask.
- Programs that look at every picture for itself (BiRefNet, ViTMatte, BEN2) tremble in a film: good for a still or for the first mask.
- What the person holds must be inside the first mask, otherwise it is lost.
- Nobody has measured fast hands and movement blur: test that first.

## The colours at the edge: film the empty place

With C = filmed picture, a = mask, B = the empty place, L = our finished picture, **all in linear light, before the film look:**

- the person into our place: `F = (C - (1 - a) B) / a`, then `a F + (1 - a) L`
- one of our things BEHIND the person in the real room: `C + (1 - a)(L - B)`. No colour of the person is needed, and where L and B are equal the film stays untouched.

Without an empty picture PyMatting guesses F and B.

## Before they film

The list for the one who films: [how-to-film.md](how-to-film.md), last part but one. The two points that cannot be repaired later: **three seconds of the empty place first**, and **the light from the same side and as soft or hard as in the place where the person shall stand**. Programs that change the light of a clip afterwards exist ([resources/footage.md](../../../resources/footage.md)), none tried.

## In our picture

- The cut-out throws no shadow: let the mask, as a card, throw one.
- Camera: a phone that stood still gives a camera that stands still; lens and height from `photo3d read` of one picture or `place`.
- **What stands in front of our thing?** Not a distance for every pixel: the best programs are 15 to 20 cm off at 3 m, and one of their points covers 4 pixels of a 4K picture. One answer for each real thing instead: SAM 2.1 follows it through the clip, its foot point on the solved floor says how far away it is; changed only when the difference is clear, so that nothing flickers.
- **First exam before any real clip:** one of our own 3D people, rendered with its true mask over a photo of a wall, then compared. It tests the way and the colours, not real hair.

## The other way round: a filmed movement for a 3D person

Also read only. [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) (Meta; SAM licence: films allowed) finds body, feet and both hands in single photos. Its weights, 2.8 GB, lie under the same licence without an account at Comfy-Org; ComfyUI runs it on Windows and writes BVH.

- It knows no picture before the present one, so it trembles: 5 to 15 cm at hands and feet. Smooth forwards and backwards, throw out pictures in which a bone changes its length, hold the foot on the floor while it stands.
- Meta's own program forgets to store the improved fingers (issue 139 there); ComfyUI's version stores them.
- Film upright: a hand smaller than about 71 pixels is not looked at closely. Whole body with feet, no wide clothes, one second of standing straight at the start. One lens for the whole clip.
- What is missing for our people (skill `people`): a converter that takes 15 finger turns for each hand.
