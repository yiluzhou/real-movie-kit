# Songs: from the score to the finished sound

(T) = happened in our own song films. An agent cannot hear: numbers find mistakes, only people find out whether it is beautiful.

## Who sings

1. **A person.** The user, a friend, a recording one may use. Nothing beats it.
2. **A licensed recording**: price, and whether films on the net are allowed.
3. **A singing model that sings from a written score**, with a described voice. Look up licence of code AND weights on the day: [resources/audio.md](../../../resources/audio.md).

**Never: a speaking voice bent onto the notes**, and never such a voice as a guide for a singing model. (T) Words, pitch and loudness were all measured as right, and the first listener heard a machine at once. It copies the machine in the guide.

## The score

- Write melody and words as notes (ABC or MusicXML), check note by note against the known tune. Short known songs are sung wrongly by heart more often than one thinks.
- **A rest after every line**, about half a second: a singer breathes. (T) Without it the whole song runs together into one sentence. The mouths close for it.
- Tempo for small children 95 to 115 beats a minute; a slow verse only where something sad happens.
- One verse after the other, each with one thing that is new in the sound: an instrument, a second voice, clapping.

## Several takes, then choose

Three to five takes of each part with different seeds. For each: are all words understood (`spoken`, skill `audio`)? right notes, right octave? how steady is the tempo? Then the two best to the user's ears, 20 s each, side by side.

- **Feeling has to be ordered.** "Smiling, laughing between the lines, excited" belongs into the description of the voice; a calm scene says calm. (T) The word-perfect neutral take lost against a slightly untidy happy one.
- **"Children's choir" is no single word.** What gave real groups (T, 3 of 4 takes): "choir of real six-year-old children singing in unison, high clear natural voices, a little breathy and imperfect, close microphones". The word "kids" alone gave one single adult-like voice.
- Several takes of one score laid over each other make a group: they lie 16 to 60 ms apart, which is what a group does.
- A child's voice needs an older voice beneath it that carries the tune, quieter.

## Mixing

- Voices about 9 dB over the band, **from the first line on** (T: asked for twice). Words of a children's song must be understood by somebody who does not know them.
- -14 LUFS for the net, peaks below -1 dB, as for every film (`export-and-last-check.md`, skill `edit`).
- List every hole in the finished mix, below -34 dB for longer than .4 s, and fill it: a held chord, the sound of the place.
- Sounds of things only while one sees them, 6 to 10 dB under the voices, on the beat if possible. Nothing that hisses or swells.
- The same ending in every song of a series (a shout, a chord, two bars): children wait for it.

## Words on the screen

`lit_words FILM.mp4 WORDS.json OUT.mp4`: one line at a time, 3 to 6 words, the sung word lit, the others half see-through, no box behind them (T: thick solid words on a dark band hide the picture). Times from the score: then they sit on the beat. From a finished recording: `talk_words`, then check each line by ear.

- The line comes .3 s before it is sung. No mouth, no hand, no joke in the lowest 15 % of the picture.
- Look at it at phone size. Still readable over the brightest place of the film? Otherwise `--solid .7`.

## Table for the shots

| second | words | on exactly these words one sees | who | place | camera |
|---|---|---|---|---|---|

(T) When the words say that a door opens, the door has to open, large, not somebody's hands that mean it. Then read the last column downwards: never three times the same size of shot.
