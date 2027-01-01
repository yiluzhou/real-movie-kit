# Figures people like

(T) = learned on our own figures, mostly by being told.

## Design

- **First the real animal**: outline, legs, place of the eyes, how it stands. Then two or three things are made larger: eyes, head, paws. (T) A small furry animal with a bare skin-coloured face and human lids was strange to everybody; with eyes set into the fur, large dark pupils and one bright spot each it was liked.
- **Known by its shadow.** Fill every figure with black, as small as a stamp: can one tell them apart? One colour, one hat, one size for each.
- **Anatomy is not bent for the camera.** Eyes, mouth and legs keep their place on the body in every pose. If the face cannot be seen, the figure turns round or the camera goes somewhere else. (T) A face turned onto the back was noticed at once.
- Eyes: dark pupil, 25 to 40 % of the eye, one highlight that comes from the light of the scene, lids that touch the eyeball; both look at ONE point, near things make them turn inwards a little. White of the eye never pure white.
- Skin, fur and cloth each shine differently; one gloss for all is a plastic toy.
- Show the user **standing, sitting, from the side, angry and happy** on one sheet before anything is built on it.

## Movement

- Order: eyes, head, shoulders, body. The thought comes before the step.
- Before a large move a small one the other way, .1 to .2 s. Ears, tail, hair, skirt follow .05 to .15 s later and stop later.
- Not everybody on the same beat with the same move: a group needs one who is late, one who watches, one who does it wrong.
- **Feet.** A foot that stands stays; list its place picture by picture. Weight over the standing foot: is the middle of the body above the sole?
- Somebody who stands still still breathes, blinks every 3 to 5 s, looks at whoever speaks.
- Faces: brows, lids and mouth change in .2 to .3 s and then stay for .5 s or longer; the brows lead by one picture (read: reference-score). Lids bring the skin around them along.
- A swing takes 2 x pi x root(length / 9.8) seconds, hair and skirts too: .2 m = .9 s. Faster looks like paper, slower like under water.

## Drawn figures (canvas, SVG)

One function draws the figure with everything that can change as a word: `hero(x, y, size, {eyes, mouth, look, turn})`; every scene calls the same one. The places that hold things (hand, mouth, foot) come out of that function as well, otherwise the cup stays behind when the figure leans. Draw one sheet with all faces and poses before the first scene (after motion-skills by iart.ai, MIT).

## Speaking and singing mouths

`mouths WORDS.json SOUND.wav OUT.json --look FACE.mp4`: nine shapes, six are enough. Look at the drawn face with the sound first, then `mouths.drive` sets the keys in Blender. The shape is there .04 to .08 s BEFORE the sound. Long notes keep the mouth open and let it move slightly. Between the lines it closes, otherwise the whole song looks like one word. Cheeks and lids sing too.

## Hands and things

- Solve every grip by hand once: fingers close until they touch, the thing hangs on the hand from that picture on, and is let go in one certain picture.
- Mittens, paws and three fingers are a choice that saves weeks.
- Big heads and short arms: many figures cannot reach their own ears. Test the pose before it gets into the storyboard.

## Tests, before the long render

1. **Things in things**: for each picture, which part of which figure lies inside which other thing, how deep, seen by the camera? Skin against clothing of the same figure is the usual false alarm; a hand in a prop never is.
2. Feet: how far above or under the ground.
3. **Every entrance and exit as a row of six pictures**: where did they come from?
4. `shots_check` (skill `camera`): who is missing after the cut, who changed the side, whose face is covered.
5. Hands, mouths and eyes of every shot at full size. Then the same in the finished film: (T) ten more things were found there which no test had named.

"Meant like this" is a decision of the user, not of the agent: (T) a test had named the fault that viewers found later, and it had been ticked off.
