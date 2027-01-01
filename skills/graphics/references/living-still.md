# A living still: fixed camera, one large picture, layers that move

One good picture, a camera on a tripod, and only what would really move: rain, a flag, lantern light, mist, a reflection, one person. Ten seconds that can run for ever. Cheap, calm, strong as an opening, a background for a voice, a loop behind music.

After [AI-Video-Workflow](https://github.com/mizunoreisuke/AI-Video-Workflow) by mizunoreisuke (MIT): its order of work and its checks, in our own words. Its film, a palace gate in the snow, was not remade here: this page is read and craft, not measured.

## Where the picture comes from

| source | note |
|---|---|
| a render of your own | best: the layers come separately, with true depth. Render the empty place once in twice the final width |
| a photo of your own | `photo3d` (skill `footage`) if the camera shall move a few centimetres; otherwise cut the layers out |
| a drawing | fine; then everything that moves is drawn too |
| an image model | ask the user first; say so when publishing. Made in pieces it has seams: look at every one at full size. Enlarged is not detailed: call it what it is |

## Order of work

1. **Describe the shot in 100 words** and let the user say yes: place, hour, weather, where the camera stands, what moves and why, what happens at second 4, how it ends.
2. **One finished still**, with everything in it. Second yes.
3. **The empty place**: the same picture without people, rain, smoke, flames. It is the ground and is never bent.
4. **List what moves, each with its cause**: wind from the left moves flag, smoke and snow together, the light ones first and farther. What has no cause stands still.
5. **Layers from back to front**: sky, far, ground, things, people, what falls in front of them, what hangs near the camera. A layer that goes behind something needs a mask with the true edge.
6. A person only if the story needs one; standing is allowed. Somebody who walks: recorded movement (`moves`, skill `people`), rendered with the same camera and light, feet on the ground.
7. One colour step over everything at the end, then grain. Never sharpen afterwards.
8. Sound: what one sees moving is heard, from its side and its distance.

## How each thing moves

| thing | how |
|---|---|
| rain, snow | three depths: near ones large, fast, few; far ones a veil. Nothing in front of the camera without a beginning and an end. Under a roof it does not rain |
| puddles | a ring only where a drop lands, .5 to 1 s, flat at a flat angle; the reflection breaks there and closes again |
| flags, cloth, branches | fixed where they are held, most movement at the free end, each a little late; two slow swings that never fit together, not one sine |
| hanging lamps | swing once in 2 x pi x root(length / 9.8): .5 m = 1.4 s, 1 m = 2 s; the light on the wall moves with them |
| flames | brightness 4 to 8 times a second by a few percent, never on and off; the surroundings follow more weakly |
| mist, smoke | two or three soft layers at different slow speeds; it goes behind things |
| people who stand | breath 12 to 16 a minute, weight from foot to foot every 5 to 10 s, a look |

Bending the whole still to fake movement is seen at once: walls swim.

## A loop without a seam

Everything repeats exactly after the length of the film L: swings take whole numbers of turns in L; falling things come back at the place where they left; noise walks on a circle, `noise(x + r cos(2 pi t / L), r sin(2 pi t / L))`. The last picture is the one BEFORE the first. Test: put the film twice behind itself and look at the joint; sound: `cutting loop` (skill `edit`).

```js
// studio/flat.js: 90 flakes, each at its own depth, back where it began after L seconds
for (let i = 0; i < 90; i++) {
  const deep = chance(i), turns = 1 + Math.round(2 * deep);                 // whole turns: no seam
  const u = (chance(i + 500) + (turns * t) / L) % 1;
  const x = W * chance(i + 900) + 30 * deep * Math.sin(2 * Math.PI * (t / L + chance(i)));
  c.globalAlpha = .35 + .5 * deep;
  c.beginPath(); c.arc(x, -20 + (H + 40) * u, 1.5 + 4 * deep, 0, 7); c.fill();
}
```

## Look before it goes out

- The still first, at full size, every quarter: melted patterns, window bars that do not meet, the same stone five times, writing that is none.
- Edges of every layer: a light rim means the wrong ground colour; cut one pixel deeper.
- `viewings` (skill `check`), subject = the thing that moves; then only the background: does a wall breathe?
- Feet: a standing foot stays within one pixel.
- First and last picture one over the other (`takes changed`, skill `start`).
- Sixty pictures a second are only worth it when they are drawn: doubled ones are seen as stutter.
