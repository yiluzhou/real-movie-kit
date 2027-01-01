# Export and the last check

## Real 4K

3840 x 2160 pixels that were drawn, not enlarged. `develop`, `graph` and the other tools write such files themselves. Text and graphs: drawn at this size. Footage of others: modern clips enlarged at most 1.5 times, old film 2.5 times (read). Show your user a small version first; say that it is the small one.

## The line

```bash
FF="$(python "$KIT/kit.py" where ffmpeg)"
"$FF" -framerate 24 -i pictures/%04d.png -i mix.wav \
  -vf "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv" \
  -c:v libx264 -preset medium -crf 14 -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 320k -ar 48000 -ac 2 -movflags +faststart -shortest FILM.mp4
```

- **Both halves are needed:** `scale` converts the colours, `setparams` and the three labels say so. Without labels one player shows other colours than the next. Check: `"$FF" -i FILM.mp4` must print `yuv420p(tv, bt709, progressive)`.
- `-crf 14` is nearly without loss; 18 for a review copy. `+faststart` lets it begin before it is loaded.
- Only the sound changed? `-c:v copy` and the new sound: the pictures stay untouched.
- Pictures with 16 bits until the last step, and a grain of one step: no bands in a clear sky.
- A mono voice with `-ac 2` gets 3 dB softer on each side; `pan=stereo|c0=c0|c1=c0` keeps it.

## Loudness

- YouTube plays at -14 LUFS: louder films are turned down, quieter ones stay quiet (read). Aim at about -14 over the whole film, true peak below -1 dB.
- **Measure the finished AAC, not the WAV:** the encoder moves the peaks (at 384k +0.0 dB, at 192k +0.3 dB in one mix).
- Two passes of ffmpeg's `loudnorm`, or simply one gain over the whole mix; a limiter that works all the time flattens a calm film (opinion).

## The finished file, in this order

1. `cutting look FILM.mp4`: black, frozen, silent stretches, loudness, peak.
2. `cutting strip FILM.mp4 OUT.jpg`: returning places, sudden jumps of colour, at one glance (38 s for a song in 4K).
3. `same_film APPROVED_SMALL.mp4 FILM.mp4 OUT`, then `two_versions` if both have the same length. Write KEPT, CHANGED AS ORDERED or QUESTION behind every line.
4. `cuts FILM.mp4 OUT`: every strip, and the phone page.
5. Pictures that count at full size: where a number stops, a line reaches its point, a name lands; one 4K picture of EVERY shot.
6. Number of pictures and length: pictures = seconds x rate; sound as long as the film.
7. Flashing light: `like_this` (skill `story`), "large light changes" at most 6 a second.
8. Look through it in movement with the page [find-glitches.md](../../check/references/find-glitches.md), and let fresh eyes look: [fresh-eyes.md](../../check/references/fresh-eyes.md). Never tell them what was repaired.
9. Listen once from beginning to end on a phone.
10. After any change of length check every label and sound behind that place again.

## Before publishing

Names that have to stand in the description: `library credits` (skill `things`) and `name_them` in `setup/downloads.json`. Preview picture and title never say the same words; nothing in the lower right corner (running time); look at it 168 pixels wide and in grey (read). Nothing goes online without the user's yes.
