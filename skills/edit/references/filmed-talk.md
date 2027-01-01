# Cutting filmed talk by its words

Somebody explains, tells or answers in front of a camera. What should be heard is decided in the text; `talk` carries it over to picture and sound.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; K="python $KIT/kit.py run"
$K phone CLIP.mov clip.mp4                       # a phone's clip first: HDR, uneven picture rate, lying on its side
$K talk_words clip.mp4 words.json --hint "names, rare words"
$K talk page words.json talk.txt                 # then edit talk.txt: ~~strike~~, [pause 1.60>0.35]
$K talk check talk.txt                           # read aloud what will be heard
$K talk cut talk.txt rough.mp4 [--closer 1.12]   # look at rough_joins.jpg
$K talk_words rough.mp4 again.json; $K talk proof talk.txt again.json
```

## Before the first strike

- **Ask one question: tidy up, or make shorter?** Without an order take out only slips, double takes, hesitation and dead air, and leave the order of thoughts alone.
- Write names, numbers and technical words against the clip: the word finder guesses them.
- `[sound]` is something heard that nobody wrote down: a laugh, a breath, an "um" that was left out. Listen before striking. A laugh is often the best moment.
- Speech first, everything else after it: titles, music and pictures laid over it hang on these times and would have to be done again.

## What goes, what stays

| | |
|---|---|
| um, uh, er | goes, where it only fills. `page` has struck it already: read along |
| so, like, well, right, then | **read the sentence.** "It works like a list", "it failed, so we tried again": stays. Padding: goes |
| the same thought twice | keep ONE whole attempt, mostly the last one. Keep what led up to it, if the last one does not say it again |
| a beginning that was given up | goes, when a whole version follows; stays, when it holds something that is said nowhere else |
| a word repeated on purpose | stays: "never, never do this" |
| a pause above .8 s | .3 to .5 s between sentences, more before a turn or after something that has to sink in |
| breaths inside a sentence | stay. Without them a person sounds like a machine |
| the very beginning, the end | first word after .2 s; .6 to .8 s of quiet at the end |

**When unsure, leave it.** Tidying too much is the more common mistake: the speech gets hard, breathless, glued.

## Honesty

- Never build a sentence out of two that were begun, and never take away the "not", the "maybe" or the condition. What is left must mean what the person meant.
- The tool refuses added, changed and moved words on purpose. A new order of whole answers is a cut of its own: two pages, two films, joined openly.
- For an interview or a report, show the person the cut before it is published.

## Hiding the joins

A strike inside a sentence makes the head jump. In this order:

1. Cut elsewhere: at the end of a sentence, in a turn of the head, a blink. `OUT_joins.jpg` shows both sides.
2. Show something else meanwhile: what is being talked about, the hands, the room. It begins a little before the join and ends a little after it, and the sound goes on.
3. `--closer 1.10` to `1.15`: every second piece a little larger, as from a second camera. It needs a clip that is larger than the film (4K for a film in 1080p); for a film in 4K use the first two.
4. Leave it. One honest jump is better than an effect at every join. No flash, no zoom, no dissolve over a face.

## What goes wrong

| sign | cause | cure |
|---|---|---|
| a word loses its end or beginning | words run into one another | `talk proof` names it: strike one word more or one less |
| it sounds breathless | every pause at the same length | let the pauses differ, .25 to .6 s |
| the room behind the voice jumps | another noise before and after the join (a car, a fan) | the quiet sound of the room under the whole film (`my_sounds`, skill `audio`) |
| lips and sound drift apart | uneven picture rate of the phone | `phone` first; the tool refuses such clips |
| a page that fits no longer | `words.json` was made anew | make the page anew too |

Cuts to music are another craft: choose three to six moments that must hit a beat, give the quiet parts few cuts, and never shorten a good shot for the sake of a beat.

## Limits

Tested with a made-up film and the computer's own voice, not yet with a real talk. One voice at a time; two people who talk over one another cannot be separated. Languages without spaces between words (Chinese, Japanese) were not tried.

## Sources

Rules for what to keep, in own words: the talking-head guide of [ChatCut's agent plugin](https://github.com/ChatCut-Inc/agent-plugin) (Apache 2.0) and the walkthroughs of [Diffusion Studio's editor](https://github.com/diffusionstudio/editor) (MPL 2.0). Cuts to music, and keeping the meaning of what people said: read in [OpenChatCut](https://github.com/0xsline/OpenChatCut) (AGPL 3.0, ideas only). Found through a list by [@mikenevermiss](https://x.com/mikenevermiss/status/2138722159560102075).
