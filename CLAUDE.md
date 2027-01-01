# Real Movie Kit: for the agent that works in this folder

This folder holds skills and tools for making films of every kind: films that look as if a real camera had recorded them (the deepest part), explainers and graphics, cartoons and songs, cut footage, upright shorts. Everything goes through one command (Python 3.9 or newer, nothing to install for it):

```bash
python kit.py find sun through a window      # tools, pages and outside projects for a wish in plain words
python kit.py show tells                     # the manual of a tool
python kit.py run NAME ...                   # runs it in the right program, scratch files stay in the store
python kit.py doctor                         # what is there, what is missing
```

**To make a film:** read `skills/start/SKILL.md` first. It finds the kind of film ([list](skills/start/references/kinds-of-film.md)), asks the right questions, gives the order of work and says which skill helps at which step. [INDEX.md](INDEX.md) lists every tool.
**To set this up on a computer:** follow [docs/SETUP.md](docs/SETUP.md) step by step.
**To add or change something:** [docs/ADDING.md](docs/ADDING.md).

## Rules

1. **Nothing is downloaded, installed or published without the user's yes.** `kit.py get NAME` shows what, how big and which licence; show that to the user, then repeat with `--yes`.
2. **Licences are part of the work.** Before a film goes online, run `python kit.py run library credits FILM.blend` and read `name_them` in `setup/downloads.json`: whose names have to stand in the description? Non-commercial weights and sounds do not belong into a film that earns money.
3. **Real persons:** no faces, bodies or voices of real people are imitated or changed.
4. **Say honestly what does not work** before planning: faces and hands close up do not come out of code.
5. **Look at pictures, not at logs.** After every step look at a picture at full size, a few in a row for movement, and beside a real photo. Numbers of a tool are help, not proof.
6. **The user decides** at four points: the brief, the grey model, the small version with sound, the long render.
7. Long jobs: first one picture to measure the time, every sixth picture first, finished pictures are never drawn again, never stop programs you did not start.
