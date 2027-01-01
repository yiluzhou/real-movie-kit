# "Make it like this one"

```bash
python "$KIT/kit.py" run like_this LIKED.mp4 OUT --beside MINE.json       # lengths, camera, light, tempo; two films beside each other
python "$KIT/kit.py" run camera_path LIKED.mp4 OUT                        # the same, every camera move in time, and a sheet to fill in
```

**Only the form is taken over:** lengths, speeds, light, tempo, the job of each shot. Never pictures, music, words or characters of somebody else's film. Ask the user for the file; do not fetch films from the net.

## In this order

1. Ask: what exactly do you like about it? One sentence, in their words. That is the thing to keep.
2. Run `camera_path`. Read the numbers, then look at `OUT.jpg`.
3. Fill in `OUT_watch.md` by eye: **job** of each shot, its **point** in words that would fit another subject ("shows the effect before its cause", not "the oil drips"), who does it, what is different afterwards, light, sound. Guesses carry a ~ and how sure one is. "Cannot tell" is an answer.
4. Jobs and points read from top to bottom are what you take over. Write your own story into them.
5. Run the same on your own grey model and lay both beside each other. In one of our films this sheet found two story faults nobody had seen in the moving preview.

## Reading the numbers

| number | what it tells |
|---|---|
| shot length, how uneven | below .3 all shots are alike: reads as a machine |
| camera, widths a second | calm films stay below .14; most real-looking shots of ours .003 to .03 |
| by itself | share that lives without the camera. 0 % with a moving camera = a dead set |
| soft start, soft stop | under .3 s it stops like a machine, a hand needs .5 s and more |
| `cut?` | a cut on the same camera place, or a thing that pops up: look |
| large light changes | above 6 in a second: dangerous for people with epilepsy (WCAG 2.3.1) |

## Describing a shot of others (read in rea-video, not tested)

- Size by the height of the face: 40 % of the picture very close, 25 % close, 14 % head and shoulders, 8 % half body, 4 % whole body, less = wide.
- Light, left half of the subject against the right: under 1.35 to 1 from the front, to 2.5 from the side in front, above that side light. Edge from light to shade under 16 % of its width = hard, over 32 % = soft.
- Acting is written as what one sees (brows, hands, seconds), never as "sad".
- **Numbers or eyes?** Give helpers directions and speeds as numbers; ask them what the picture shows. Two watchers who agree prove little: they make the same mistakes.

## Somebody who speaks into a camera

Words with times first (speech recognition). Cut only in pauses of at least .4 s, .10 s before the first and .11 s after the last word (measured on 2,742 words; the 50 and 80 ms one often reads cut into words), 30 ms of fade at each cut. First cut, then captions. Keep real pauses in a calm film.

Ideas: rea-video (Apache 2.0), cinecode and video-use (MIT); in own words.
