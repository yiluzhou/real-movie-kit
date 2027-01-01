# From a good still to ten seconds that live, with sound

Learned from the first clip made with these tools: one shot of 240 pictures in an American kitchen, nobody in it, real movement and recorded sound. Numbers are those that looked right there; **(T)** = measured.

1 What lets an empty room live - 2 sound - 3 faults only a row of pictures shows - 4 small things that gave a good still away - 5 order and time - 6 things that swing, loops, several actions in one shot

## 1. What lets an empty room live

A still becomes a shot when something has a **cause** one can hear and see. Without a person in the picture: somebody has just left (door, steps behind it), the draught they made (paper), weather (a cloud leaves the sun), things that run by themselves (clock, fridge), and the one who films (a step, a floorboard). One main event, two or three small ones, never all at once. **Write the time table first: time, picture, sound.**

| what | how it is built | numbers that looked right |
|---|---|---|
| door that somebody pulls shut | an empty at the hinge, one key a picture from a function `door(t)`; or `swing` (skill `things`) | from 48 degrees in 1.05 s, slower at the end, then the tug of 0.15 s that makes the latch catch; a tremble of 0.16 degrees. It opens away from the camera, the camera stands on the side of the lock: the frame hides the gap, a dark box behind it is enough |
| paper in the draught | a chain of 14 points with weight, stiffness and air drag in front of a wall, three side by side, put into shape keys | gust 0.7 m/s for calendar paper of 150 g: lifts 55 mm, falls back after 0.6 s, twice weaker again |
| a thin cloud leaves the sun | keys on the sky texture: `sun_intensity` 0.3 to 1, `sun_size` 2.6 to 0.545 degrees (soft shadows get sharp), strength of the background 1.4 to 1 (a cloud is brighter than blue sky) | 3 seconds; measure the exposure when the sun is out and leave it |
| twigs outside the window | all branches under one empty that sways | 1.4 to 3.4 cm in 1 to 2.5 s; only their soft shadows are seen |
| wall clock | a scanned one taken apart by its loose parts | the red hand jumps within one picture, 13 % too far, back in two; the ticks of the recording on the same picture |
| hand-held camera with one step | 32 cm in 4.7 s along `u^3 (10 - 15u + 6u^2)`, sinks 1 cm on the way, looks a little further left at the end; on top `handheld.recorded` (skill `camera`) | 0.06 picture widths a second |

**Nothing may stand perfectly still:** on the card a thing that comes to rest while no mesh changes can turn black for one picture (T, several times). Let such a page or door creep by half a millimetre, invisibly; `one_picture` (skill `check`) finds the black one.

## 2. Sound

- Real recordings, each placed in the room, and every sound on the picture of its cause: skill `audio`. What moves in the picture steers the sound (how fast the page moves = how loud it rustles).
- **Calculated thumps are a boom** (T): steps on a porch computed by us carried 92 to 95 % of their strength below 200 Hz: heavy on headphones, nothing at all on a phone. Recorded ones lie at 150 to 600 Hz.
- Levels against the hum of the fridge, loudest 50 ms: door +23 dB, steps +14, creak +7, clock +6, paper +4, birds +2.
- What lies under 400 Hz (steps behind a door, a fridge) is not there on a phone; the steps had to get their middle tones back.

## 3. Faults that only the row of pictures showed

- **A grey patch wandered over a drawing on the fridge:** the wavy paper dipped 0.7 mm into the door. A sheet on a wall needs its lowest wave 1 mm in front of it. `tells` finds it now ("dips into").
- **White paper on a white fridge in the shade** flashed as a rectangle when it moved. Put something there that differs in colour from what is behind it.
- **A door that moves but nobody notices it:** seen from the side of the lock it needs 45 degrees, not 30.
- **A thing cut by the edge of the picture at the end of the camera move:** look at the last picture first, then choose lens and height.
- **A brand on a scanned thing** (clock face): find its place from the corners of the photo, paint it out with the grain around it.

## 4. What fresh eyes saw in stills that already "looked like photos"

An agent without any history found 15 points in 16 minutes, all of them right. None was about light, exposure or the big surfaces: those came right from real numbers and photographed materials. **What is left to give a picture away are small things made by hand.** So list them, look at each at full size, and ask how the real one is made.

