# Mixing: one place, one pair of ears

Measured here unless marked (read).

## The bed

- One recording of a real place for each place of the film, from its first to its last second. `my_sounds.bed()` makes it as long as wanted: it joins two places in the same mood (19 of 21 joins no more abrupt than the recording itself).
- **A pause is never digital silence.** When all else stops, the room is heard.
- A very wide stereo recording swims from side to side: narrow it (middle plus a third of the difference).
- Outside sounds come through glass: birds lose their highs, a road keeps only its lows. `place(at=window, through="glass")`.
- Between two places the bed changes by 4 LU at most, unless meant; the sound of the next place begins .3 to 1.5 s before the cut, the old one rings on .5 to 2 s (read, cinecode).
- No beds of filtered noise: they are heard as wind.

## An event

- **The cause first.** Sound 0 to 40 ms after the contact; light is faster. From across a street .1 s later: `place` does it.
- Put the HIT on the second, not the start of the file.
- **A hit has up to five layers with their hard parts on one picture** (read, cinecode): crack (0 to 20 ms), body (a recording of the thing), room, tail (.5 to 3 s), low thump (40 to 80 Hz, only for the heaviest). An iron gate has all five, a door body and room, a cup three. On a phone the thump is not heard: a heavy landing needs a short click on top.
- **A soft hit is not only quieter, it is duller:** half the speed = 5 dB less below 1.2 kHz and 9 dB less above (from our swinging lid).
- Steps: 8 to 14 different ones, never the same twice in a row, each within 15 ms of the picture, 2 to 3 dB unequal. Cloth and a small creak between them make a person out of a metronome.
- What moves in the picture steers the sound: paper is loud where the page moves fast. Take the speed from the scene.
- The same kind of event has the same sound in the whole film. Several equal ones in a row: each a little softer; when one can no longer count them, ONE sound instead (read).
- A sound plays only while one SEES its action, or has just seen it.

## The place

`mixlib.place(x, at, ears, look, room)`: one position for the camera, the true size of the room. What it does: time of the way, loudness by distance, side (17 cm between the microphones), first reflections from the walls, tail by size and surface.

- Walls: `home` furnished, `bare` empty room, `tiles` bath, `hall`, `stone`, `car`.
- Outdoors: `room=None`. Nearly no echo; a fence 4.7 m behind sends a step back 25 ms later, 13 dB quieter and duller: lay a second, dull copy.
- The camera moves much: cut the sound into pieces of .5 to 2 s, a place for each. A car that passes: `auto` for the volume, and pan.
- All shots of one place get the same room, only ears and look change. That joins the cuts.

## Levels

Set each sound by what the ear gets of it: `heard()` = dB(A) of its loudest .05 s; `table()` = how far above the bed, in full and on a phone (420 Hz to 9 kHz). In the kitchen that convinced: door +23 dB, steps +14, creak +7, clock +6, paper +4, birds +2. Steps behind a door needed their middle tones back for the phone.

A limiter holds only the hardest hit; what it takes away lets the quiet things come up. `finish` does that. For one shrill shot: every shot within 3 LU of the middle one, 2 to 5 kHz within 3 dB (read).

One voice in only one channel measures 3 dB less than in both. Measure loudness on the stereo mix.

## Voice and music

- Order: voice, then effects, then music around both.
- Music: one piece from first to last second hides the cuts; one per shot shows them. Enter at its first strong clean bar, end on a bar line (read).
- Under a narrator at least 6 to 10 dB down, gliding over a quarter of a second; listeners asked us twice for less: 20 dB below the voice is safe. `carve` takes only the tones that cover the voice.
- Music that was really played. Calculated instruments were called "very weird".
- Keep voice and effects as a version without music: if the music is claimed or disliked, one layer changes. `mix_effects.wav` is written by itself.
- Effects under a voice 20 dB below it; nothing with a hard attack on an important word.

## Into the film

AAC, 48 kHz, stereo, 320 kbit/s: `ffmpeg -i FILM.mp4 -i mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k OUT.mp4`. Then `sync` on THAT file. All late by the same = one number is wrong, not the list.
