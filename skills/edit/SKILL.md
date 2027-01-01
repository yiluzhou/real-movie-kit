---
name: edit
description: Joins, labels, compares and delivers films with plain programs, no cutting software. Makes the whole film out of one readable list (shots, stills, titles, voice, music), wide and upright. Cuts a filmed talk or interview by its words (ums, slips, double takes, long pauses). Checks every cut and the phone size, proves that a new version is still the film that was approved, matches the colours of two cameras, lays two recordings together by sound, removes hum, loops a sound, draws titles that do not tremble and graphs that cannot lie, makes a recap from finished pictures, exports real 4K with right colour labels and loudness. Use for cutting, "take out the ums", "make this interview tighter", titles, captions, numbers, charts, easing, "too fast", "feels like slides", "what changed between these two films", a slideshow, karaoke or lit subtitles, a washed-out or too loud upload, and the last check of a finished file.
---

# Edit

A good cut is not noticed. Three things do most of it: **the movement goes on across the cut**, **what has landed stands dead still**, and **what was approved is locked**: every later difference nobody ordered is a question. Everything runs on the processor.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show cuts          # the manual of a tool; run NAME ... starts it
```

## Order of work

1. Words, voice and music first; the pictures take their length from the sound (skill `story`).
2. Join the shots small: `cutlist FILM.txt OUT.mp4 --small`. Then `cuts OUT.mp4 OUT`: look at every strip, and at the page in phone size.
3. Titles and numbers: [references/titles-numbers-motion.md](references/titles-numbers-motion.md). Shapes of movement out of `eases`, drawn with `titles` or in Blender.
4. Show the **whole film small, with sound** to your user. Write down what they praise: it is locked. Then the changes, then the long 4K render.
5. Export and last check: [references/export-and-last-check.md](references/export-and-last-check.md): `cutting look`, `cutting strip`, `same_film APPROVED NEW`, `two_versions`.

## Which tool

| you want | use |
|---|---|
| a film out of one list: shots, stills, titles, voice, music that steps back, loudness; the same list upright | `cutlist` |
| words that light up while they are spoken or sung; a file with subtitles | `lit_words` |
| a filmed talk, interview, explanation cut by its words | `talk_words`, `talk`: [references/filmed-talk.md](references/filmed-talk.md) |
| cuts on the beat of a song | `beats` (skill `audio`); page [cutting-to-music.md](references/cutting-to-music.md) |
| every cut as a strip, movement before and after, one picture of each shot as large as on a phone | `cuts` |
| is the new version still the approved film? seconds gone or new, other shots, other light | `same_film` (first) |
| every picture and the sound of two films of equal length: single bad pictures, small words, 45 ms late | `two_versions` (then) |
| black, frozen, silent stretches, loudness, true peak | `cutting look` |
| the whole film as one small picture | `cutting strip` |
| two cameras alike; two recordings of one moment laid together | `cutting colour`, `cutting sync` |
| hum and hiss out of a voice; a sound that loops; music that steps back | `cutting clean`, `loop`, `duck` |
| how a movement starts, travels and stops; starting times that are not a machine's | `eases` |
| words and lines that glide without trembling | `titles` |
| a graph that grows, over a film or on a plain ground | `graph` |
| a recap and a card with key points without rendering | `recap` |
| finer mixing, a voice in a place, recorded sounds | `carve`, `voice_place`, `my_sounds` (skill `audio`) |
| planning cuts, sides, continuity before rendering | skill `camera`, page [cuts.md](../camera/references/cuts.md) |

## Joining shots

- **Same direction, similar speed on both sides, or rest on both sides.** Left then right, or zoom in then zoom out, without a cause in the picture looks like a mistake. A hit, a bounce, a click may turn it round.
- If the action goes on, the next shot begins with exactly the last picture of the one before; a dissolve of .12 s hides the joint. Better: one camera path through both.
- Between other shots .45 to .75 s of dissolve in calm films; with music on the beat.
- Stay in one place, one time of day, one light as long as the story allows. Every jump costs the viewer a moment.
- A jump in time from the same camera place needs a clearly different light (at least 15 % of the picture) or a dissolve, otherwise it looks like a skip (rule of thumb from one film).
- Two or three kinds of transition in a film, repeated. Dissolves and wipes of fast graphics do not belong into a film that shall look recorded.
- Nothing important in the last .7 s before a cut: the cut swallows it (read).
- The sound of the next place may begin .3 to 1.5 s before the cut, the old one rings on (film craft, read).

## Sound that holds it together

- One piece of music from the first to the last second, never one per shot: it hides the cuts. Under it the quiet sound of the place; a pause is never digital silence.
- **Put the hard part of a sound on the moment**, not the start of its file (`cutting attack`): in 14 of 29 files of ours it came more than 45 ms late. It may come one picture after its cause, never before.
- ffmpeg's `afftdn` makes the sound 25 ms late, `alimiter` 5 ms, without a word. Cure: head of `cutting`.
- A voice in one channel measures 3 dB less than from both. Measure loudness on the stereo mix.
- Averages over minutes of sound: `scipy.ndimage.uniform_filter1d`, never `np.convolve` (.2 s against 20 minutes for 220 s).

## What goes wrong

| sign | cause | cure |
|---|---|---|
| "too fast" | zooms and pans | all of them to .7 of their speed, nothing else |
| "it feels like slides" | every move comes to rest before the cut | go into the next scene through an object of this one; cut one move in the middle |
| "the titles move" | they breathe, float, creep | land them, then hold them dead still |
| "too busy" | everything moves | take away a third of the movement, keep what leads the eye |
| pictures get a little darker with every step | ffmpeg converts without `full_chroma_int`: nearly 2 of 255 each time (measured) | `scale=...:flags=lanczos+accurate_rnd+full_chroma_int`, as the tools here do |
| a slow title trembles | ffmpeg moves in whole pixels | `titles` or Blender |
| pictures from the wrong place in a joined film | `-ss` on a list of pieces | read the pieces from their beginning, cut with the `trim` filter |
| colours washed out after upload | colour label missing or wrong range | export line in the page on exporting |
| a caption blinks | gap of under .5 s to the next | let it stand until the next one comes |
| a long ffmpeg command does something else | nobody tried it | first on a made-up film in which every picture carries its number |

## Recap and key points

`recap` takes 5 to 7 stretches out of the finished film, one line under each, and a card on which each point appears when the voice says it. Record the sentences first. The last 5 to 20 seconds can carry the end screen of a platform: leave room.

## Limits

`same_film` and `two_versions` are nearly blind to finer hair, noise and sharpness: look at single 4K pictures for that. Colour matching and laying together by sound were tested with made-up second cameras and microphones, not with real ones. The speeds suit calm films; music videos and advertisements want other numbers.

## Sources

[HyperFrames](https://github.com/heygen-com/hyperframes) by HeyGen (Apache 2.0): movement across cuts, judging fields. [rea-video](https://github.com/JuneYaooo/rea-video) (Apache 2.0): order of a comparison. [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) by kajisho5 (MIT): colour, sync, hum, loop, strip. [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) (Apache 2.0) and [text-to-lottie](https://github.com/diffusionstudio/lottie) (MIT): order of a graph. [guwen-cinema-studio](https://github.com/10291124jcjc-dotcom/guwen-cinema-studio) by DDJCXX (MIT): recap and key points. Filmed talk: [ChatCut agent plugin](https://github.com/ChatCut-Inc/agent-plugin) (Apache 2.0), [Diffusion Studio editor](https://github.com/diffusionstudio/editor) (MPL 2.0), ideas in own words. [OpenFilm](https://github.com/openfilm/openfilm) (MIT): one list for agent and person. All code here is own. Outside projects: [resources/edit.md](../../resources/edit.md).
