# How to find glitches in a film

Written after a film in which a checking program and a look at the finished pictures each found faults that the other one had missed. So you need both.

1 What to look for - 2 before the render: measure - 3 after the render: look - 4 when you have found something - 5 after a correction - 6 which fault, which tool - 7 traps

## The short version

1. **Write down who and what is where**, one line for every place. Most glitches fall out of this list.
2. **Measure before the long render.** Minutes, no graphics card.
3. **Look at the finished film:** first both sides of every cut, then every entrance, exit and fast movement as a row of pictures, then every new or corrected shot large, then faces, hands and things in full size.
4. **After a correction check the shot and both its neighbours again.**
5. **Say what you measured, what you looked at and what is left.** "The numbers are fine" does not mean "the film is fine".

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; K="python $KIT/kit.py run"           # in front of the commands below
```

## 1. What to look for

These glitches have one thing in common: **every single picture looks right.** The fault lies between two pictures, or in what is laid over them. That is why one does not see it while making a shot. Three real ones from a finished film:

| Glitch | What happened | Why it was missed |
|---|---|---|
| **Somebody is missing** | one shot was made anew, with a door large in the middle. Behind it the vehicle was empty for five seconds, between two shots that show six people in it | the maker looked at the door, because the shot was about the door |
| **A thing jumps** | a bag stands at a man's feet, and one picture later at the door | it was put into the shot during a correction, and nobody compared it with the next shot |
| **Words lie over a mouth** | captions cover a lower lip whenever the mouth opens | rendered pictures have no words yet; and the program measured the middle of the mouth, not the open lip |

Of the same kind: somebody changes seats or sides, a thing changes hands, size or colour, a hat is suddenly gone, a door is open and then shut, a vehicle drives the other way, the sun or the weather jumps, the same thing is there twice.

## 2. Before the render: measure

First the list, from the storyboard. It takes five minutes and is needed for everything below:

| Place, shots | People and where they are | Things and where they are | Light |
|---|---|---|---|
| kitchen, s07 to s09 | she at the table, he in the door, the dog under the chair | bag at his feet, cup in her hand | low sun from the left |

Then `shots_measure` and `shots_check` (skill `camera`, page `cuts.md`). Read **every** line and look at the picture before you decide. Most `B` lines are harmless; the empty vehicle and the bag were lines like all others. **It only finds what somebody has taught it.** An empty list is no proof.

Is there a moving preview? Then do section 3 with the preview already now. What you find before the render costs minutes, afterwards hours.

## 3. After the render: look

Use the encoded film (or a preview with words and sound), not the rendered pictures: only there everything is in the picture. Open each page with the Read tool; the pages are just small enough to be seen unscaled, so do not glue several together. Have the list from section 2 beside you, or write it from the first two pages.

**Step 0: the whole film in one picture (a minute).** `$K cutting strip FILM.mp4 look/strip.jpg` (skill `edit`): every column is a moment. Cuts are sharp edges, slow moves are slopes. Look for an edge where no cut belongs, a colour that is different when a place comes back, a black or frozen stretch, a missing shot.

**Step 0b: is it still the film that was approved?** `$K same_film APPROVED_SMALL.mp4 FINAL.mp4 look/same` names seconds that are gone or new, exchanged shots, lighter or darker stretches. Every line that nobody ordered is a question. Same length: `two_versions`, stricter. And `$K film_vs_pictures FILM.mp4 FOLDER`: does the film hold every rendered picture?

### Step 1: both sides of every cut

```bash
$K film_pages FILM.mp4 look/film cuts                          # about a minute; the first line names all cuts with their times
$K film_pages FILM.mp4 look/film cuts --from 0:28 --to 1:05    # only a part
$K film_pages FILM.mp4 look/film every --step 4                # instead, if the film changes softly: compare each picture with the next
```

Go from pair to pair and ask:

1. **Who?** Count the heads in both pictures, also behind windows and in the background. Who is gone, who is new?
2. **What?** Take every loose thing of the left picture (bag, basket, toy, cup) and find it in the right one. Still beside the same person? Same size, colour, all its parts?
3. **Hands:** who holds what, before and after?
4. **Sides:** is everybody still on the same side of each other, and does the vehicle still drive the same way?
5. **State:** doors, lamps, clothes, wet or dry, sun and weather.
6. **Words:** do they touch a face?

**Somebody or something is not in the picture?** Ask what hides them from this side. And compare with the last shot in which they were seen, not only with the neighbour: a thing can jump while it is out of the picture.

**Fault or meant so?** Ask how much time lies between the two pictures. A cut in the middle of a movement or a sentence is the same moment: nothing may move by itself. With a new place or another light time has passed: things may have moved, if a viewer can imagine how. If you cannot tell, write `FAULT?` and look closer in steps 2 and 3.

**Write one line for every cut before you go on**, for example `cut 8 (0:37): all people same; cup same; bag at his feet -> at the door: FAULT`. The lines are a draft, correct them later. A page that is only glanced at always looks fine: the bag was a brown spot 20 pixels wide.

### Step 2: the shots themselves

```bash
$K film_pages FILM.mp4 look/film shots                         # the whole film, one shot in a row, four shots a page
$K film_pages FILM.mp4 look/film shot --at 0:34,0:39 [--n 12]  # six (twelve) large pictures: every new or corrected shot and its two neighbours
$K viewings SHOT.mp4 look/shot7 --subject 0.40,0.35,0.15,0.30@0:02
```

Look for what comes and goes inside the shot. **Something looks wrong?** Look densely before you call it a fault: on six pictures a man seemed to forget his bag, on twelve one saw it being pulled in through the door.

**Every entrance, every exit and every fast movement: a row of pictures, not a still.** Every second or third picture, at least 500 pixels wide. Ask three questions for whoever appears: **Where was he a moment ago, and was there room for him? On which way does he come, and could he walk it? Do his feet stand on the ground, from the first picture to the last?** Nobody comes through something solid, not even as a joke. And a handover, a landing, a thing that opens beside a head: **every** picture of it, in close-up.

### Step 3: pieces in full size

```bash
$K film_pages FILM.mp4 look/film piece --at "0:52.3,0:57.2@0.30,0.68,0.33,0.32; p895,p965@0.20,0.70,0.33,0.30"
```

Every hand that holds something, every face near words, every small thing made by hand, every thing you were not sure about. Right at a cut take picture numbers (`p895,p896`) instead of times.

### Step 4: one picture only, and fresh eyes

`$K one_picture FILM.mp4 --sheet look/one.jpg`: things that are black, missing or doubled for 1/24 of a second. Look at every spot of the sheet. Then a helper who has not worked on the film: [fresh-eyes.md](fresh-eyes.md). Tested: a helper that had only a guide like this one, without the examples, and 37 seconds of an older version found all three glitches of section 1, with 12 pictures in 15 minutes.

Keep the pages with a finding until the user has decided, delete the others.

## 4. When you have found something

1. **Make sure.** Put the two pictures side by side, look at the moment densely, and look up both places in the scripts of the shots. Say so if you are not certain.
2. **Find the cheapest cure:** words are moved, nothing is rendered. A thing: change only **one** shot, the one whose two neighbours are right already; put the thing where they have it, hide it behind somebody, or let one see how it is carried. A missing person: put them back where the neighbours show them. One picture: `mend`.
3. **One fault has siblings.** Search the code for every shot that uses the same movement or thing. Once three of four shots with a wrong hand were corrected; the fourth went out to the public.
4. **Tell the user** in plain words: the time in the film, what one sees, one picture with the spot circled, what the correction costs, what you recommend. Ask once, before the film goes public: most platforms do not let one exchange the file.
5. **If they say "leave it",** write that down beside the film and do not bring it up again.

## 5. After a correction

Two of the three examples above were made by a correction. So for every changed shot: measure it again together with both neighbours (`--only s07,s08,s09`); whatever you put into a shot must come from somewhere and go somewhere; after the render do steps 1 to 3 for this shot in the **finished film**. Only then say "corrected".

**Only a part of a shot was drawn again?** Then there are seams inside the shot. Compare old and new at both ends of the new part, the whole picture and once more only round those who move: about 0.1 of 255 is the same picture, 1.8 was an animal whose legs stood otherwise. Then draw the shot from its beginning.

**What your eyes found and the program did not is the most valuable thing of the day.** Add the rule to the tool, build the same fault into its test, run it: every planted fault must be found, and nothing else. Then let the new rule go over the whole film.

## 6. Which fault, which tool

| Glitch | Before the render | In the finished film |
|---|---|---|
| something goes through something | `sweep` for hinges (`things`), `touch` for people and furniture (`places`); `core/clash.py` of the download `headless-cinema` for parts that cut each other (not for boxes that line up exactly or a small thing completely inside a big one) | hands, sleeves, cloth in full size |
| a hand floats beside what it holds, or stands in the air | distance from palm **and each fingertip** to the surface, picture by picture. "Does she touch the dog?" is not enough: once fingertips were 35 mm inside and a little finger 60 mm above | every grip as a row of pictures |
| somebody stands on a thing that moves, is narrow or bent, and sinks in or floats | put each foot on the real surface, not on a calculated plane; then measure every picture | close-up, every 4th picture |
| something opens or lands within three pictures and passes through a face meanwhile | measure every picture of this stretch, not every sixth | picture by picture |
| a stick, a string, glasses go through a face | look at the **length** of the cut, not the depth: something 2 cm thick can never be deeper than that | full size |
| somebody walks away into the dark and is gone from one picture to the next | let them walk on behind a wall before they are removed | the moment picture by picture |
| black wedges, dotted lines along an edge, squares in the light | `tells`, line `double`: two faces in one plane | only in full size: small they pass for shadows |
| something floats, razor edges, one flat gloss, flat light, wrong size | `tells` | `row`, beside real photos (`look`) |
| glass or water inside out; a dark hole in a body | `tells`, line `shell` | full size |
| a round thing has corners at its outline | `tells`, line `corner` | full size, against a bright background |
| one thing black, unlit or missing in ONE picture | let a thing that comes to rest creep on invisibly | `one_picture`, then `mend` or draw it again |
| something blinks, a part moves in jerks, a bang without a cause, a sudden movement without a sound | | `viewings`, one shot at a time |
| walls crawl | `enough` | `flicker`, `develop --calm` (`look`) |
| camera too fast, blurred background | `shots_check` (column `speed`, lines about blur) | `viewings` |
| black, missing, doubled pictures | a file much smaller than its neighbours | `film_vs_pictures`, `cutting strip` |
| missing texture, surface right in front of the lens | `scene_check` | |
| **everything or much of it has vanished, no error** | main memory: Blender drops shapes silently when little can be reserved. Look at the first picture of every program that starts | `film_pages ... shots` |
| a hole, click or hum in the sound; a sound too late; a sound that runs on after its action | `owners` (`audio`) | `sound_faults`, `sync`, `owners` |
| important words or a gesture in the last .7 s before a cut: the cut swallows them | list of the ends beside the list of the cuts | |
| a shot whose sentence explains something, but only the camera moves | first, middle, last picture side by side: the thing itself must have changed | `like_this`, column "by itself" (`story`) |
| the film stands still, a weak beginning | `rhythm` with the preview (`story`) | `rhythm` |
| a label beside its thing, or on top of another | look every .5 s, in steps of 1 s a collision in passing was missed | pieces in full size |
| a thing does not do its job (a wiper that leaves the water), wrong meaning, wrong feeling | no program | fresh eyes |

**Flashing light:** more than three flashes a second on a quarter of the picture can harm people with epilepsy (WCAG 2.3.1). `like_this` counts "large light changes": two make a flash, so the limit is 6 a second.

## 7. Traps

- **Both pictures of a pair look alike?** Then the page is wrong, not the film perfect. (For your own tools: `ffmpeg -ss T` gives the first picture at or after T; for picture number f take `T = (f - 0.4) / fps`.)
- **Picture numbers:** Blender calls the first picture 1, a film file begins with 0. `film_pages` and `one_picture FILM` count from 0.
- **Small pictures hide small faults.** On a page with pictures 300 pixels wide the bag was nearly invisible, at 600 one can find it, at 1000 one sees it.
- **Measure the right spot.** The lip, not the middle of the mouth. Draw your measured points into some real pictures once and see whether they sit where they should.
- **A warning is not yet a fault, and not yet harmless.** Follow it until you know.
- **"That is meant to be so" is where faults hide.** Whatever is deeper than about 0.10 m in something solid, or faster than about 2 m/s without running or jumping, is looked at as a row of pictures **before** it may be called meant.
- **Edges:** look at the edges of every picture once, and only at them.
- **Do not guess in your report.** "I looked at all 48 cuts, I measured 49 shots, I did not check the sound" is worth more than "everything is clean".
