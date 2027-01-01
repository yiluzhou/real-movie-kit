# Engines, samples and time

Where the seconds of a picture go, and which of them one can save without seeing it. All numbers were measured in Blender 4.5 on an RTX 3090 unless a line says otherwise; *read* means read, not tested.

1 how long will it take - 2 Cycles or EEVEE - 3 how many samples - 4 cleaning the noise - 5 light that makes noise: portals, lamps, clamp - 6 time before the first ray - 7 memory - 8 cards - 9 4K and files

## 1. How long will it take?

- **Measure in final quality, never in small.** One typical picture and the heaviest one of every shot, at the full size and with the final samples, nothing else on the card. The slowest shot decides the night, not the average: its seconds times its length.
- Pure card time stands in Blender's own words, from "Sample 0" to "Finished". First estimates of ours were half of the truth, because later stretches of a shot were heavier than its beginning.
- One minute of film has 1440 pictures at 24 a second. At 10 s a picture that is 4 hours, at 60 s it is a day.
- Promise a time only after the first sixth of the film is drawn. `render_film` prints it then, out of the last twenty pictures.

| example | time a picture |
|---|---|
| furnished kitchen, 1920 x 1080, 128 / 160 samples | 10.4 / 12.7 s |
| laboratory bench, 4K, 192 samples, card shared with two other renders | about 3 minutes |
| ten furry figures in a street, 4K, 12 samples | 11.4 s, of these 10 s the card at 99 % |

## 2. Cycles or EEVEE?

Cycles for everything that shall look recorded: light that lands a second time comes by itself. EEVEE is worth a test for **moving previews of simple outdoor scenes**, and sometimes for nature:

| scene | Cycles | EEVEE | looks |
|---|---|---|---|
| wood of 60 trees, 960 x 540, 12 samples, card busy | 5.5 s | 0.9 s | nearly the same |
| furry figures on a street, 430 x 242, one program for each picture | 1.0 to 1.5 s | 1.2 to 2.0 s | fur changes its colour, shadows and the light inside a bus are different |
| the same, one program for all pictures | 0.8 to 1.3 s | 0.5 to 1.1 s | as above |

The first EEVEE picture of a new program takes up to half a minute (shaders). Workbench was no faster with such scenes and shows no colours. So: try one picture of each, side by side, before you build anything on it.

**What does make previews faster:** one program for all pictures of a shot, and every 4th hair, twice as thick: together 0.58 instead of 0.84 s a picture at 430 x 242 with three programs side by side (two programs 0.74, one 0.80). 8 to 12 samples with cleaning are enough there. For movement alone draw the grey model (`clay --move`, skill `start`): 0.2 s a picture on the processor.

## 3. How many samples?

A still never shows it: after cleaning, soft patches of 50 to 100 pixels are guessed anew in every picture, and the wall crawls. Measure it with `enough` (skill `check`): it draws pieces of one picture twice with different noise.

| what is left after cleaning, soft part, steps of 255 | |
|---|---|
| below 0.35 | nobody sees it |
| 0.5 | fine in a daylight kitchen (160 samples at 1080p; 48 samples: 0.8) |
| above 0.8 | walls boil |

- 4K with 12, 24 and 256 samples compared, street with furry figures: blotches of more than 3 of 255 in 9 to 19 % of the picture with 12 samples, 4 to 9 % with 24, 13 to 29 % with 8. Strongly patterned, moving pictures hide that; a calm white wall does not.
- **More pixels beat more samples at the same cost:** four times the pixels give the noise filter four times as much to hold on to. So rather 4K with 32 samples, shrunk, than 1080p with 128.
- `develop --calm 4` (skill `look`) halves the crawling afterwards, cheaper than twice the samples. It needs the film as pure light.
- **Adaptive sampling** stops at another point in every picture: dark walls flicker. Off for rooms; it helped only for glass. Outdoors it may stay on.
- Testing samples inside one running Blender: with persistent data it keeps the OLD number. Switch `use_persistent_data` off for such tests.

## 4. Cleaning the noise

| | |
|---|---|
| OpenImageDenoise, albedo and normal, prefilter "Accurate", quality "High" | 1.5 s for a 4K picture on the card |
| the same without prefilter | 0.5 s and the same error, except behind glass and in mirrors |
| on a processor | 25 to 30 s with 10 cores, 76 s with 4 older cores |
| OptiX instead | no faster for small pictures, looks a little different: never mix both in one shot |

It runs on NVIDIA cards from compute capability 7.0 on (2017). A GTX 10 card draws, but its processor cleans, and the card waits: [farm.md](farm.md), section "cards that cannot clean".

## 5. Light that makes noise

- **Portals** tell Cycles where the sky comes in. They change only the noise, not the light. Worth it in rooms that live from one or two small windows, useless with windows all round or strong lamps:

