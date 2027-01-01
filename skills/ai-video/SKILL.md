---
name: ai-video
description: When and how to use an AI video generator for a shot that code cannot make, and how to keep it in hand. Faces, hands and crowds close up, a still that comes to life, a grey Blender preview that becomes a filmed-looking shot with its camera kept. Open models that run on your own computer (LTX, Wan, Kandinsky, Cosmos) and hosted ones, their licences in plain words, how to write the request, how to check what comes back. Use when the user mentions Veo, Flow, Kling, Sora, Wan, LTX, ComfyUI, image to video, video to video, ControlNet, depth or pose control, first and last frame, or asks for talking people, hands at work or a close-up of a face in a film that is otherwise built in 3D.
---

# AI video generators

A generator knows what faces, hands and crowds look like, which code does not. It does not know your film: where the camera stands, what happened in the shot before, how long a second is. So let it do **only the shots that cannot be built or filmed**, give it a **grey preview of your own** instead of hoping, and check what comes back like a clip from a stranger. This skill has no tool of its own; it is a guide. **Nothing in it was run on our computer**: licences, sizes and switches were read on the makers' pages on 1 January 2027, the experience with requests comes from the people named at the end.

## Is it the right way at all?

| the shot needs | first choice | a generator |
|---|---|---|
| a place, a room, a thing, a machine, weather, a landscape | build it (skills `start`, `places`, `nature`): sharper, longer, real 4K, the same in every shot | only as a last way out |
| people at middle distance, walking, sitting, working | skill `people` | not needed |
| an impossible thing in a real place | film the place with a phone, lay the thing in (skill `footage`) | no |
| **a face that feels something, hands that do fine work, somebody who speaks, a crowd near the camera** | tell it without them (back, shadow, voice, what the hands leave behind), or film a friend who agrees | **yes: this is what it is for** |
| a still photo that lives for five seconds | `photo3d`, if only the camera moves (skill `footage`) | yes, if something in it shall move |
| exactly this movement, this text, this number on a screen | build it | no: letters, counts and instructions come out wrong |

What it cannot do, whatever a page promises: the same person over several clips without work; readable writing; an action with three steps in the right order; real 4K detail in most models (they draw 480p to 1080p and enlarge); a second take that is equal except for one thing.

## Ask the user first

