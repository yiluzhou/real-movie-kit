---
name: story
description: Plans, writes and reviews the story of a short film - how it opens, what each shot is for, how much may be spoken, where it stands still, how it ends. Use when a film has to be planned or written, when a cut is "boring", "confusing" or "feels like slides", when a narration sounds written by a machine, when a hard subject has to be explained to lay people, when several films shall share one look, or when somebody says "make it like this one" - takes a liked film apart into shot lengths, camera moves, light and tempo. Shows what the first seconds say without sound and where viewers leave.
---

# Story

Real-looking pictures carry nobody through three minutes. What does: **one question that is open from the start**, **one thing per shot**, and **something different after every shot**. All of it can be tested on a grey preview, in minutes, before anything expensive is drawn.

The brief (six questions and five lines) comes first and stands in the skill `start`: [SKILL.md](../start/SKILL.md), section 2. This skill goes on from there.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show rhythm          # the manual of a tool; run NAME ... starts it
```

## Order of work, with its gates

1. **Idea:** write twelve, cross out what anybody would propose, then three really different stories in two sentences each. Recommend one. [references/planning.md](references/planning.md).
2. **One rule that everything follows**, one sentence ("where the light is, there is the dog"). Broken once, at the end.
3. **Table of shots** with one column "what is different afterwards". A row one can remove without losing the story goes out.
4. **Words first, then voice and music, then pictures**: they take their length from the sound. Words through `plain_voice`, then aloud, then retold by somebody who knows nothing. *Gate 1: listen.*
5. **Reference stills** of every person, place and light, and a list of what must NOT appear. *Gate 2: the user says yes.*
6. Grey model of the whole film, in motion, with the sound: `rhythm` and `camera_path` on it. *Gate 3: the user watches it.*
7. Finished shots in small batches, looked at after every four or five; a faulty one is made again at once.

## Which tool

| you want | use |
|---|---|
| the first seconds as a silent viewer sees them; stretches without anything new; where viewers leave | `rhythm` |
| to take a film apart: shot lengths, camera, what moves by itself, light, colours, tempo, flashing | `like_this` |
| every camera move inside a shot with its times; a sheet with one line per shot | `camera_path` |
| sentences that sound written by a machine, or too long for the ear | `plain_voice` |
| to speak the text with one voice; to place a voice in a room | skill `audio` |
| recap and key points; titles; graphs | skill `edit` |

## Structure of three to seven minutes

| part | length | its job |
|---|---|---|
| opening | 35 to 45 s, about four shots | why this matters, and to whom: a person, a danger, a riddle, before the subject itself; the title over the first picture |
| story | the main part | one line of events, one main place, one light |
| recap | 25 to 45 s | the whole story in five to seven sentences over the best shots (explaining films) |
| key points | 15 to 25 s | three points; each appears when the voice says it |

A short film without words (under a minute) needs only: where and who, one change, one picture that stays.

**The first three seconds, without sound.** Lists on the net play the beginning silently and small. From `OUT_opening.jpg` alone: who or what is it about? What does one want to see next? If a stranger would not stay, change the first picture, not the text.

- The first picture is bright enough to read, with the hero large in it, already moving. No fade in from black, no empty landscape, no greeting.
- **One** question is open from the start and is answered in the last third.
- Exception: a quiet film may give four to five seconds of picture and sound before the first word.

**Keep them.** Something new to see, hear or understand every 5 to 8 s in a quick film, every 10 to 15 s in a calm one. One single turn, where it is strongest. Before and after the one important change .4 to 1.2 s in which nothing moves.

## One shot, one thing

- One slow camera move, one action, one sentence. Three things in ten seconds look like flicker.
- Speech fills two thirds to three quarters of a shot at most: ten seconds carry 13 to 18 English words of narration, or 6 to 12 words spoken by a character.
- Change of state (storm and sun): keep the camera where it is and change only the state.
- **What STARTS to move takes the eye**; steady movement does not. Start exactly one movement where the viewer shall look, .2 to .6 s before the word that names it. That leads the eye even when everything is sharp.
- Voice and picture take turns: when the voice rests, something happens in the picture.
- Never three shots of the same length in a row.

## What goes wrong

| sign | cause | cure |
|---|---|---|
| "I don't get it" | the maker knows the subject and does not hear the gaps | a helper who knows nothing retells the words; every gap is a missing sentence |
| viewers leave after five seconds | landscape, logo, greeting | begin with the hero and the question |
| the middle sags | one question answered, none open | table of questions: at most two open, an answer every 60 to 90 s |
| a sentence sounds like a machine | "It's not X. It's Y.", "The key is:", a new name for the same thing each time | `plain_voice`, page on words |
| the shot is pretty and says nothing | no job | write its job behind it, or take it out |
| a walk through a dead set | the camera moves, nothing else does (`like_this`: by itself 0 %) | one thing with a cause: a door, steam, a leaf, somebody who has just left |
| the praised part is gone in the next version | nobody wrote it down | list KEEP in the user's own words before every round; the plan says KEPT, CHANGED, NEW |
| the film is finished and the story is wrong | the user saw stills, not the moving preview | gate 3 |

## When the platform has numbers

Write the audience curve into a file with two columns, second and share, and give it to `rhythm --audience`. It names the moments in which more people leave than usual, with what happened there. That counts more than any rule here.

## How far to trust this page

The structure comes from a maker with two films of his own; what he says about views is opinion. The rules on gaps, names and questions come from watching lay viewers and helpers retell several versions of scripts. Numbers on speech are rules of the trade. The tools are measured.

## Pages

- [references/planning.md](references/planning.md): ideas, devices, table of questions, the look card for a series
- [references/learning-from-a-film.md](references/learning-from-a-film.md): "make it like this one", and what of it one may take
- [references/words-that-sound-human.md](references/words-that-sound-human.md): what machines do, what people do
- [references/explaining-hard-things.md](references/explaining-hard-things.md): science and other hard subjects, narration, dives through scales

## Sources

Method with gates, recap and key points: [guwen-cinema-studio](https://github.com/10291124jcjc-dotcom/guwen-cinema-studio) by DDJCXX (MIT). Tables of questions, voice and picture, locking: [cinecode](https://github.com/sarpstar/cinecode) by Sarp Yıldız (MIT). Leading the eye, unlikely ideas: [motion graphics skill](https://github.com/Hash-7777/Opus-5.6_blender_motion_graphics_skill) by Seif Hashish (MIT). Cutting speech: [video-use](https://github.com/browser-use/video-use) (MIT). Sheet with one line per shot: [rea-video](https://github.com/JuneYaooo/rea-video) (Apache 2.0). Look card: [lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar). Test without sound: [ai-video-prompting](https://github.com/raphaelbgr/ai-video-prompting) (MIT).
