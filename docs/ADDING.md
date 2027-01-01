# How to add or change something in this kit

For agents and people. The rules keep three promises: a new agent finds the right tool in seconds, every tool runs on any computer, and every maker is named.

## Where things go

```
kit.py               the one command: find, show, run, get, test ...
lib/                 moviekit.py and moviekit.mjs: where the kit, the store, programs and scratch folders are
setup/downloads.json everything big that is fetched, never copied into the kit
setup/patches/       small changes to fetched projects
skills/NAME/         one category = one Claude skill
    SKILL.md         when to use it, in which order, which tool, what goes wrong. At most about 200 lines
    references/      longer pages, read only when needed. At most about 300 lines each
    scripts/         the tools (flat; every file name exists only once in the whole kit)
    tests/           test_*.py, test_*.mjs
    examples/        small complete scenes to copy from
    data/            small tables
resources/           outside projects by category (catalog.json is the source, the .md files are written from it)
resources/sources.json   who made what we learned from: the source of CREDITS.md
```

Nothing above 300 KB except by necessity. Pictures: JPEG, at most 1600 pixels wide, at most 200 KB, only where a picture says more than words.

## A tool

Python, one file, one job. It starts like this:

```python
"""Says in one sentence what it does and for whom.

If needed a second paragraph: why it exists, how it works, what it cannot do.

    python kit.py run sunplan SCENE.blend -- --hours 8-18 --out OUT.mp4        what this call gives
    python kit.py run sunplan ...                                              another typical call

    --hours 8-18     from when to when
    --out FILE       film or picture

Measured: 0.1 to 0.3 s a picture, processor only.
"""

# kit: runs=blender needs=library card=no test=test_sunplan from=sculta

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
```

**The head is the manual.** `kit.py show NAME` prints it, and `kit.py find` searches its first sentence. Lines of at most 120 characters. Calls are written with `python kit.py run NAME ...`, for modules with

```python
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, real_light as rl      # KIT = folder of this kit
```

**The kit line** (one comment line, read by `kit.py`):

| key | meaning |
|---|---|
| `runs=` | `python` (basic environment), `torch`, `optics`, `voice`, `kimodo` (other environments), `blender` (started with Blender: `kit.py run NAME SCENE.blend -- ARGS`), `module` (imported in a Blender script), `module-python` (imported in plain Python), `node`, `bash` |
| `needs=` | names out of `setup/downloads.json`, with commas. The environment itself is not listed |
| `card=` | `no`, `optional` (faster with an NVIDIA card) or `yes` |
| `test=` | name of the test file without ending, or `self:--test` if the tool tests itself with that argument |
| `slow=` | for tests above 60 s: how long, for example `slow=120s` |
| `from=` | ids out of `resources/sources.json` whose code or idea is inside |

**No fixed paths.** `moviekit.tool("ffmpeg")`, `moviekit.tool("blender")`, `moviekit.python("torch")`, `moviekit.store("moge", "weights")` (a download; the error says how to get it), `moviekit.temp("name")` (scratch), `moviekit.skill("light", "data")`, `moviekit.font(bold=True)`. Importing `moviekit` also makes every other module of the kit importable by name. In Node: the same names in `lib/moviekit.mjs`, packages with `need("three")`.

**Works everywhere:** `os.path`, no `.exe` in names, no shell tricks. Tested on Windows 11 with Blender 4.5 LTS; say so if something cannot work elsewhere.

**Processor first.** Whatever can run without a graphics card does. A long job can be stopped and goes on where it was.

**Code:** one statement per line, lines of at most 120 characters, comments that say why.

## A test

Every tool that computes something has a test against a known truth: a formula, a made-up scene with known numbers, a fault built in on purpose. It prints `TEST ok ...` or `TEST BAD ...` for each point and ends with **`ALL RIGHT`** or `WRONG: ...`. No graphics card, under a minute if possible. `python kit.py test NAME` runs it. A tool without a test says in its head what was checked and how.

## A skill page

`SKILL.md` begins with

```yaml
---
name: light
description: What it does and WHEN to use it, with the words a user would say ("looks flat", "too dark"). At most 900 characters.
---
```

then: the idea in three sentences; **order of work**; a table "when you want ... / use ..."; the recipe that worked; numbers to hold on to; **what goes wrong** (the most valuable part: cause, sign, cure); honest limits; list of its pages; sources.
Commands use `KIT="${CLAUDE_SKILL_DIR}/../.."` and `python "$KIT/kit.py" ...`.

**Words:** plain English, short sentences. What was measured gets its number; what was only read says so ("read, not tested"); what is opinion says so. No advertising, no "photorealistic, cinematic, stunning".

## A download

`setup/downloads.json`, one object each:

```json
{"id": "cloud-atlas", "name": "Cloud Atlas", "what": "draws skies with real clouds", "licence": "MIT; its pictures CC0", "size": "60 MB",
 "git": "https://github.com/OWNER/NAME", "commit": "full hash that was tested", "only": ["folder/"], "check": "file/that/must/exist",
 "then": [["npm", "ci"], ["npm", "run", "build"]], "after": ["node-modules"], "skills": ["light"],
 "name_them": "line for the description of the film, if the licence asks for it", "note": "what one has to know before"}
```

or with files: `"files": [{"url": "...", "sha256": "...", "strip": 1, "into": "folder", "as": "name.bin", "unpack": false}]` (per system: `{"windows": [...], "linux": [...], "macos": [...]}`). `"kind": "env"` with `python` and `packages` for a Python environment; `"kind": "by-hand"` with `steps` where a person has to accept terms. Small changes to a fetched project: a patch file, `"patches": ["setup/patches/NAME.patch"]`. Always a fixed version and, for files, a checksum.

Nothing is fetched without the user's yes. Nothing is fetched whose licence is unknown.

## An outside project

`resources/catalog.json`: see the fields of any entry. Licence of the code AND of the weights or data, read on the makers' page, with the date. Verdict: `use`, `try`, `watch`, `avoid`, and why. Then `python setup/write_pages.py`.

## Naming the makers

Whoever's code, numbers or idea went into something stands in `resources/sources.json` and at the top of the file that uses it. Adapted code keeps its licence note. A project without a licence: only its ideas in our own words, never its code or text. **This repository is MIT:** adapted code may come from MIT, BSD, Apache 2.0, CC0 and the like. GPL code, and our own code written after GPL code, does not come in: name the program in the catalogue and let the kit work with the files it writes, as `develop --table` does.

## Before a commit

`python kit.py index`, `python kit.py test`, `python setup/write_pages.py`. No names of persons, computers or local folders, no pictures with real faces, number plates or brands, no key or password.