| gave it away | cure |
|---|---|
| dark hairline along every edge of a scanned chair, "outlined with a pen" | use the scan's line only to know where the edges are, paint it over, show bare pale wood in patches of 2 to 10 mm where hands and the table rub |
| grain running upwards on the long edge of a board | build the board standing (length = local z) and lay it down |
| copies of one pen stroke, only some days crossed out | every stroke with its own angle, bend, pen |
| pure black line between two fridge doors | the light rail and the seal 2 cm behind the gap |
| dark, speckled knife blade in full sun | steel (206, 205, 201), gloss .17 to .33 with streaks along the blade |
| child's drawing too regular | one slow field that shifts all lines by 3 to 5 mm, colouring in changing directions |
| old two-slot outlet as a plain rectangle | face 34 x 28 mm with round sides, slots 8 and 6.5 mm, ground hole 12 mm below |
| cable growing out of a plug; handle without feet; lock plate in one colour; spotless wall | connector and sleeve; feet 27 x 41 mm with a dark joint; patina, rubbed bright round the knob; roller laps, a filled hole, scuffs at chair height, hands round the switch |
| door lands as if damped | it meets the latch 2 degrees before the end, halts 2 pictures, a tug, dead stop, trembles 0.1 degrees |
| soft dark glow round door panels | grime only in the groove itself, 2 to 4 mm wide |
| marks on a wall like pencil lines | smudges, not lines |

A door made of boxes looks like a game at once. The real profile of a panel door, its casing and baseboard, and the grime round the knob made the difference.

## 5. Order and time (T)

Idea and time table; the set; one 4K piece of every hand-made thing; three cameras side by side; a tiny version on the processor (499 x 280, 12 samples, every second picture: 6 s each on 5 threads); rows of pictures; sound; four large stills for fresh eyes; corrections; the small version for the user; 4K. The whole way up to the small version took 80 minutes of an agent's time, without the graphics card.

On an RTX 3090 alone: 1920 x 1080 with 128 samples 10.4 s a picture, 160 samples 12.7 s. Main memory 8.9 GB with surface photos of 4096 pixels, 6.7 GB with 2048 (enough for 1080p), 2.8 GB with 1024. Noise that crawls on calm walls: 48 samples 0.8, 160 samples 0.5 of 255; 4K shrunk to 1080p has four times the samples.

## 6. Things that swing, loops, several actions in one shot

- **What hangs or turns on a hinge** computes itself: `swing` (skill `things`) gives plain keys and the second and speed of every hit for the sound. Hand-made hits come at even times and with equal force; real ones do not. A soft hit is not only quieter, it is duller: half the speed = 5 dB less below 1.2 kHz and 9 dB less above. Example with a lamp and a lid: `workshop.py`.
- **A loop without a seam** (flag, lamp, sea): every movement a function of one angle `2 pi t / length`, only whole multiples (2, 3, 5, 7 times), each part with its own offset. Then place and speed agree at both ends. Something that speeds up: add up the turns, never `speed(t) * t`.
- **Somebody does several things in one shot** (T): first search the recordings for ONE take in which the real one does it all; it has what no join has. Then make the way fit (cut one stride out, bend, stretch by .8 to 1.25), then add what no recording has (look, ears, mouth shut at rest). Before the picture: measure jolts at the seams and what goes through what.
- **Follow at the height of the one who runs** (T): 1.1 m forward in 2.2 s with 50 mm: the picture gets nearer as two meet, and a face that shall not be seen stays above the edge. In the last shot look at where NOBODY is any more.
- **What a whole house taught** (T): walls must reach 4 to 5 cm into each other and into floor and ceiling, or daylight comes through the corners as bright lines; every joint of a floor glints in low sun, so bevels of .16 mm, not .45; a street seen through a door needs a second row of houses behind the first; low sun straight through an open door, exposed for the light on the floor, does more for "filmed" than any surface; people as dark shapes need no face.
- **First person without showing hands** (numbers read in "Backyard POV", 60 s in one take): the body was in view in 4 of 60 seconds; one look down at the own shoes planted in the grass did more for the feeling of a person than anything else. Planted shoes may slide 0.5 mm, not more.
