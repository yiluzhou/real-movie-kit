---
name: audio
description: Gives a film sound that belongs to its pictures - finds recorded sounds (doors, steps, rain, streets, animals), puts them into the room of the scene, mixes them, records a narration with one invented voice, and checks everything without ears. Use when a film is silent or sounds dead or fake, when something moves and nobody hears it, when a sound comes too early or too late, when "something is grinding all the time", when music covers the voice, when a voice shall come through a door or out of a phone, when a narrator is needed or sounds like different people, when a mix needs the right loudness for YouTube, and before a soundtrack is final (clicks, holes, hum).
---

# Sound

Viewers forgive a soft picture, not a wrong sound. Five things make it believable: it is **recorded**, not calculated; every sound sits in **one place** and is heard by **one pair of ears** (the camera); every sound has **an owner one can see or know, and an end**; the **room goes on under everything**; and **nothing swells without a cause** (no whooshes, risers, booms).

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show my_sounds       # the manual of a tool; run NAME ... starts it
```

You cannot hear. The tools measure when, how loud and how long; **what it sounds like only the user can say**. Let them listen early and twice: to the single sounds, and to the small version of the film.

## Order of work

1. **List of events.** Go through the film (or its plan) and write: second, what one sees, its sound. The seconds come from the scene itself (key pictures, `moves.walk(...)["steps"]`, hits of `swing`), not from guessing. Last line: "events 42, sounded 41, silent on purpose 1". The cup that is put down is forgotten most often.
2. **Find recordings:** your own shelf, then the two archives. Nothing is fetched without the user's yes to the files and their licence.
3. **Look at them** (`sound_card`), name them, put them onto the shelf (`my_sounds add`). Names lie: of 95 files chosen by name 7 were no use.
4. **Let the user hear them** (`listen_page`) before one becomes important.
5. **The bed:** one quiet recording for each place, from its first to its last second. Then the events on their seconds, each at its place (`mixlib`).
6. **Voice and music**, if there are any. Music steps back under the voice.
7. **Check without ears** (below), correct, then the small version with sound to the user.

## Which tool

| you want | use |
|---|---|
| a sound you have: cut, faded, as loud as asked, with the moment it hits; an even sound of any length | `my_sounds` |
| 7,500 recordings by professionals, free for films | `sonniss` (first use: show the licence) |
| Freesound and others, CC0 and CC BY | `find_sound` |
| the tempo and every beat of a song; where cuts could lie | `beats` |
| single files out of a large zip on the net | `zip_from_afar` |
| to know what is in a file: moments, noise, hum, emptiness, a picture | `sound_card` |
| to know whether somebody speaks in it, and what | `spoken` |
| the user to hear sounds, voices, versions by tapping | `listen_page` |
| to lay sounds on seconds, place them in a room, set levels, write the finished file | `mixlib` (module) |
| a spoken line behind a door, on the phone, in a hall | `voice_place` |
| music that makes room for the voice, tone by tone | `carve`; by a fixed number of dB: `cutting duck` (skill `edit`) |
| a first timing of a text, before anybody has recorded it | `scratch_voice` (placeholder only) |
| a narrator: choose a voice, record, prove that it is one person | `narrate_audition`, `narrate`, `same_voice` |
| pops, ticks, chimes, pages for titles and drawings | `sfxkit`, `sfx_listen`. Calculated: not for a film that shall look filmed |
| ideas what a silent clip could sound like | `sound_for`. **Read its licence part first: one piece is for research only** |
| clicks, holes, missing highs, hum in the finished file | `sound_faults` |
| is every sound on its picture? does one run on, is one buried? | `sync`, `owners` |

## A mix

```python
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, mixlib as M, my_sounds
END = 24.0; fx = M.track(END); room = ((-2, 2), (-2, 2), (0, 2.4)); eye = dict(ears=(.5, -.5, 1.5), look=(0, 1, -.1), room=room)
M.recorded(fx, "door_bedroom", 1.20, "shut", lufs=-24, why="she has gone out")      # its HIT lies on 1.20 s
x, hit = my_sounds.sound("wall_clock", "tick", lufs=-42)
for k in range(23): M.put(fx, M.place(x, at=(-.4, 1.9, 1.5), **eye), .5 + k, hit=hit, what="clock", why="red hand jumps")
bed = my_sounds.bed("kitchen_quiet", END, lufs=-50)
M.table(dict(effects=fx, room=bed), bed="room")                                     # how far above the room, also on a phone
M.finish(bed, fx, "OUT/mix.wav", target=-23)
```

## Numbers to hold on to

| | |
|---|---|
| a sound after its cause | 0 to 40 ms; never before. Viewers notice 45 ms early, 125 ms late (ITU-R BT.1359) |
| far things | 3 ms later for every metre, 6 dB quieter at twice the distance |
| above the bed, loudest 50 ms (one kitchen that convinced) | door +23 dB, steps +14, creaking board +7, clock +6, paper +4, birds outside +2 |
| LUFS in a film without music | voice -16 to -20, door in the room -24, steps -32, rain outside -40, cloth -42, room -48 |
| whole film | -14 LUFS for YouTube and the like; -23 for a calm film as on television; true peak below -1 dB |
| effects and music under a narrator | about 20 dB below the voice; the music at least 6 to 10 dB down while somebody speaks |
| fade at both ends of every sound | 5 ms at least, tails .1 to .3 s |
| single sounds from a real recording of steps | 150 to 600 Hz; calculated thumps lay below 200 Hz to 95 %: heavy on headphones, nothing on a phone |

More, with reasons: [references/mixing.md](references/mixing.md).

## Check without ears

```bash
python "$KIT/kit.py" run sound_faults OUT/mix.wav                                  # clicks, holes, hum
python "$KIT/kit.py" run owners OUT/mix_plan.json OUT/mix_effects.wav OUT/mix.wav  # runs on, nobody ordered it, buried
python "$KIT/kit.py" run sync FILM.mp4 "1.20 door shuts" "3.35 step"               # on the finished film, not on the plan
python "$KIT/kit.py" run sound_card zoom OUT/mix.wav 1 2 DOOR.png                  # look at one place
python "$KIT/kit.py" run cutting look FILM.mp4                                     # silent stretches, loudness (skill edit)
python "$KIT/kit.py" run listen_page OUT/hear.html --files OUT/mix.wav             # then the user
```

And once with the eyes: `viewings` (skill `check`) shows the loudest sudden sounds with their pictures, and movements without any sound.

## What goes wrong

| sign | cause | cure |
|---|---|---|
| "strong wind", "something swells" | whooshes, filtered noise as a bed | take them out; a bed is a recording of a real place |
| "always something grinding" | a glide that runs on after its action (ours once ran 4 min 42 s too long) | `owners`; every sound above 5 s gets a written end |
| the sound is late although it lies on the second | the file begins with quiet: in 14 of 29 recordings the hit came more than 45 ms after the start | place the hit: `put(..., hit=)`, `recorded` |
| late after cleaning | ffmpeg's `afftdn` (25 ms), `alimiter` (5 ms) | `cutting clean`; or the cure in its manual |
| heavy on headphones, gone on a phone | everything lies below 400 Hz | the column "on a phone" of `table`; take a recording with middle tones |
| one hears the sound switch on and off | its own noise comes and goes with it | `low`, fades, a bed that hisses as much |
| a pause like a hole | digital silence | the bed never stops |
| every step the same | one recording repeated | 8 to 14 different steps, never the same twice, 2 to 3 dB unequal |
| a door is only quieter when shut | high tones must go, not only loudness | `place(..., through="door")`, `voice_place` |
| one shout distorts in the film, not in the mix | the AAC encoder | `finish` does it; alone `safe_for_aac` |
| lines sound like different people | voice described anew for every take | `narrate` from one reference, `same_voice` |
| a stranger's words in the crowd | nobody listened | `spoken` before it goes into a film |

## Licences in one look

own, CC0: free. CC BY: the maker stands in the film's description (`my_sounds credits`). Sonniss: any film, no name, **the files never leave your computer, no AI is trained with them**. MMAudio: non-commercial, and one part for research only. Voices: invented, or with the person's written yes; nobody is imitated.

## Limits

`place` knows still sources and a still camera. `voice_place`: losses of doors are textbook numbers, not measured. `sync` and `owners` measure moments and levels, not whether it is the right sound. `narrate` needs an NVIDIA card. Singing is not covered: what we calculated was not accepted by listeners.

## Pages

[references/recorded-sounds.md](references/recorded-sounds.md): shelf, archives, licences, naming, good finds ·
[references/mixing.md](references/mixing.md): beds, layers of a hit, rooms, levels, music ·
[references/narration.md](references/narration.md): a narrator who sounds like a person

Outside projects for sound: [resources/audio.md](../../resources/audio.md). Who made what we learned from: `CREDITS.md` of the kit.
