# Cinema film colours, and other ready looks

On film **dark colours get richer, bright ones paler, as when light goes through three layers of dye.** That takes away the electronic look of a good picture; a plastic surface stays plastic.

This kit holds no film stocks. It reads colour tables (`.cube`), which other programs make:

```bash
python "$KIT/kit.py" run colour_table LOOK.cube                                             # which coding does this table expect?
python "$KIT/kit.py" run develop LIGHT_FOLDER --still 96 OUT.png --table LOOK.cube --coded vlog --side PLAIN.png
python "$KIT/kit.py" run develop LIGHT_FOLDER OUT.mp4 --table LOOK.cube --coded vlog --greens .9 --camera --calm 4
```

## Where a real film comes from

[spektrafilm](https://github.com/andreavolpato/spektrafilm) by Andrea Volpato computes negative, print and projector out of the makers' data sheets and writes tables. It is a program of its own under GPL-3.0, with its own environment (Python 3.13); nothing of it is in this kit. Ask your user before installing it. Its makers' commands, with [uv](https://docs.astral.sh/uv/):

```bash
uv tool install --python 3.13 git+https://github.com/andreavolpato/spektrafilm.git
spektrafilm-lut list film            # all films; list print: all papers
spektrafilm-lut build --film kodak_vision3_250d --print kodak_2383 --input vlog --output srgb --topology 1lut --resolution 65 --out FOLDER
```

Read in its manual on 2027-01-01, not installed by us. What we did test: a table of 250D on 2383 in V-Log coding, 65 steps, made on our own computer, against the direct calculation: 0.2 of 255 off on average, 99 % below 0.9.

Its tables are CC BY-SA 4.0: hand one on only with his name and this licence. Your films are yours. A friendly line for the description: *Film colours: spektrafilm by Andrea Volpato.* Do not write names of film makers into a picture or a title.

## Which film

- 250D: daylight, the all-round choice. 50D: bright sun. 500T, 200T: lamps, evening, night. All on the print 2383.
- Photo films on paper (Portra, Gold, Ektar): paler blacks, an album rather than a cinema. Slides (Kodachrome, Ektachrome): for a memory.

## Use it well

- A dark evening room: try `--ev .8`, otherwise the shadows close. Outdoors add `--greens .9`.
- A table at full strength tints dark greys blue-green and bright ones yellow. That is true film and can be too much: look at a grey wall, and show your user a clip with and without.
- A table holds colours only: no halo round lamps, no softness, no grain. `--camera` adds very fine grain and darker corners, `--glow .04` light round the brightest places.
- Free looks from the net mostly expect a finished picture: `--coded display`. Read their licence; many may not be handed on.
- A wrong `--coded` gives a pale or a far too hard picture. `colour_table` prints what a grey card becomes: 90 to 140 of 255 is right. If two fit, take what the maker of the table says.
