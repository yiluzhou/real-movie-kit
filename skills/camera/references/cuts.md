# Cuts, continuity, and the checker that needs no rendering

**(T)** = happened or was measured in our own films.

1 Seven questions at every cut - 2 the checker - 3 a new place in the film - 4 after a correction: which shots again

## 1. Seven questions at every cut

Go through all pairs of pictures, then once through the whole story. (M) = `shots_check` measures it.

1. **Place:** do door, window, seat, road lie where they lay? Does the camera stay on its side of two people or of the road? (M: who changes sides)
2. **People:** is everybody still there who sits in this room, also at the back and behind windows? (M: empty places. In a newly made shot six people had vanished for five seconds, because the shot was about the door in front of them)
3. **Things:** who holds what? Put it down before both hands are needed. A thing keeps its size. What stands on the ground stays where it stood: in a finished film a bag stood at a man's feet in one picture and at the door in the next. (M: things in a hand, loose things beside somebody)
4. **Clothes and marks:** hat, bandage, wet fur, dirt: they stay, or they go in a way one has seen.
5. **Who knows what:** nobody looks at, fears or greets something they cannot know of yet.
6. **Time and sound:** same daylight, same weather; a vehicle comes and goes in the picture; one hears it a moment before one sees it. (M: sun, direction)
7. **Promise and reward:** what is shown big will be used later; what comes at the end was seen before.

Craft: between neighbouring shots of the same subject change size by a third or more, or the angle by 30 degrees and more; otherwise the cut looks like a jump. (M: same size, camera less than 25 degrees further on)

## 2. The checker

`shots_measure` poses every shot in Blender and writes camera, heads, faces, mouths, held and loose things and sun into a file; `shots_check` reads it. Nothing is rendered, no graphics card, nothing is written into the film. 37 shots with ten figures: 5 minutes, 3.7 GB, the one serious fault first (T).

```bash
python "$KIT/kit.py" run shots_measure FILM.blend -- --out shots.json --who "Anna=Anna_rig:head,Ben=Ben_rig:head" --props "bag=Bag,cup=Cup"
python "$KIT/kit.py" run shots_check shots.json --sheet cuts.jpg [--film preview.mp4] [--text 0.13]
```

- The cuts of a `.blend` are **timeline markers with cameras** (marker, Bind Camera to Markers), named `s07@kitchen`: shot and place. Films that are built by script call `shots_measure.Film` themselves, see its head.
- **When:** as soon as all shots exist, before the first test pictures; after every correction with `--only` for the shot and its neighbours.
- **The sheet** shows the last and the first picture of every cut side by side, a whole film on one page. Look at it even without findings.
- `A` very likely a fault, `B` look at it, `C` taste (`--all`). Known harmless ones: somebody who pops up out of a hiding place (covered at first), people who have really changed seats, somebody half behind a door post.
- `--text 0.13`: the lowest 13 % belong to captions. **Words over a mouth:** first try to set this one line lower; captions are laid over finished pictures, so nothing is rendered again.
- A camera that drives along with a vehicle is measured against the vehicle, not against the ground ("drives along"); the background may rush past.
- **Beside a render** give `--mem 6`, a hard limit: Blender then fails instead of taking memory from the others. Hide heavy scenery for the measuring; faces hidden by scenery are then not found.
- After the render `film_pages FILM.mp4 OUT cuts` shows both sides of every cut of any film; how to go through them: `find-glitches.md` in the skill `check`.

## 3. A new place in the film (craft)

- First shot of a place: wide enough to see doors, windows and who is where, or one telling detail and the wide shot directly after it.
- Write **one line for each place**: who and what is where, where the light comes from, which side of the road or table the camera stays on. The same line is used for every shot that returns.
- The last picture of one shot and the first of the next share one thing: a movement, a look, a shape, a sound that starts before the cut.

## 4. After a correction: which shots again

**Measured is not seen.** Four corrected shots were once called right from their numbers; in the finished film, at full size, two small faults were still there (T). So after the render: six pictures of every corrected shot from the finished film, faces and things at full size, and the pair of pictures at both of its cuts. Only then say "right".

| Mark | When | Do |
|---|---|---|
| KEEP | nothing that this shot uses has changed | nothing |
| LOOK | shared code or a shared thing has changed, perhaps invisibly | one test picture beside the finished one, then KEEP or AGAIN |
| AGAIN | action, camera, somebody in the picture, a thing, or a neighbour now contradicts it | all its pictures away, render the whole shot |

Write it down after every round, one line a shot, in the PLAN.md of the film. Every AGAIN gets a reason and a **mark by which one recognises the new version** ("s08: five heads in the windows"). A thing that was put into one shot must come from somewhere and go somewhere: it must fit the neighbours. A change in one shot does not mean that all later ones have to be made again; a change in shared building code means LOOK for all of them.
