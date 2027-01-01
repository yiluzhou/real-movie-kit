---
name: cartoon
description: Animated films with figures - sing-along songs for children, cartoon animals and people in 3D, storybook scenes, funny shorts with characters. Use when somebody wants a cartoon, an animated music video, a nursery rhyme or kids' video, a character who sings, dances or talks, a mascot, when singing sounds like a machine, when a figure looks strange or frightening, when hands go through things, when somebody floats, when a song film is boring, or when words have to light up while they are sung. Says how picture, song and words fit together and what parents and children notice.
---

# Cartoon and songs

Nobody asks whether a cartoon looks real. They ask: **do I know who that is, does the thing named in the song really happen on that word, and is it fun to look at again?** Everything below comes from finished song films made with this way of working and from what the people who watched them said; (T) marks it.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show lit_words          # the manual of a tool; run NAME ... starts it
```

## Order of work

1. **The song first**: score, singing, band, and let the user listen to short samples early. [references/songs.md](references/songs.md). You cannot hear: they can.
2. **A table, one line for every sung line:** second, words, what one SEES on exactly these words, who, where. A line whose words name something that is not to be seen is not finished.
3. **The figures as stills**: two or three different looks of each on one page, standing, from the front and the side; the user chooses. Only then movement. [references/characters.md](references/characters.md).
4. **The places as stamps:** one wide picture for each verse, side by side, tiny. Do they look like different worlds? (T: a song that stayed in one place passed every check and was dull to watch.)
5. **Moving sketch** of the whole song with the sound, in grey or coarse, minutes to draw. The user watches it.
6. **Tests before the long render**: who is where at every cut (`shots_measure`, `shots_check`, skill `camera`), nothing through nothing, feet on the ground, every entrance as a row of pictures.
7. One wide, one near and one indoor picture in 4K. Then the small version of the whole film. Then the long render (skill `render`).
8. Words (`lit_words`), cover and description (skill `publish`).

## Which tool

| you want | use |
|---|---|
| mouth shapes for speech or singing, picture by picture, also as keys in Blender | `mouths` |
| clay with finger marks, cartoon colours with an outline, poses on twos | `handmade`; page [handmade-looks.md](references/handmade-looks.md) |
| cuts and steps on the beat | `beats` (skill `audio`) |
| sung words that light up, thin and half see-through | `lit_words` (skill `edit`); times from the score, or from `talk_words` |
| people of every age with recorded movement, clothes | skill `people` |
| fur, a dog that moves like one | skill `animals` |
| things that fall, swing, roll by themselves | `drop`, `swing` (skill `things`) |
| somebody missing after a cut, a covered face, a jumping bag | `shots_measure`, `shots_check` (skill `camera`) |
| flicker, a lamp missing in one picture | `picture_gate`, `mend` (skill `render`) |
| one frame of a dance looks wrong | `viewings` (skill `check`) |
| joining, sound, upright version | `cutlist` (skill `edit`) |

## What people noticed in finished films (T)

- **Things must do their job.** What wipes leaves it clean. Tears start in the eye. A door opens before somebody comes through it.
- **Nobody comes through something solid**, not even as a joke: an animal that burst out of a heap was seen as a mistake, not as fun. Everybody comes from somewhere one could be, on a way one could walk.
- **There are no tiny faults at hands.** A finger inside the thing it holds, a sleeve that cuts a wrist, an arm through a wall: found by the audience every time. A test for things in things, then eyes on every hand at full size.
- **Everything sharp, from front to back.** A blurred meadow reads as a bad picture, not as a lens.
- **The camera stays slow**, below .14 picture widths a second. Children and compression both need it.
- **Nothing beside the words pulls at the eye:** no hopping ball, no head that runs along the line.
- **No hole in the sound.** One second of silence meant as a joke was heard as a fault. Nothing below -34 dB for longer than .4 s inside a song.
- **Clouds stand free in the sky**, never through a roof or in front of a wall. Something to hold on to (the house, the heroes) stays in the picture, even when the sun comes out.
- **Known things look like the real ones**: vehicles, postboxes, uniforms of the country of the audience, without makers' names.
- **A joke that needs explaining is a fault.**

## For children

Ordinary care, before anything is drawn: nothing to copy that hurts (climbing, water without a grown-up, things in the mouth); seat belts, helmets, a grown-up near; no weapons, no fear that is not solved within the same verse; bodies of all kinds, clothes for playing; no flashing above three times a second; no request to buy, to subscribe, to touch the screen. Platforms ask whether a film is made for children: answer truthfully, comments and personal advertising then go off. Old songs are free only in words and tune: every recording and every modern arrangement has an owner.

## Limits

This skill has no ready singing figures: bodies come from `people` and `animals`, mouths for singing have to be modelled with the head (page on figures). A song of three minutes with furry figures in 4K is one or two nights on one large graphics card. Written from films with animals and children in a soft 3D look; flat drawn cartoons: take `graphics`.

## Pages

- [references/songs.md](references/songs.md): singing that sounds like people, feeling, breath, mixing, words to the beat.
- [references/handmade-looks.md](references/handmade-looks.md): clay, paper, flat colours: what makes them look made by hand.
- [references/characters.md](references/characters.md): figures people like, eyes, hands, movement, tests.

## Sources

Own films and what their viewers said. Rhythm and openings: skill `story`. Singing: [YuE](https://github.com/multimodal-art-projection/YuE) family and the other projects in [resources/audio.md](../../resources/audio.md).
