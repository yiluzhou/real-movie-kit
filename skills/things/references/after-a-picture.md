# Building after a picture

A thing, a figure, a house shall look like THIS drawing or photo. "Nearer" and "nicer" are no instructions; a number for each place is. Tool: `like_picture` (skill `look`).

Method: [reference-score](https://github.com/paseriINU/reference-score) by paseriINU (MIT), who built a figure with it in nine days and wrote down what each step brought; seen through a post by @Jackmudr. **(M)** = measured here with our own tool: on the sample pair of that project it gives 83 and 96 points where the original gives 77 and 95, and it names the same places.

**Only what one may copy**: own drawings, own photos, things one owns, invented figures. No likeness of a living person, no character that belongs to somebody else.

## Order

1. **One picture is the ruler.** Several pictures of "the same" figure usually show different ones; two rulers pull in two directions. The others are for the side, the back, the material.
2. **First the camera.** Same place, same lens, same distance. `camera_from_picture` (skill `camera`) for places; for a figure on plain ground: `like_picture` says "larger 1.03, 21 px right" and WAIT. Nobody touches the thing before that is gone. Otherwise a wrong lens is repaired with a wrong nose.
3. **Grey.** All surfaces one grey: does the outline fit from the front and from the side?
4. **Light as in the picture**: the highlight in an eye or a ball tells where the lamp stands.
5. Then base colours, gloss, small things. **Never paint a shadow into the colour** to get nearer: from every other side it is a dirty spot.
6. At the end two other lights and a side view that nobody compared. What falls apart there was painted, not built.

## The loop

One change, draw it **under a new name**, `like_picture OUT ref.png new.png --file thing.blend --note "what I did"`, look at `sheet.jpg`, next.

- Worst place first, outline before colour.
- WORSE: `--back`, then another way. Never repair on top of a worse version.
- SAME PICTURE: the drawing failed, or the change sits in a material that nobody uses. Turn it to pure green once: if nothing gets green, that is why.
- Two tries without gain: stop turning the same screw. Do the pictures contradict each other? Is the camera right? Is the place cut out wrongly?
- Small things (an eye, a handle) vanish in large places: draw their outline with `--parts`.
- **STOP is a question for the user**, not the end: show the best version beside the picture, say what is still wrong.
- **Never make the ruler softer** to get points: same places, same pictures, or all old versions are measured again.

## What points do not see

- **Depth.** A head pressed flat scored 92 from the front (read). Look from the side, or compare depth (`depth`, skill `footage`).
- Life. A figure can have 95 points and dead eyes.
- Whether the whole is the same person, car, house: lay both side by side and ask somebody who was not there.

## It costs time: how to keep it small (read)

- Draw small and with few samples while building; the final size once.
- Write settled numbers, open faults and the next step into a file after every stage and begin a new conversation with it. In that project 96 % of all tokens went into reading old conversation again.
- Simple work (draw, measure, compare) needs no large model.
- Hair in the fast viewport renderer took nine times as long as in Cycles there: measure before believing.

For heads of invented people: [an-invented-head.md](../../people/references/an-invented-head.md).
