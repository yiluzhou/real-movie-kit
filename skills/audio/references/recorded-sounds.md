# Recorded sounds: where from, how named, what allowed

Measured here unless marked "read".

## Where to look, in this order

1. **Your shelf** (`my_sounds find door creak`). It grows with every film; after a few films most things are there.
2. **A phone.** The best source for a quiet room, a certain door, somebody's own steps. Close to the thing (20 to 50 cm), everything else off, 10 seconds of the room alone at the end, five tries of the same thing. Licence: own.
3. **Sonniss** (`sonniss`): 7,492 recordings by professionals, about 5,400 for everyday films. Strong: doors, steps, cars, weather, animals, machines, kitchens. Rare finds: heartbeat through a real stethoscope, water in a small pipe, a storm that goes while blackbirds sing. Thin: a quiet room at rest, children who laugh, a dog that sighs.
4. **Freesound through Openverse** (`find_sound`): millions, every quality. Search what one would hear ("glass shatter on stone"), not a mood.
5. **Calculated** (`sfxkit`): only for titles, labels, drawings.

## From the net onto the shelf

```bash
python "$KIT/kit.py" run sonniss find door wood --max 10                  # numbers, MB, names
python "$KIT/kit.py" run sonniss look 1234 1240                           # seconds, channels; warns of empty files
# tell the user: these files, so many MB, this licence. After the yes:
python "$KIT/kit.py" run sonniss get 1234 1240 --to FOLDER
python "$KIT/kit.py" run sound_card FOLDER --sheet OUT.png                # LOOK at the picture
python "$KIT/kit.py" run my_sounds add "FOLDER/Name.wav" door_patio --shelf house --what "patio door of wood and glass, high creak" --parts open,shut
python "$KIT/kit.py" run listen_page OUT.html --names door_patio          # the user hears it
python "$KIT/kit.py" run my_sounds check
```

`add` measures the file, finds the sounds in it, copies it, and reads licence and source from the list beside it. When it finds another number of sounds than you have names, it prints them; then give them exactly: `--part shut=2.10,3.60,2.38` (from, to, hardest moment).

**Names lie.** Of 95 files chosen by name: one empty (notes, no sound), two far too quiet, four something else (a "boiling pot" that is a dull hum, a "whimper" that is a huff). So describe what the picture and the user say, not what the file was called.

**How to read the picture:** lines on top of each other = voice, animal, creak; a wall from bottom to top = a hit; a cloud = rain, wind, cloth. Steps in a hall show a tail after each wall.

## The table

`sounds.json` on the shelf, one entry a line; an example with made-up sounds: `data/sounds_example.json`.

| field | meaning |
|---|---|
| `name`, `shelf`, `what` | plain words; `find` searches all three and knows other words for the same thing |
| `file`, `seconds`, `channels` | measured |
| `parts` | `{"shut": [from, to, hit]}` in seconds of the file; one sound alone has only `hit` |
| `bed` | `[from, to]`: even, may go under a whole scene; made longer without a seam |
| `soft` | list of parts without a hard moment (a creak): `check` does not look for a hit there |
| `low` | everything below so many Hz is cut (default 40) |
| `side` | left or right: this side only, because a phone would lose the sound of both |
| `rate` | speed: 1.2 turns the 50 Hz hum of a European fridge into an American one |
| `hear`, `weak`, `note` | seconds for the listening page; better take another; remarks |
| `licence`, `source` | never empty |

## Licences

| | in a film | name needed | hand the file on |
|---|---|---|---|
| own, CC0 | yes | no | yes |
| CC BY | yes | **yes**, `my_sounds credits` prints the lines | yes, with name |
| CC BY-NC | only if the film earns nothing; the tools leave it out | yes | |
| Sonniss 2.0 (27 August 2026, read on 2027-01-01) | yes, also paid | no | **never, also not changed**; no AI training |
| no licence given | no | | |

With Sonniss sounds on the shelf, neither the shelf nor a `listen_page` with them goes into a public place or repository. A finished mix in a film is fine; a file with one of the sounds alone is not.

**Somebody speaks?** Before a street, a crowd, playing children go into a film: `spoken`. A voice 10 dB below the street is still understood, 20 dB below it is not noticed.
