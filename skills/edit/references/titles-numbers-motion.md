# Titles, numbers, diagrams and how things move

(M) measured or tested here, (S) the source says so, (J) our judgement, not yet proven in a film. Sizes are shares of the picture, so they hold in 4K.

## Words on the picture

| what | number |
|---|---|
| one element comes in | .3 to .8 s, long soft landing; leaves in half to three quarters of that time (S) |
| several | the next starts when the one before is 30 to 50 % done; words .06 to .12 s apart (S) |
| a landed title | **stands dead still.** Something else may move: the next element, the camera, the world behind |
| to read a line | .5 s + .3 s a word; for older viewers letters / 15 + 1.5 s (six words 3.6 s); what is compared stands together for 2.5 s |
| size | 3 % of the picture height or more, measured where it is smallest; a title 4 to 9 %; at most 6 words a line |
| before a result | .3 to .75 s of stillness, then it lands (S) |
| bounce | position and size may swing a little, colour and transparency never |

**On a phone:** the page `OUT_phone.jpg` of `cuts` shows each shot 360 pixels wide. Every label that cannot be read there is too small. An upright Short: keep words and faces out of the top 15 %, the bottom 22 % and the right 15 %, the app's buttons lie there (read, October 2026).

## How things move (`eases`)

![Where a thing is in 25 pictures of one second, for eight good shapes and three that look machine-made](eases.jpg)

- Everything alive: smoothstep, which is what Blender's keys do by themselves. Recorded people (M): fastest moment 1.3 to 2.5 times the average; a hand needs 1.45 x metres^.57 seconds; sitting down 1.9 to 2.5 s. Twice the way = 1.5 times the time.
- Title, label: `bell 1,3` in .5 to .8 s. Slow camera: `cruise .2,.2`; `needs(way)` gives the seconds that stay below .14 picture widths a second (8.9 s for one width, 10.7 with smoothstep). Shoved things: `slide`. Sign, card: `land`.
- What falls, hangs or hits is computed (`swing`, skill `things`), never eased.
- Never a curve that starts at full speed on a thing with weight, nor `expo.out` at 24 pictures a second: half of the way lies in the first picture (M).
- Starting times: `stagger`, no two gaps alike; what spreads goes by distance: `wave`.
- Overshoot: metal, stone, glass 0 %; paper 3 to 5 %; rubber 15 to 25 %; above 25 % it looks broken (S).
- What hangs on something follows .05 to .15 s later and stops .1 to .2 s later. Before a large move a small one the other way, .1 to .2 s (S).
- An important change is never shown by fading alone; add place or size.

## Numbers and graphs (`graph`)

- One number at a time, the largest thing in the picture, then made visible as a thing. It counts up in 1.2 to 1.6 s, never past its value, and stands. Digits of equal width.
- **The heading says the finding** ("It comes back"), not the subject ("Water level").
- Order: empty axes, 1.4 s, so that one reads what is measured; the data, with a rest at every value; one remark on the point that matters; 2.5 s dead still. One series in colour, the rest grey. Names on the thing, no legend.
- A new scale: everything stands, then marks, curve and numbers shrink together from one function.
- The old belief: first alone, then small and grey with a line through it, the right one in its place (`graph.replace`).
- What shall be SEEN to move goes at least 1.1 % of the picture height, better 3 %; what shall be seen to grow grows fourfold, or a word says how much it is enlarged (S, one viewer).

## Diagrams and places

- A diagram grows: the simplest true picture first, one part more each time the voice names it. What has not been named yet is not there, not even in grey.
- **A causes B:** the line first, then B grows out of its end. One kind of line, one meaning, in the whole film.
- **Two states, one border:** same camera, before and after; the border passes once in 2 s, comes back in 8 to 10 s and stops at 40 %, so that both remain (J).
- **From one place to the next** the camera draws back until both can be seen, then closes in: `between` (skill `camera`).
- **A source stays while its findings are dealt out:** page at the left, a third of it to be seen, one finding for each spoken sentence, at most three (J).
- What was taken out leaves an empty socket or a dashed outline, otherwise one sees a copy.
- A chapter title stands 2 s, then becomes the small chapter sign in ONE movement, drawn anew at every size (J).

## Taking a thing apart

From [anatomy-reveal-skill](https://github.com/annnguyentt/anatomy-reveal-skill) by Ann Nguyen (MIT), slowed down; not used in a film yet.

1. A fact sheet before any shape: real size, how many parts, how it opens; guesses are marked.
2. First the thing works once, then it comes apart, in the order in which one would take it apart on a table.
3. One slider from 0 to 1; every group has its own direction, distance and delay. What lies in front in the direction of travel starts first and goes farther, then nothing passes through anything.
4. Inner parts travel 2 to 6 % of the thing's size, outer ones 6 to 13 %. Hold it until every name was heard; it turns on by 10 to 15 degrees.
5. Build housings as shells. Test for things cutting through things: `sweep` (skill `things`).

## Looks machine-made

Black void with small glowing things, particles, purple-blue gradients, glass cards, cream paper with thin serif letters, three cards in a row, everything centred, everything fading and sliding up, frames and corner marks as decoration. After the first picture name every one that crept in and replace it with something from the subject's own world. **Every adjective becomes a number:** "cinematic" decides nothing; "35 mm, light from the upper left, corners a quarter stop darker" does.

Further sources: guides of [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache 2.0), [motion-design-skill](https://github.com/LottieFiles/motion-design-skill) by LottieFiles (MIT), cards of [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) (Apache 2.0); all in own words.
