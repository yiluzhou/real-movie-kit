# Cutting to music

For music videos, songs, launch films, short openings. Tool: `beats` (skill `audio`). Rules after the page craft.md of [animate](https://github.com/cth9191/animate) by cth9191 (MIT), the film craft everybody teaches, and our own measurements **(M)**.

## Order

1. `beats SONG.mp3 --listen CLICK.wav`: let the user hear whether the clicks sit. "steady" below .6: cut by ear and by sentence, not by the list.
2. Write down the parts of the song: start, verse, chorus, the quiet place, the largest hit. The story gets the same shape: **the turn of the story lies on the largest hit**, and just before it something quiet stands still.
3. `beats SONG.mp3 --cuts 3 --fps 24` proposes lengths in whole pictures; put them into the list for `cutlist`, the music in one piece below.
4. Look at it without sound: does it still tell something? Then with sound.

## Rules

- **The picture comes on the beat or one picture before it, never after.** One picture too late is felt, two are seen.
- Not every beat. A cut every two to four bars, closer together towards the chorus, one long shot where the song breathes. Three equal lengths in a row are a machine; `beats --cuts` avoids them.
- Inside a shot things land on beats too: a step, a door, a word. That needs fewer cuts.
- **Silence before the payoff**, half a second to two seconds, then the loudest moment together with the strongest picture. In a song for children no silence: there it was heard as a fault (M).
- Make the tempo fit the pictures, if the music is your own: at 24 pictures a second, 120 beats a minute = 12 pictures a beat, 96 = 15, 90 = 16, 80 = 18. At 30 a second 120 = 15, 100 = 18, 90 = 20.
- The end is the beginning, changed by what happened.
- Fast cuts need simple pictures: under one second a shot must be complete in its first picture, large, one thing.

(M) `beats` found the tempo of one finished song exactly (96 a minute, as written in its score).
