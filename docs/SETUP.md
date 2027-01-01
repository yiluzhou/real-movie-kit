# Setting up the kit on a computer

Written for the user's agent. The kit itself is small (a few megabytes of text and code). Blender, Python packages, models and objects are fetched from their makers, one by one, only when they are needed and only after the user's yes. Nothing is changed in the system: everything lands in one folder, the **store**, and deleting it undoes everything.

Tested on Windows 11 with an NVIDIA RTX 3090. Linux and macOS: written to work, less tested; `python kit.py test --quick` says what runs.

## 1. Ask the user three things

1. **Where may big files live?** A drive with at least 20 GB free; 100 GB is comfortable for real projects (objects, rendered pictures).
2. **What kind of film?** Then fetch only what these skills need (table below).
3. **Is there an NVIDIA card, and may it be used?** `nvidia-smi` shows it and who is using it. Nearly everything works without one, rendering is then slow.

## 2. Get the kit

As a Claude Code plugin (the skills are then there in every project):

```
/plugin marketplace add yiluzhou/real-movie-kit
/plugin install real-movie@real-movie-kit
```

or as a folder to work in, or to look at first:

```bash
git clone https://github.com/yiluzhou/real-movie-kit
cd real-movie-kit
python kit.py setup --store D:/movie-store          # any folder on the big drive
```

With the plugin, `kit.py` lies in the plugin's folder; each skill names the path (`${CLAUDE_SKILL_DIR}/../../kit.py`). `setup` is the same there; the settings are then kept in `~/.real-movie-kit/settings.json` and survive updates. Python 3.9 or newer is needed to start; if there is none, install [uv](https://docs.astral.sh/uv/) and use `uv run python kit.py ...`.

## 3. The basis

```bash
python kit.py get env-base blender                   # shows what, size, licence. After the user's yes:
python kit.py get env-base blender --yes
python kit.py doctor
python kit.py test light check                       # two minutes, processor only
```

- **Something is there already?** `python kit.py use blender "C:/Program Files/Blender Foundation/Blender 4.5/blender.exe"`, `use ffmpeg PATH`, `use env-base PATH/python.exe`, `use objects FOLDER` (a library of 3D objects made with this kit). All Blender tools were tested with **4.5 LTS**; with 5.x run the tests first.
- **Python version:** `env-base` wants 3.12 or 3.13. With [uv](https://docs.astral.sh/uv/) installed the right version comes by itself; otherwise the Python that runs `kit.py` is used.
- **Node.js** 22 or newer (<https://nodejs.org>) and Chrome, Edge or Chromium are needed for drawn skies, screens in films, sets to walk through and Three.js.

## 4. What the other skills need

`python kit.py list` shows everything with size and licence, `python kit.py list people` only what one skill uses.

| for | fetch | about | good to know |
|---|---|---|---|
| objects, surfaces, skies for any scene (`things`) | `nanolize`; single objects later with `run library get` | 16 MB + some MB each | Poly Haven, ambientCG: free of rights; NVIDIA: name the maker |
| drawn skies, screens, walkable sets (`light`, `things`, `start`) | `node-modules`, `cloud-atlas` | 45 and 130 MB | Node.js and Chrome, Edge or Chromium |
| furnished rooms (`places`) | `surfaces-rooms`; `room-lounge` or `room-restaurant` | 0.3; 4.5 or 2.5 GB when built | name Evermotion and EPFL |
| gardens, streets (`places`) | `surfaces-garden`; `citykit` | 190; 240 MB | |
| people (`people`) | `mpfb`, `makehuman-assets`, `nanolize`, `cmu-clips` | 380 MB | good up to a third of the picture height |
| clothes that fold; new movements (`people`) | `physika`; `env-kimodo`, `kimodo`, `kimodo-weights` | 11 MB; 2.2 GB | |
| a dog (`animals`) | `shiba`, `dog-motion` | 43 MB, 140 MB when built | the recorded movements are non-commercial |
| real clips and photos (`footage`) | `colmap`; one photo, places out of photos: `env-torch`, `moge` | 415 MB; 7.8 GB | the weights of MoGe are non-commercial |
| moving maps (`graphics`) | `node-modules`, `world-atlas` | 45 and 8 MB | borders are drawn as they are held in fact |
| sound (`audio`) | `sfx-kit`, `sonniss` | 56 MB | recorded sounds are fetched one by one |
| filmed talk cut by its words (`edit`) | `env-voice`, `whisper-turbo` | 7.8 GB | 4 GB of memory, no card |
| a narrator (`audio`) | `env-voice`, `qwen3-tts-voicedesign`, `qwen3-tts-base`; check of the words: `whisper-turbo` | 15 GB; 1.6 GB | made-up voices only, never a real person's |
| light patterns behind glass (`light`) | `env-optics` | 1.7 GB | NVIDIA card |
| wild nature (`nature`) | `ravine`, `cargo` | 1 GB to build | 4.5 GB of graphics memory |

Names and sizes change with new versions: `python kit.py list` is right, this table is a guide.

## 5. Show the user that it works

```bash
python kit.py run real_light -P skills/start/examples/workshop.py -- audit meter       # a small scene, measured like a real place
python kit.py run clay -P skills/start/examples/workshop.py -- OUT --move               # the same as a grey model with its camera move
```

Then open `skills/start/SKILL.md` and begin with the six questions.

## When something goes wrong

| sign | cause and cure |
|---|---|
| "... is not on this computer" | the message says the command; ask the user, then run it |
| a download stops | run the same command again, it goes on where it stopped |
| "the checksum ... is wrong" | the makers changed the file or the line is bad. Do not use the file; look at the makers' page, then correct `setup/downloads.json` |
| Blender draws an empty or wrong scene without an error | main memory is short: fewer threads (`-t 4`), smaller textures, close other programs |
| "no usable font found" | install DejaVu or Liberation fonts |
| a browser tool says `no Chrome` | `python kit.py use chrome PATH` |
| a page is drawn by the processor although there is a card | that is the default; `--gpu low` or `--gpu card` |
| Python waits 40 seconds for every download | the network offers IPv6 but does not carry it; use `curl`, or switch IPv6 off for the time of the download |
| tools of a skill are not found by name | import `moviekit` first, it makes them findable |

## Several computers

Other PCs at home can draw along: `skills/render/references/farm.md`. They are described once under `"farm"` in the settings file (address, user, folders, cards); the connection uses SSH keys, never a password in a file.

## Updating, moving, removing

- Update: `/plugin marketplace update real-movie-kit` or `git pull`; then `python kit.py test --quick`.
- Move the store: move the folder, then `python kit.py setup --store NEW_PLACE`. Python environments do not like to be moved: delete `store/env` and fetch them again.
- Remove: delete the store and the kit. Nothing else was written, except `~/.real-movie-kit/settings.json` when used as a plugin.
