---
name: publish
description: Everything between the finished film and the public - the cover picture (thumbnail) with words one can read at the size of a stamp, an upright version for Shorts, Reels and TikTok, title, description with the names that have to stand in it, subtitles, chapters, what platforms ask (made for children, made by a machine, flashing light) and the last look. Use when a film is to be uploaded, when somebody asks for a thumbnail, cover, poster, preview picture, title, description, hashtags, subtitles or a vertical cut, or when nobody clicks on a film. Never uploads anything by itself.
---

# Publish

People meet a film as a picture two thumbs wide, a line of text and a name. **The cover asks, the title says what it is about, the first five seconds keep both promises.** And nothing goes online before the user has said yes to exactly this film, this title and this account.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show cover          # the manual of a tool; run NAME ... starts it
```

## Order of work

1. The finished file is checked: `export-and-last-check.md` (skill `edit`), `find-glitches.md` (skill `check`).
2. **Cover:** choose the moment before the words. Three different moments, not one in three colours. `cover`, then `cover --sheet`. The user chooses.
3. **Upright version**, if wanted: below.
4. Title, description, names, subtitles: below.
5. List for the user: file, cover, title, description, answers to the platform's questions, time, account. **They say yes, they sign in, they press the button** or ask for it expressly.
6. Afterwards: look at the public page once as a stranger; then the audience curve into `rhythm --audience` (skill `story`).

## The cover

```bash
python "$KIT/kit.py" run cover STILL.png COVER.jpg --title "WHY ICE|FLOATS"
python "$KIT/kit.py" run cover --sheet CHOICE.jpg A.jpg B.jpg C.jpg
```

- **The still is made for it**: one subject, a third of the height or more, calm ground on one side, brighter than the film. Take it from the scene in full size (better: rendered for the cover), not from the compressed film.
- **A moment in which something is undecided**: before it falls, the hand on the door. What the film shows at second 300 may be there, its answer not.
- **Two to four words** that are not in the title. Together they make one thought: title "Why does ice float?", cover "9 % MORE".
- One colour for each word at most, letters apart, a dark rim: letters in five colours were not recognised by the first person who saw them (T).
- The lower right corner stays free: the running time lies there.
- It must be true. No face that is not in the film, no number that is not said, no arrow to nothing.
- Look at `_stamps.jpg`: 168 pixels wide, on white, on black, in grey. Who or what is it? If you have to think, the picture is wrong, not the letters.

## Upright: Shorts, Reels, TikTok

| the film is | do |
|---|---|
| a list for `cutlist` (skill `edit`) | the same list with `--size 1080x1920`; `look x,y` in every shot says what stays in the picture |
| a graphics page | a second arrangement in the same page (skill `graphics`) |
| a 3D scene | a camera of its own: further back, subject in the middle, render again. Best of all |
| a finished wide film | one shot after the other with `cutlist`; what needs its width (maps, two people far apart) is left out |

- Words and faces out of the top 15 %, the bottom 22 % and the right 15 %. `words_fit` checks pages; for films look at it with a phone in the hand.
- One thought, 20 to 45 s: the strange thing at second 0, what is at stake by second 5, something new every 2 to 3 s, the end leads into the beginning.
- Most people watch without sound at first: `lit_words`, larger (`--size 7`) and more solid (`--solid .9`).
- It is a film of its own with a beginning, not minute 3 of another one.

## Title, description, subtitles

- **Title:** what it is about, in words a stranger would type, under 60 letters, the important ones first. The user decides between three.
- **Description:** first two lines = what one learns (the rest is folded away). Then sources, then names.
- **Names that must be there:** `library credits` (skill `things`) for objects and surfaces, `name_them` in `setup/downloads.json` for programs and data, the music, the sounds. CC BY wants maker, work, licence and whether it was changed. Check it against the film, not from memory.
- **Subtitles:** the platform's automatic ones are fair in English and poor with names. Better: the words you already have. `lit_words WORDS.json OUT.srt`, or the script with times. Words burned into the picture AND subtitles in the same place are a mess: decide for one.
- **Chapters:** first one at 0:00, at least three, each 10 s or longer.

## What the platforms ask

Read on their help pages in 2026; look again on the day.

| question | answer |
|---|---|
| Was realistic content made or changed by a machine? | yes, when somebody could take a generated or rendered scene for filmed reality. Cartoon and diagram: usually not asked |
| Made for children? | the truth; it switches off comments and personal advertising |
| Paid, sponsored, given for free? | say it, in the film and in the form |
| Music | a licence for films on the net, written proof kept beside the film |
| Flashing light | nothing above three flashes a second; otherwise a warning at the start |

Never: bought views, covers with somebody else's face, comments written by you under another name, a request to children.

## Limits

`cover` measures letters, contrast, place and weight of the file; not whether a picture makes curious, and it does not know where a face is: it may put words over one. Look. How a platform sorts films is nobody's knowledge; what is said about it here is craft. This skill uploads nothing and needs no password.

## Sources

[explainer-video](https://github.com/doorlessai/explainer-video) by doorlessai (MIT): the page on covers, moments before words, 168 pixels; upright safe places. Viewers of our own films (T). Own code. Outside projects: [resources/edit.md](../../resources/edit.md).
