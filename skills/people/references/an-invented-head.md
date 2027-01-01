# The head of an invented person, close up

The rest of the kit says: faces close up do not come out of code. That stays right for films that somebody has to finish this month. But one person has shown in public how far a **still** and short, calm movements can be brought with Blender, free parts and nine days of an agent's work. This page is the digest, for those who want to try. **Everything here is read, nothing was built by us.**

Source: [reference-score](https://github.com/paseriINU/reference-score) by paseriINU (MIT): `docs/recipe.md` (Japanese, 17 chapters), Blender code in `blender/`. **Invented people only.** No likeness of anybody who lives or lived, no photo of a real person as the ruler.

## Parts

| part | what | licence |
|---|---|---|
| head with eyes, teeth, tongue; 253 numbers for the shape, 383 for the expression | [GNM 4](https://huggingface.co/google/gnm-v4) by Google, 166 MB with the body | Apache 2.0 |
| 729 points found in a picture of a face, the same points as in GNM | [GLR](https://huggingface.co/google/glr-v4), small 33 MB, runs on the processor | Apache 2.0 |
| points for each region | `like_picture` | this kit |

Order: points in the picture (turned and shifted a little 20 times, averaged), then camera and shape solved together, held near the average head, then the rest of .5 to 1 mm moved only sideways, never in depth. Reached there: .4 to .8 mm beside the picture. What hair hides cannot be known from one picture.

## Numbers that made the difference

**Skin.** Subsurface "Random Walk (Skin)", weight 1, radius 1.0 / .56 / .355, scale .0019 (1 unit = 1 m). **Two layers of shine**: one sharper (.95 x), one wider (1.35 x) than a roughness of .46, 65 % of the wide one. Pores go 1.4 times into the sharp layer and only .3 times into the wide one: with equal depth in both it looks like wet plastic. Lips smoother, cheeks rougher.

**Eyes.** Five parts: white (never white: .39 / .35 / .36 in linear light), cornea bulging 1.2 mm, index 1.376, iris as a surface of its own behind it, pupil as a hole, a film of tears in the corner. Shadow of the lid on the upper white. Iris darker above than below. For shadow and diffuse rays the cornea has to be see-through, otherwise the iris is black in Cycles. The highlight is a real lamp, never painted.

**Hair.** About 190,000 hairs of .045 mm. Spread evenly they are a helmet. First the large shape, then strands of 2 to 3 mm, 40 % of them sunk in by 1 to 3 mm (the shadow in the gaps is what one sees), one hair in seven leaves its strand, ends at different lengths, 800 loose ones at the outline. Density last.

**Light.** One large soft lamp 28 degrees to the side and 24 up, a weak pale surrounding; lit side 1.2 times the other for a friendly face (6 times is a horror film). Then two other lights, to find what was painted.

**Body.** "The arm is strange": measure. Hand to forearm about .75, width of the shoulders 35 cm at 1.55 m. Out of proportion beats every texture.

**Movement.** Brows lead by one or two pictures; an expression comes in .2 to .3 s and stays; parts of a bow start .03 to .07 s apart; the middle of the body stays above the soles (80 % of the first walk did not); hair swings with the length it hangs, root(9.8 / metres) / 6.28 times a second.

## When not

A talking close-up, a real person, a series with many faces, a date next week. Then: film somebody, tell it without the face, or skill `ai-video`.
