# What a viewer's sentence means, and how to find its cause

A note says what somebody **felt**, not what is wrong. "There are strange squares in the light" was a floor at the same height as its foundation. "It looks dirty" was a texture seen from too near. So: go to the same second, play the same movement, look, and only then search. The table begins with the question to ask the picture.

Learned from our own films and from [short-film-craft](https://github.com/BradenHartsell/short-film-craft) by Braden Hartsell (MIT): the four kinds of "too bright", the five kinds of "blurry", and one light at a time come from there.

## Too bright, too dark, flat

| somebody says | first look at | causes, most likely first | tool |
|---|---|---|---|
| "too bright", "too white" | are the brightest places white without any detail, or is everything milky? | **one** light on **one** surface. Burnt out: lower that light. Milky: blacks are grey, take away haze, fill light, glow. Pale colour: strong colours turn pastel when very bright, start with a darker surface. Glare: a smooth thing mirrors a large light, move or shrink it | `lights_apart --at x,y,w,h` says which light it is |
| "I see nothing", "gloomy" | is the thing that matters lit at all? | the meter was fooled by a window; light comes from behind; screen of a phone in daylight | `real_light ... meter`, one more light only on what matters |
| "flat", "like an advertisement", "like 3D" | can you point to where the light comes from? | no main light, sky too strong, no light from below | `real_light ... ball`, `tells` |
| "the colours are wrong" | skin, grass and sky beside a photo | greens a third too strong; lamp light and daylight mixed without intention | `greens`, `ruler` |

Never darken or brighten the whole picture as a first answer: it makes the shot dull and leaves the cause.

## Blurry, unsharp

Ask in this order, the first two are not your picture at all:

1. Which file did they watch? A small copy on a large screen is soft.
2. Was the preview drawn small and stretched?
3. Too few samples, smeared by the noise filter: fine texture gone, walls like water colour (`enough`).
4. Depth of field: the focus lies on the wrong thing, the stop is too open.
5. Motion blur or a low bit rate in quick movement.

## Too fast, too slow, boring

| somebody says | it mostly means | cure |
|---|---|---|
| "too fast" | there was no time to **understand**, not that things move quickly | longer stand before the cut, one thing at a time, words stay .5 s + .3 s a word |
| "I got lost" | the next shot began somewhere else without a hint | the same thing in both shots, keep the side, `shots_check`, `cuts` |
| "boring", "long" | nothing new for 10 to 15 seconds | `rhythm` shows where; cut, or let something happen |
| "like slides" | everything stops before something else begins | movements overlap, one leads to the next |
| "restless" | the camera turns faster than .14 picture widths a second, or two things move at once | `cam` speed in `shots_check`, one move a shot |

## Something is strange

| somebody says | look at a row of pictures of | causes |
|---|---|---|
| "it floats" | every place where two things touch | not sunk in by half a millimetre, no contact shadow |
| "the hand looks wrong" | the whole grip, picture by picture | the hand does not reach, goes through, or closes around nothing |
| "something flashed" | the second before and after, every picture | one black or missing picture, a lamp that dropped out (`viewings`, `mend`) |
| "it goes through" | the path, not the end of the movement; the thing **beside** it, too | a swinging door, a sign, a bag (`sweep`, `touch`) |
| "the sound is late" | the picture of the hit and the sound's first loud moment | measure the finished film (`sync`), not the plan |
| "it looks fake, I don't know why" | three real photos of such a place | choose three differences: one shape, one surface, one light; change one at a time (`row`) |

## Working with notes

- Say the note back in one sentence with its second: "at 0:12 the cup floats". If they nod, search.
- Show choices as pictures, never as words: two or three versions of the same second, small, side by side (`takes` makes a page to tap on).
- A correction that makes it worse is taken back. Do not push the same cure harder, look for another cause.
- One note has siblings: search the whole film for the same fault and say what else was corrected.
- Collect notes, answer with **one** new version. Say what changed, what was checked, and what was not.
- "This is perfect" is a note, too: lock that shot, keep its pictures, compare later versions with it (`same_film`).
- Money, publishing, story and title belong to the user. Small matters of craft are yours: decide, and say what you decided.