1. **May it be used at all?** Some films must not contain generated pictures (documentary, science, a client's rule).
2. **Where does it run?** On the own card: 30 to 70 GB to download, minutes for each clip, no cost. Hosted: an account, credits, rules of the service; the user signs in, pays and presses the button, no key goes through the chat. Say how many clips and tries you plan (3 to 5 for each that is used).
3. **Licence** of the model for this film: [references/models-and-licences.md](references/models-and-licences.md).
4. **No real persons.** No face, body or voice of somebody who exists, famous or not, unless that person has agreed for this very film; no lookalikes, no names of actors in a request. Not with children's pictures. Invented people only.
5. **It will be said.** YouTube and others ask whether realistic pictures were made by a machine: yes. Some licences demand it too. Marks that a model puts into its clips stay in.

## Order of work

1. **Plan the cut first.** The generated shot is two to five seconds between shots of your own: what must fit at its first and its last picture? Light, side, direction of the look, lens, height of the camera.
2. **Build it grey.** `clay --move` (skill `start`) gives the camera move, the sizes and the timing in seconds of computing. This preview steers the model: [references/steer-with-a-grey-preview.md](references/steer-with-a-grey-preview.md).
3. **One still first.** The first picture of the shot, as it shall look: from your own render, or made with an image model. Approve it before any video is made: stills cost little.
4. **Write the request** in facts, not in adjectives: [references/how-to-ask.md](references/how-to-ask.md).
5. **Small and short first**, three seeds, the same request. Choose by what the face and the hands do in motion, never by a still.
6. **One change at a time.** A card for every try: wanted, came, drifted, lesson; the bad ones too.
7. **Check it** (below). Only then the large version.
8. **Make it belong:** measure its brightness and greens against its neighbours (`ruler`, `greens`, skill `look`), give it the colours of its neighbours (`cutting colour`, skill `edit`), your own sound (skill `audio`), one grain over everything at the very end.

## Which model

| you want | take (January 2027) | why |
|---|---|---|
| a grey preview turned into a filmed-looking shot, camera kept | LTX-2.5 with its add-on **Layout-To-Render**; or LTX-2.3 with Union Control (depth, edges, pose) | made for exactly this; up to 3840 x 2176; also takes and gives light as EXR |
| the same with a licence without conditions | **Wan2.2-Fun Control** (depth, pose, edges; also a camera path) | Apache 2.0 for code and weights; 1024 pixels, 81 pictures at 16 a second |
| a still that comes to life, small card | Wan2.2 TI2V-5B: 1280 x 704, 24 a second, 24 GB of memory | Apache 2.0 |
| sound and lips together, MIT licence | Kandinsky 6.0: 5 s, first and last picture, Full HD by its own enlarger | MIT; on an RTX 4090 3.5 min (Lite, distilled) to 6.4 min (Pro, distilled) for a clip in Full HD |
| another angle of a clip you have | ReCamMaster | small open version only |

All of them also run in ComfyUI (GPL-3.0), which can be steered by files without its page. Details, sizes, what each licence wants: [references/models-and-licences.md](references/models-and-licences.md).

## Checking a generated clip

Treat it like footage of a stranger. **Look at it in motion, at half speed, with the sound off, three times**: only the face, only the hands, only the background.

| look for | how |
|---|---|
| the face becomes another one, teeth and ears change | first, middle and last picture side by side at full size; then in motion: stills alone have fooled experienced people |
| fingers melt, a thing passes through a hand, a cup fills by itself | `viewings` (skill `check`), subject = the hands |
| things appear, vanish, change their number | count them in the first and the last picture |
| people in the background are twins, or walk in step | third viewing, only the background |
| hidden cuts, a jump in the camera | `cuts` (skill `edit`): a clip ordered as one shot must have none; `camera_path` (skill `story`) against the preview |
| it is softer than your own shots | `cutting look` (skill `edit`) for size and pictures a second, a piece at full size beside your own shot; 720p enlarged to 4K stays 720p: then it gets a small place in the picture, a short time, or a soft medium (`old_camera`, skill `look`) |
| it drifts from your camera | lay the preview half transparent over it at three moments |
| advertisement colours, light from everywhere | `ruler`, `greens` against real photos |
| repeated movement after four or five seconds | use the first three seconds |
| sounds, music, words nobody ordered | throw the sound away and make your own |

A clip that needs more than four rounds is the wrong shot: cut earlier, show the reaction instead of the action, or build it.

## What goes wrong

| sign | cause | cure |
|---|---|---|
| "cinematic, photorealistic, 8k" gives a perfume advertisement | adjectives steer towards advertising pictures | place, hour, weather, camera, one event, wear, sound |
| the camera does what it likes | three moves in one request, or the move stands last | one move, named first; better: the grey preview |
| another person in every clip | the model knows nothing of the clip before | the same words for the person, copied, in every request; reference pictures with a stated role; one person, one clip |
| the last picture as the next first picture still gives another face | it fixes the pose, not the identity | hide the joint: cut to something else in between |
| warm yellow skin, waxy faces | style words, "beautiful light", too long in the computing | name one lamp, its side and its colour; ask for ordinary people in worn clothes |
| refused request | a famous name, a news desk, a child, unclothed wording | change one thing at a time |
| the model needs more memory than the card has | the full version | the distilled or fp8 version, offloading, a shorter clip; close other programs first |

## Pages

- [references/models-and-licences.md](references/models-and-licences.md): models, sizes, times, licences in plain words, hosted services.
- [references/steer-with-a-grey-preview.md](references/steer-with-a-grey-preview.md): depth, pose, first and last picture, sizes and numbers of pictures, putting the result back.
- [references/how-to-ask.md](references/how-to-ask.md): the request, an example, faults and their cure.

## Sources

The method of requests is digested in our own words from: [visual-skills](https://github.com/smixs/visual-skills) by Serge Shima (CC BY 4.0), [muse-video-prompt-skill](https://github.com/masonmosen/muse-video-prompt-skill) and [muse-realism-studio](https://github.com/masonmosen/muse-realism-studio) by masonmosen (MIT), [google-flow-scripting-skill](https://github.com/agbelemi/google-flow-scripting-skill) by agbelemi (MIT), [ai-video-prompting](https://github.com/raphaelbgr/ai-video-prompting) by raphaelbgr (MIT), google-flow-prompting in [skills](https://github.com/krishamaze/skills) by krishamaze (MIT), guwen-cinema-studio (MIT). Outside projects: [resources/ai-video.md](../../resources/ai-video.md).
