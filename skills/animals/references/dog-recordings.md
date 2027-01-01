# The recorded dog: what is where

51 recordings, 41 minutes, 60 pictures a second, one dog of 50 cm. `dog.recordings()` lists them; the beginning of a name is enough. CC BY-NC 4.0 (Zhang, Starke, Komura, Saito 2018).

| wish | recording, seconds |
|---|---|
| walk, straight, 9 m | `D1_007` 1.4 to 9.7 (the `walk` of `go`), `D1_ex01` 2.9 to 8.7 |
| trot, straight | `D1_009_KAN01_002` 3.7 to 9.0 (`trot`), `D1_045` 2.5 to 6.5 |
| canter, gallop | `D1_010_KAN01_003`, `D1_010_KAN01_002` |
| walks in curves | `D1_055` 112 to 117, `D1_ex05` 43 to 51, `D1_053_KAN01_001` 12 to 20 |
| stands still, looks about | `D1_001`, `D1_ex06` |
| **walks in, lies down (front legs first), looks about, gets up, walks on** | `D1_061` 40.5 to 52 (lies 42.8 to 50.2; looked at with fur, good from the side) |
| lies, found by the height of the hips, not looked at | `D1_061` 54.3 to 68.7, 112.4 to 126.1, 165.7 to 192.1; `D1_045` 5 to 22; `D1_013` 31 to 40; `D1_ex05` 16 to 27 |
| **stands, jumps off its hind legs, trots to its person, stops, looks up** | **`D1_061` 20.2 to 26.2** (turns by 80 degrees at the start: `straight=1`) |
| stands 2.6 s, starts to trot straight ahead, 9 m | `D1_009_KAN01_001` 0 to 9 |
| trots straight, stops, looks up | `D1_ex03_KAN02_013` 5.6 to 9; stands, looks up, small steps, tail in motion 8.4 to 33 |
| stops with its nose on the floor | `D1_061` 151.5 to 155, `D1_ex03_KAN02_001` 22.3 to 26.4 |
| front paws up, as if on somebody's knees (by numbers, not looked at) | `D1_059` 16.7 to 20.2, 21.8 to 24.4, 26.4 to 28.5; `D1_086` 14.2 to 19.2 |
| lies like a sphinx, then stands | `D1_005` 5 to 14; awake, head up: 0 to 13 |
| lies on its side, lifts the head | `D1_006_KAN01_002` 0 to 9 |
| sits, gets up, walks off | `D1_008_KAN01_001` 0 to 8, `D1_025` 0 to 9, `D1_013` 0 to 9 (sitting still: better `dog.act(d, "sitting")`) |

**How to search:** ask for numbers, not names. Speed and height of the hips over all recordings gave 11 starts ("stands, then faster than 1.2 m/s") and 21 stops in one go.

## Several recordings as one movement: `dog.chain`

`parts`: recording, from, to (its seconds), and if wished `dict(rate=, blend=, slack=)`. The next part begins where the dog stands and moves most alike (searched `slack` seconds to both sides); both are faded into each other over `blend` seconds; a paw that has to stand elsewhere takes a small step.

1. **First look for one recording that does it all.**
2. **The room is too short?** Take one stride out of the run: the same recording twice, `("D1_061", 20.7, 22.7), ("D1_061", 23.2, 25.6)`. The seam lies in the middle of the trot and cannot be seen (43 m/s2 at the joints there, 41 elsewhere). Standing to standing: `blend=.9, slack=.5`.
3. `to`, `by`: where its body is at which second. `stretch` in the answer says how much the steps were lengthened or shortened: .8 to 1.25 looks right, otherwise take another part. `straight=1` takes out the curves the real dog ran. `stay=.3`: afterwards it stays where somebody holds it.
4. `rate=1.18` for walking and running: small animals step faster.
5. **`life`**, as keys (second, value): `wag` 0 to 1 (a curled tail TIPS from side to side, the hips go against it), `look` a place, a function of the picture, or None (as recorded: the best, when the real dog looked at somebody), `ears` 1 = laid back as a Shiba greets its person, -1 = pricked, `mouth` 0 = shut: a dog at rest has its mouth closed.

## Lying, sleeping, waking up

```python
r = dog.play(d, "D1_061", start=40.4, seconds=9.2, life=dict(mouth=[(0, 0)], chin=[(0, 0), (4.3, 0), (5.5, 1)],
             eyes=[(0, 0), (7.0, 0), (7.45, 1)], breath=[(0, 6), (3, 6), (6, 4)], rate=21, sigh=[5.9]))
# walks in, lies down, lays its head on its paws, sighs, closes its eyes
```

- **The body rests on the floor by itself.** Our dog has other bones than the recorded one: its breast hung 2 to 3 cm above the floor, elbows and hocks stuck 2 cm in it, the nose went 17 mm into it when it bowed. That is built in now.
- `chin` 1 = the head lies on the paws: the neck stretches forward and down, the head stays level and stops moving. Ways in and out: about a second. `eyes` 1 = closed. `breath` how far the ribs go out in mm (4 asleep, 6 after running), `rate` breaths a minute, `sigh` a deep breath in and a long one out begins at that second.
- Head low in the recordings: `D1_061` 42.7 to 50.3, 54 to 69, 112 to 126, 166 to 184; `D1_ex02_KAN02_001` 69 to 81. Awake with the head up: `D1_ex02_KAN02_001` 0 to 45, `D1_045` 0 to 2.2 (then it gets up and walks off).
