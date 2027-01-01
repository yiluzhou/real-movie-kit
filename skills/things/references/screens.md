# Screens in a film: phone, computer, terminal, lit sign

![A phone with messages on a table by the window](screens.jpg)
*Table: Poly Haven (CC0), apple: NVIDIA SimReady Assets (CC BY 4.0). The talk is `examples/screens/messages.json`; for a laboratory program see `viewer.json`, its cells are our own drawing.*

Invented content, no real brand, every movement a formula of the time. Three steps:

```bash
python kit.py run screen_film CONTENT.json FOLDER --from 1 --to 145 --fps 24          # pictures of the screen: 6 s of film in 5 to 14 s, no graphics card
# in the build script:  p = screens.phone("Phone", "FOLDER", at=(0, 0, .75), turn=14, nits=400); screens.start(p, 48)
python kit.py run screen_lay PLATE FOLDER OUT.mp4 --camera                            # only for a camera that stands still: one rendered picture is enough
```

## What the text file says

`t` is always the second at which something happens. Copy from `examples/screens/`.

| kind | what | content |
|---|---|---|
| `messages` | a phone with a talk in short messages (390x844) | `list`: {t, who: me / you / time, text, typing: seconds of the three dots before it}; t below -5 = stands there from the start. `write`: {t, text, sent, speed}: what is being typed below. `name`, `hour`, `minute`, `charge` |
| `viewer` | a program on a laboratory computer (1600x900) | `picture` (any still), `scale`, `scale_px`, `rows`: {label, value, unit, digits, t, for}, `plot`: {points, x, y, yticks, t, for}, `run`: [from, to] of the bar, `mouse`: [{t, x, y, click}] |
| `terminal` | typed lines and answers (900x560) | `lines`: {t, text, type: true = typed by a hand} |
| `sign` | lights in 5 x 7 dots (1440x140) | `text`, `cols`, `rows`, `speed` (columns a second; without it the text stands), `color` |

- **Honest numbers.** What a laboratory program shows in a science film are true values of the study, or the picture says that it is an example (`status`). A value never runs past its end.
- **Typing** is uneven as with a real hand, 6 to 8 letters a second on a phone, longer after a full stop; the same for the same text. `sent` of the field = `t` of the message.
- **Time to read:** half a second and .3 s for every word; letters at least 2.6 % of the picture height. A phone in a hand at 1.5 m cannot be read: show it once large, or let the face tell it.

## How bright

| | nits |
|---|---|
| phone in a dim room, by day, in the sun | 80 to 150, 300 to 500, up to 1500 |
| computer monitor | 120 to 250 |
| television | 200 to 400 |
| lit sign by day, at night | 1000 to 5000, 300 |

1000 nits = 1 unit of glow. The camera exposes for the room, so in a dark room the screen has to be turned down, as its owner would do.

## Movement

Springs (stiffness, damping): a new message 420, 40 (no swing, at rest after .3 s); its bubble 520, 30 (swings 4 % over). Mouse: fast start, soft end, slightly bowed path, .25 to .9 s by distance. The dark bands that wander over a real screen in a real camera are left out on purpose: they look like a fault.

Measured: `screen_lay` against the fully rendered picture 1.7 of 255 off on the screen, 1.2 elsewhere. What it leaves out is the glow of the screen on its surroundings.
