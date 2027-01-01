# Looks for graphics films

Twelve families. (T) = drawn here, the rest is digested from the style notes of [explainer-video](https://github.com/doorlessai/explainer-video) (MIT, 133 templates in Three.js and canvas) and arranged by what they can do. Take the habit, not the sign: no channel's name, mascot, title lettering or music.

**How to choose:** by the question, not by taste. Where? a map. How is it built? cut it open. How much? one honest graph or a size comparison. What happened? a board or a timeline. Why does that feel so? drawn figures. Look at two families as stills before deciding.

Write the look down in six lines and keep them: ground, two colours and one accent, line width, letters, light, how things move.

| family | good for | what makes it work | what breaks it |
|---|---|---|---|
| **flat shapes, rich colour** (T: `ice_floats`) | science, health, money for everyone | few large shapes, one accent, light from one side drawn as a second tone; small living details | tiny details, gradients everywhere, figures without a job |
| **white paper, black line** | humour, behaviour, mathematics | one hand, lines 4 to 7 pixels wide in Full HD, much white, long dead pauses, a hard cut to something loud | shaking lines, too many colours, a joke explained |
| **paper, press photo, marker** | society, cities, politics | real photos with a white rim, one marker stroke exactly on the spoken word, yellow strip under one name | torn edges everywhere, photos without a licence |
| **map from above** | trade, war, borders, journeys | one move from the whole to the spot; the rest goes dark; names follow their place; one route at a time | the world map for three seconds, ten routes at once, borders of the wrong year |
| **map table** | battles, tactics | blocks for units, arrows that grow, each move after the one before, a clock | everybody moves at once, no scale, no north |
| **board with threads** | investigations, fraud | documents one can read, one thread for each proven link, the camera follows the thread | real persons accused by a red line: only what a court or a source says, and say who says it |
| **room seen from above, cut open** | accidents, crimes, houses | true sizes, one person = one figure with a name, the same second from two sides | gore, guessed details drawn as if they were known |
| **machine cut open** | how things work | it works once as a whole, then it opens; each part moves the way it is taken out; part, name, job | parts that pass through each other, glowing for no reason |
| **size beside size** | large numbers, space, money | one familiar thing stays in the picture, equal steps in proportion, real shadows on real ground | changing scale without saying so |
| **one number, one graph** | data, results | the finding as heading, axes first, all in grey and one in colour, the source on the screen | bars that do not stand on zero, races of invented data |
| **product on a table** | launches, tools, apps | daylight, the real screen large, one action, one result, ends after 20 to 40 s with name and address | floating glass panes, feature lists, a number nobody can check |
| **words on the beat** | openings, music, advertising | one word at a time, cut exactly on the beat, two sizes, two colours | more than 20 s of it; flashing more than three times a second |

## Openings that hold (the first three seconds)

- **Two things that do not fit together:** the price beside what it really costs; a heavy thing that floats.
- **Two lines that start together** and part: what happened there?
- **What everybody believes**, and then a line through the one wrong word.
- **Something from the kitchen beside something huge.**
- **From the world to one narrow place** through which everything has to pass.

The first picture already moves and holds the thing itself; no "welcome", no logo. The question is answered later, not at once.

## Product and launch films

1. What is the annoying moment? Show it in one action, 3 s.
2. The same action with the tool, real screen, no cut in the middle.
3. The result as a thing one would want to have.
4. Name, one line, address, 2.5 s dead still.

Out of a repository: read its README and its start commands, run them, film the true output (`screen_demo` for web pages; `screens terminal`, skill `things`, for the command line). Nothing on the screen that the program does not really print. Numbers only with where they were measured.

## Three ways to draw them

- **Canvas** (`studio/flat.js`): shapes, maps, many small things, motion blur. Best first choice.
- **HTML and SVG** with `window.at(t)`: long texts, tables, screens, things an editor shall change later. No motion blur: keep moves below a third of the picture width a second.
- **Three.js or Blender**: real depth, shadows on the ground, cut-open machines. A flat film may hold one such shot; keep ground colour and light the same.

The templates themselves can be used: `git clone https://github.com/doorlessai/explainer-video` (300 MB, MIT; ask first). **Some templates hold photos of faces, signs of companies and demo numbers: the open licence of the code does not cover them, replace them.** Its pages are filmed in 4K by `frames "CLONE/styles/NAME/demo/index.html?capture=1" OUT.mp4 --root CLONE` (tried with a drawn one: 1.3 s a picture; those in 3D need `npm install` in the clone first, not tried); its own program makes Full HD. Its default voice goes over the internet to a service of Microsoft; the text leaves the computer.