| place | noise with portals against without |
|---|---|
| small room, sky through one window | the same noise in 2.1 s instead of 11.3 s |
| a closed space with one open window, lamps off | 0.13 |
| the same with windows all round | 0.84 |
| three shots of a real film with ceiling lamps | 1.00: no gain, the lamps made 96 % of the noise |

```python
l = bpy.data.lights.new('portal', 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = width, height; l.cycles.is_portal = True
o = bpy.data.objects.new('portal', l); scene.collection.objects.link(o); o.location = middle_of_the_window
o.rotation_euler = direction_into_the_room.to_track_quat('-Z', 'Y').to_euler()        # it has to face into the room
```

  Trap: with persistent data a portal that is made or switched on after the first picture is ignored without a word. Proof that they work: the same picture with the same seed comes out different with and without them. Off for pictures from outside.
- **Where does the noise come from?** Light groups (`view_layer.lightgroups`), one picture with two seeds, compared group by group. Then improve that lamp, not all of them.
- **`sample_clamp_direct` 10.** Without a limit the edges of highlights turn into stairs; with 2.5 every highlight loses half its brightness and the picture looks dull.
- **Shadow linking** (`light_linking.blocker_collection`) made every picture six times slower; receiver linking costs almost nothing. Switch `visible_shadow` off on what must not throw a shadow instead.
- **A sky out of nodes** (noise clouds) is worked out again for every ray that bounces. Draw it once as a round picture and let only the camera see the real one: 12.2 s became 7.0 s, the same picture.
- Surfaces that glow a little (dials, screens, haze in a material) make Cycles send rays to each of them: `material.cycles.emission_sampling = 'NONE'` for all that light nothing.

## 6. Time before the first ray

With few samples the preparing takes longer than the drawing. Blender's own words say how long ("Synchronizing", "Updating").

- **Persistent data** saves about half a second a picture (17 s in one large set) and is **dangerous**: copies that share a mesh and carry a geometry-nodes modifier were missing in 17 of 50 test pictures, at random; without it in 0 of 31. In a film they blink. Only after 50 pictures in changing order were compared with a fresh program.
- Millions of points moved by geometry nodes cost 13 s a picture. What is far away and stands still goes into an object of its own: 1 s.
- A mesh with one user is sent to the card again for every picture as soon as anything in the scene moves. A second, tiny user far below the ground kept big ones there: 6 s a picture saved in one scene, nothing in another. Measure.
- **Subdivision** with its default "limit surface": a mesh of 150,000 triangles took 34 s and 7.5 GB. `use_limit_surface = False; quality = 1`: 0.7 s, 0.4 GB, the same picture.
- Moving meshes read from a network drive picture by picture: five times slower than from a disk of the computer itself.

## 7. Memory

- Main memory that counts is **what can still be reserved**, not what looks free. Below it Blender drops shapes without a word and shows an empty world. `render_film --memory 6` waits instead.
- One 4K Blender takes 3 to 5 GB of the card and 4 to 9 GB of main memory (textures of 4096 pixels 8.9 GB, of 2048 pixels 6.7 GB, enough for 1080p).
- **A full card does not fail, it crawls:** six or seven programs on 24 GB and everything became several times slower, without an error. At most four in 4K, and look at `nvidia-smi` before adding one.
- A program that changes its set from shot to shot keeps them all and grows by about 0.5 GB a shot: `--fresh 200`, or one program for four to six shots.

## 8. Cards

Blender Open Data, Blender 4.5, points (*read*, December 2026): GTX 1080 Ti 821, Titan V 1745, RTX 4060 3182, RTX 5060 3680, RTX 3090 5410, RTX 5070 6174. They compare the drawing alone; cleaning and preparing are not in them. Measured in a film: a Titan V beside an RTX 3090 added a quarter to a third.

- In 4K one program keeps a card busy (99 % for 10 of 12 s): a second one gains nothing. For small pictures two or three pay.
- With `--factory-startup` Blender draws on the processor and does not say so, until a script switches the card on (`render_film --gpu` does).
- On the processor a room needed 3.3 s for a million samples with 5 threads: good for small tests, not for films.

## 9. 4K and files

- **Keep long films as pure light** (`render_film --light`, or `record`, skill `look`): 15 MB for a 4K picture, and exposure, air, calm walls, look and grain can be changed in seconds without drawing again.
- Blender's multilayer EXR with cleaning on also stores "Noisy Image", a second copy nobody reads, and distance in 32 bit: 22 MB instead of 7 MB for 2560 x 1440. One film filled 378 GB that way. Keep only colour and distance.
- Judge every shot once at full size in 4K before the long render: most flaws (legs through a shell, cut ends of tubes, a texture that ends) cannot be seen at 960 pixels.
- 4K shrunk to 1080p is calmer than 1080p; enlarging 1080p to 4K is not 4K.

Sources: own measurements; the idea of portals, of drawing the sky once and of every sixth picture first after "gary-hometown-3d" by Gary Cao (code MIT, texts CC BY 4.0).
