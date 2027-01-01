# A narrator who sounds like a person

What listeners of our films said, and what cured it. Numbers measured on two narrated films unless marked (read).

## Whose voice

An invented one (`narrate_audition`), your user's own, or that of a person who agreed in writing. Real people are not imitated, also not "a bit like". Some platforms ask that a synthetic voice is declared: tell the user.

## Before recording

1. **Text for the ear.** `plain_voice` (skill `story`). About 8 words a sentence; one thing keeps one name; a number the way it is spoken; no "It's not X. It's Y.". Questions and everyday comparisons stay.
2. **Time it:** `scratch_voice TEXT.txt FOLDER`. Ten seconds of film carry 13 to 18 words; speech fills two thirds to three quarters of a shot, the rest is for looking. Too much text: fewer words, never shorter pauses.
3. **Plan every line: pace, pause, manner.** One speed from beginning to end is what gives a machine away. Syllables a second: awe 3.0, calm 3.4, telling 3.9, lively or tense 4.5.
4. **Directions in plain words**, different for each line: "Slow and quiet, with growing wonder. A pause before the last sentence." "Curious, like solving a riddle; the last word short." No whispering: it sounds like somebody else.

## The voice

1. `narrate_audition`: 3 to 5 descriptions, 2 takes each, 10 to 20 s of real text. `listen_page --files`: the user chooses ONE take.
2. That take is the reference for the whole film. Too slow for lively lines? Record a brisker passage FROM it and use that as `ref` for them.
3. `narrate JOBS.json --check`, one line as a test, then 3 to 5 takes of every line. Sentences that belong together are spoken in one breath and cut afterwards: of 22 sentences read one by one a third came out flat, of 12 in one breath none (read).

**Never record a film line by line from a description alone.** It was heard as "a different person in different scenes"; pitch wandered over 5.7 half tones.

## Choosing and cutting

- `same_voice REF LINES --others THE_TAKES_NOT_CHOSEN`: every line far above 0, pitch within about one half tone.
- `spoken` every take against the text: names, numbers, technical words. One wrong word is what viewers write about.
- The recogniser understands chopped phrases too. So also look: does the voice die away before every cut?
- **Cut in the longest silence between two sentences, never at the quietest point:** that is the stop before a last "t", which then sticks to the next sentence. Refuse a take without a real pause at every full stop.
- Word times of aligners: the voice begins 28 ms earlier and ends 48 ms later than they say (2,742 words). Leave .10 s before and .11 s after, or cut in the silence.
- Loudness of lines evened out by half, not fully: a quiet sentence may be quiet.

## Placing

- Between sentences .6 s at least, usually .8 to 1; before a new topic 1.2 to 1.5 s. A pause of .34 s was missed by a listener at once.
- Pace may be corrected by 14 % at most without changing the pitch (ffmpeg `atempo`).
- The voice is dry and close, in every scene the same. Somebody who speaks IN the film gets a place: `voice_place`.
- When the voice rests, something happens in the picture.
- A sound or label that sits on a word starts 30 ms before the word.

## The user hears it

A sample of 20 s before the whole recording; old against new, equally loud. Then the whole film small. Ask: one person? too fast? words you did not understand?
