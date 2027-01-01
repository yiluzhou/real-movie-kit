# How wild places grow: rules and numbers

Learned from the source of "Ravine" by Diffusion Studio Inc. (MIT, commit 0aa45e9): name it in the description of a film that uses its shapes. After each rule stands the place in the code of the download `ravine`, folder `src/` (shaders: `shaders/`). † = counted in the exported data. **[own]** = our knowledge, not from that code, compare it with photos.

1 order - 2 rock - 3 plants - 4 where things grow - 5 what lies around - 6 colours - 7 ten rules - 8 an American forest edge

**Notation.** Metres, radians, Blender's axes, z up (the code has y up: Blender (x,y,z) = code (x,−z,y)). Height 0 = water. `R(a,b)` random. `S(a,b,x)` smoothstep, falling if a>b. `N(p)` value noise −1…1 on a 1 m lattice, standard deviation 0.37 (`math.rs:44`; Blender's Perlin noise spreads differently, so thresholds shift). `dist(p)` distance to the rock, negative inside (Blender: `BVHTree.find_nearest` plus the normal's sign **[own]**). `G` = 2.4 = golden angle, φ random phase. On a leaf t runs 0→1 from root to tip, u −1→1 across. **a = age inside one plant: 0 youngest, 1 oldest.**

`mesh`, `leaf`, `bark`, `rock`, `blow` of `ravine_to_blender` also serve new plants: give linear colour ×255, uv = ((u+1)/2, t) ×65535, bend = √(min(1, 0.71·length)·t). `rock` paints kind 0 as mossy limestone and 1 as sand; other kinds show your own colour.

## 1. Order (`lib.rs:25-91`)

1. Rock volume → mesh → joints, relief, moss cushions → flakes (35-41).
2. Search grid over the *displaced* triangles (44): every later root asks it for the true surface.
3. Water drains over the finished rock (45); sand (46).
4. Trees (49), seedlings (50), litter and roots (52), then wall plants (59-63).
5. Only now moss shoots (65): plants have darkened the rock below them, the shoots inherit that shade.
6. Stones (75), then water plants between them, sticks and drowned leaves on them (77-78).
7. Second flush of leaves (82), one skin for all branches (85), then moss and ferns on that bark (86). Last, contact shadows (89).

So: surface before root, large before small, bark before what grows on it.

## 2. Rock

A volume (distance field, 15 cm cells, `geology.rs:201`), so overhangs and caves are possible.

| Step | Numbers | Code |
|---|---|---|
| Walls | feet 4–9 apart, 5–12 high; lean back 0.17 per metre; waves 0.17·sin(2.3z); bulges ±0.5 over 7–10 | `geology.rs:5`, `geology.rs:252` |
| Blocks | 290 random, about 220 by hand. Half size s=0.43–1.57, across : up : along = 1 : 0.46–1.4 : 0.63–1.66, tilt ±0.4, centre 0.56s inside the wall. Rounded box, q = tilted place/size: `(max(abs(q).max(), .8*len(q), .63*abs(qx-qy+.3*qz))-1)*min(size)`, smooth union 0.13 | `geology.rs:292-315`, `geology.rs:1466` |
| Weathering | 0.39·N(.76,.72,1.32) + 0.19·N(1.4,1.7,3.8) + 0.12·N(4.85) in tilted coordinates; groove 0.13 deep every 0.40; notch 0.10 at the waterline; ×0.41 low down | `geology.rs:466-494` |
| Overhang | hard bed 1.05 thick, softer rock below 0.16–0.37 further back, seep under it | `geology.rs:835-847` |
| Cleaning | floating pieces under 64 cells vanish | `geology.rs:1234` |
| Joints | three families of parallel planes through the whole volume: normals (−.15,−.17,.98), (.32,−.91,−.28), (−.67,−.62,−.41), spacing 0.82, 1.47, 1.12, each ±30 %, bent ±0.28. They open and close along their way: 4–11 cm wide, 13–23 cm deep, one lip broken off 27 cm wide | `joints.rs:43-79`, `joints.rs:162-197` |
| Break faces | 7 cm high, 2–5 per metre, noise interpolated *linearly in tetrahedra*: flat faces, sharp edges | `joints.rs:89-134` |
| Skin | 0.032·N(3–6) + 0.016·N(9.7) + 0.011·N(18.8), less on narrow ridges | `relief.rs:421`, `relief.rs:179` |
| Flakes | 1,954†: cut by 7–16 random planes, half width .033+.224·rnd², flat, foot inside the rock, on rims of half-open joints without moss | `spalls.rs:25`, `spalls.rs:160-194` |
| Fineness | edges above 10, 5, 2.3 cm are halved, finest only at joints | `relief.rs:38-90` |

Creek stones (`deposits.rs:191-275`): unit sphere q → r = (1+.18N(1.7q)+.06N(3.1q)) / mix(1, len(q²), .16…1), one random flat cut at .64–1.08 (two above 2.6 cm), long : high : wide = 1 : .27–.81 : .47–.99, sheared ±.3.

## 3. Plants

Per plant vary φ, size, lean, one green; per leaf length, twist, fold, margin phase, brightness.

**Leaves**
```
blade (tree leaf, flora.rs:217), W = half width, b,c = -1..1 per leaf
  centre = p + t*span + 4t(1-t)*bend                  bend = .06-.24 of the length, upwards
  half width = W*sin(pi*t^(.97+.18b))^(.69+.12c)*(1.21-.44t)*(1-(.39+.13c)*S(.56+.13b,.98,t))
  height = half width*(fold*|u| + (.066 sin(23t+φ+1.3u)+.13 cos(8.4t+φ))*u² + twist*u)
           fold = .31±.09-.13t    twist = (-.42...51)*(t-.34)    colour *(.66+.42t), root *.55
leaf (broad, flora.rs:362): the same idea; heart form if W > .26 length:
  W*sin(pi*t^.66)^.66*(1.03-.61*S(.68,.93,t)), lobes reach back .86W*sin(2.5|u|)*S(.35,.035,t)
```
Far leaves are 2 triangles, near ones 19×5 corners (`flora.rs:236`).

**Ferns**
```
fern_fan (ledges.rs:470): n fronds, L = size*R(.59,1.18), out = dir(φ+G*j), a = (j+.12)/n
  wall: d = norm(out+.81 normal); L*(x*(d(.39+.53a)+up(.69-1.12a)) + x(1-x²)*(up(.44+.62a)+side*R(-.15,.25)))
  flat: d = norm(out+.28 normal); r = .92-.51a; L*(up*(r*x-(r-.18+.24a)x³) + d*x*(.77+.22a) + side*x²*R(-.15,.25))
  13-19 pairs (flat +5), alternate: x = .16+.83s, s = (k+R(.09,.63))/2m; missing: .019+.078a²
  leaflet .133L*(.13+.94√(1-s))*R(.81,1.24), half width .12-.19; direction ±side+normal(.17+.36s)+tangent(.26+1.87s²)
  tip sags .05-.35; colour *(1.31-.68a), each leaflet *R(.64,1.17)
tree_fern (compound.rs:26): 5-9 fronds, size .5-1.6, L = size*R(.63,1.19)
  angle above the horizon 1.41-.8a → .40-1.92a±.38, mixed by √(.15x+.85x²); leaflets from x = .15-.24 on,
  length L*R(.13,.23)*(.24+.76 sin(π√x')), x' = 0..1 from there; lobed: one lobe each 1.9 cm, cut 69-93 % deep
```

**Trees**
```
tree (flora.rs:1221): h 5.2-11, r .13-.31; 12 points p+lean*t+up*h*t+side*r*sin(7t); r→.44r; 6 root flares to 3r
  6 limbs from the upper half, azimuth +G: (out+up*R(.06,1.1))*h*R(.18,.36), radius .51r, order 2
bough (flora.rs:1059): order 2 has 4 children, order 1 has 5, from its outer half:
  norm(aim*R(.41,1.31)+out+up*R(-.36,.68)) * parent length*R(.46,.78), radius .48r
  order 0: 5 side shoots with 9 leaves = 5,400 leaves a tree; leaf .07-.30, half width .15-.30 of it
skin (timber.rs:57): radius*(1+(.077cos2θ+.077sin3θ-.052cos5θ+.04cos8θ)(.66+.53f)+(.08+.17f)*max(0,cos3θ)^4)
  f = S(.054,.276,r); the section turns slowly; +24 % collar within 2.5r of a fork; smooth union of all limbs
```
Lost branches: 0.8 scars per metre where the radius exceeds 5 cm (`scar.rs:30`). Flush: two-ranked twigs of 7–12 leaves on outer buds (`flush.rs:264`).

| Other plants | Build | Size |
|---|---|---|
| Tuft, seedling `flora.rs:1023` | 7–14 leaves from one point, +G: norm(out+.82 normal+up·R(−.88,.74)); half width .13–.28; arch .16 | .11–.42, leaf ×R(.46,1.25) |
| Nest fern `flora.rs:582` | 15 undivided fronds, out(.24+.76a)+up(1−1.4a), half width .066 | .23–.74 |
| … with dead skirt `ledges.rs:621` | 14 green, 8 dead hanging, 11 brown strips, 13 roots | .12–.64 |
| Rock polypody `ledges.rs:682` | 4–9 fronds, 8–12 pairs, toothed leaflets | .10–.49 |
| Shrub `crown.rs:630`, twig `crown.rs:191` | 6 nodes, 2 twigs each, 11 alternate leaves, −29 % towards the tip, half width .21 | .37–.87 |
| Sapling `crown.rs:238` | 19 side twigs, +G, two of three fork | .7–2 |
| Hanging vine `aerial.rs:224` | chain of fixed links; leaves at 83 % of 9 nodes a metre, +2.5 | .3–3.7, leaf .06–.17 |
| Creeper `runners.rs:14` | 2–5 runners stepping over the true surface, heading ±.18, rootlet every 4th step, alternate leaves, half size at the tip | .3–2.6 |
| Bamboo `bamboo.rs:6` | radius .024–.039, ring every .27–.40, fans on alternate sides | 6–7.4 |
| Palm `flora.rs:940` | 15 fronds of 80 folded leaflets | .9–2.4 |
| Aroid `floor.rs:104` | 6 heart leaves, 8 vein pairs | .27–.57 |
| Orchid `orchid.rs:17` | 8 flowers of 7 curved parts | .11–.37 |
| Water ribbon `current.rs:423` | 8–15 blades, each step turns a limited angle towards up+out+current | half width .005–.02 |

**Old and dead.** Same functions, other numbers: twist ×2.6, hanging, margin torn, one kink at 42–76 % of the length (`crown.rs:28-36`, `ledges.rs:637`). Creeper leaves: 2 % brown, 5 % yellow (`runners.rs:139`); oldest 15 % of tree-fern fronds: 47 % brown (`compound.rs:43`); 4 % of leaflets missing (`flora.rs:823`). Of all broad leaves only one in 1,000 is brown†. Brown tips, rims and spots are painted (`scene.wgsl:1331-1348`); insect holes do not exist.

**Moss.** (1) Cushions as geometry: domes in cells of 0.3 and 0.11, at most 0.17 thick, drooping from overhangs (`cushion.rs:14-91`). (2) Shoots: 6,810 per m² × S(.33,.68,moisture) (`flora.rs:1953`), on average 2,600†: 9 leaves at +G, 3–12 mm; 6 %† feathery, 19–81 mm; 0.5 %† capsules (`moss.wgsl:27-136`).

## 4. Where things grow

```
every rock triangle (pockets.rs:107-156):
  chance = area * D * S(-.67,.29,n.z) * light * (.36+.82 moisture+.32 crack) * (.22+.78 patch)
  patch = S(-.48,.59, N(p*(1.2,1.6,.6)) + .42N(4p) + .14 wet)      light = not yet shaded by other plants
  reject: n.z < -.68; below sand+.05; no room in front: dist(p+.27*axis) < .013
  size = (.14+.64 rnd³)*(.76...1.25), never longer than its height above the water
large first; reject if closer than .038+.327*(size1+size2) to one facing the same way (pockets.rs:160-202)
```

- **D per m²:** wet walls 7.8; best ledges 16–19, wet ones 6.7, elsewhere 0.5–1.8, one per 19 cm cell (`ledges.rs:910-947`); half-open cracks 12, 0.34 apart (`pockets.rs:57-70`). Other rock, one try per 14 cm cell: tuft 15 %, vine 3.8 %, fern 2.9 %, nest fern 1.7 %, × moisture·slope·height (`flora.rs:1563-1602`). Limbs: up to 6 (`tree_garden.rs:32`).
- **Moisture** = .35+.25·n.z+.42N(.96p)+.22N(2.8p)+.16N(3–6p), more at seeps and splash, less on worn edges and tops (`relief.rs:365`). Mossy share†: tops 79 %, slopes 71 %, walls 56 %, overhangs 34 %.
- **Flood:** nothing rooted below 1.1 above the rapids, within 1.84 of the current (`flora.rs:31`); seedlings begin 0.11–0.92 above water (`flora.rs:1566`).
- **Light:** 36 trees stand 1.6 behind the rims, about 2.7 apart, leaning 0.3–2.7 to the gap (`flora.rs:1441-1455`); crowns have holes along the sun's direction (`flora.rs:1147`, `flush.rs:16`); shaded shrubs stay up to 63 % shorter (`crown.rs:661`).
- **Fastening:** `anchor` (`flora.rs:72`): nearest true surface along the normal, root 4 mm deep (tuft 26, fern 54); `shelter` darkens the rock below by 72–95 % (`support.rs:47`). Trunks go on 0.25 into the ground (`flora.rs:1234`).
- **Camera:** the code has *no* test of plants against a camera path. It only keeps one start zone free (`flora.rs:1569`) and boulders out of mid-channel (`geology.rs:448`); trunks stop the camera (`flora.rs:99`). For a film: path first, reject plants nearer than 0.3 **[own]**.
- **By hand:** about 140 plants and dead leaves near the start view are set one by one (`ledges.rs:977-1036`, `flora.rs:1842-1855`); the rules fill the rest.
- Each colony has its own random generator, seeded by its place (`flora.rs:1578`): a change here moves nothing elsewhere.

## 5. What lies around

| Thing | Rule | Code |
|---|---|---|
| Stones | 36,300†, 28,000 under water; half the size = almost four times as many; 92 with a half axis above 0.18. One large with 6 or 13 small (.1–.43 of it) within 0.7–4.7 sizes. Centre below ground: more than half is buried | `deposits.rs:388-452` |
| Gravel | .005+.031·rnd³ along the shore; lines about 0.12 above water | `deposits.rs:501`, `deposits.rs:555` |
| Sand | grains below 4 mm: only colour and bump | `deposits.rs:665` |
| Litter | 1,670 tries, −0.5…+2.6 from the shore, in patches; 73 % leaves of .05–.22, 27 % forked twigs | `flora.rs:1668` |
| A fallen leaf | 15×5 net, 14 times `lift=max(ground, .19*(left+right)+.31*(front+back)-.00014)`: it bridges cracks | `ledges.rs:170-244` |
| Sticks | 56†, .21–.94, radius 1–4 % of it, resting on two stones; 1–4 broken branches; 3–20 dark leaves caught | `debris.rs:9`, `debris.rs:108`, `debris.rs:197` |
| Roots | up to 83 of .64–2, radius .013–.043; height above sand = radius·(R(.1,2)·sin(11.7t+φ)+.48+.69N−2.4·S(.71,1,t)): they surface and dive; 2.8 forks a metre | `floor.rs:45-99` |
| Seep | each corner passes its water to its two steepest lower neighbours by slope⁶, × e^(−length·(1.5+3.9 moss)); drips where n.z<−.32 | `seepage.rs:171-241` |

## 6. Colours (linear)

| | From → to | Code |
|---|---|---|
| Bark | .112 .072 .039 ×R(.67,1.17); furrows .106 .067 .041, plates .23 .198 .145; lichen .233 .266 .193 | `flora.rs:24`, `scene.wgsl:830-836` |
| Stems | .136 .168 .034 | `flora.rs:25` |
| Leaves | mix(dark .032 .104 .018, young .182 .317 .043, (.93−.87a)^1.7)·R(.71,1.17); red ×R(.5,1.3) and blue ×R(.45,1.5) on their own; then each leaf ×R(.6,1.3). Median of 843,000 leaves†: .06 .145 .02 | `flora.rs:92`, `flora.rs:598` |
| Dead | fresh .68 .30 .08; ground .46 .22 .056 → .084 .035 .009; hanging .173 .104 .039 → .042 .026 .014; soaked .031 .016 .009 | `flora.rs:1698`, `flora.rs:1786`, `ledges.rs:639`, `debris.rs:210` |
| Moss | shoots .041 .069 .013 → .213 .248 .044; ground below .011 .026 .003 → .087 .151 .015 | `flora.rs:1970`, `scene.wgsl:661` |
| Rock | .059 .056 .049 → .323 .291 .222; calcite .389 .351 .283; lichen .18 .207 .122; wet ×.59, roughness .78 → .3 | `scene.wgsl:621-659`, `scene.wgsl:1004` |
| Sand | .206 .136 .084 → .412 .275 .164 | `scene.wgsl:692` |
| Stones | .159 .153 .144 → .365 .269 .177; slate .058 .071 .078; ochre .372 .141 .052; ×R(.48,1.78) | `deposits.rs:206-211` |

## 7. Ten rules against "computer plants"

1. One number, age, drives angle, droop, colour, losses and death: `ledges.rs:484-498`.
2. Golden angle plus jitter, never equal steps: `flora.rs:590`.
3. Every leaf is arched, folded *and* twisted, each with its own phase: `flora.rs:433-449`.
4. Something is always missing, yellow or dead, and the dead stays on the plant: `ledges.rs:619-661`.
5. Sizes are rnd² to rnd⁶: very many small, few large: `deposits.rs:402-405`.
6. Large first, small into the gaps: `pockets.rs:158-202`.
7. Chance per square metre, never per corner, always times patch noise: `aquatic.rs:383`.
8. One set of fields shapes rock, wetness, moss and plants, so they agree: `relief.rs:396-432`.
9. Contact is solved: leaves slip off rock (`aerial.rs:189`), vines lie on ledges (`aerial.rs:6`), sticks balance (`debris.rs:9`), the ground below darkens.
10. The place has a history: bare flood strip, old water lines, limbs reaching for the gap: `flora.rs:31`, `deposits.rs:555`, `crown.rs:397`.

## 8. An American forest edge with a creek

**Keep:** joints, break faces, flakes, cushions, seep (a mossy wall needs only other species); stones, roots, sticks, fallen leaves; the placing loop; tree, bough, skin; `fern_fan`, polypody; water ribbons (*Vallisneria* also lives in American streams **[own]**).

**Other numbers [own, compare with photos]:**
- Rock: sandstone: first joint normal (0,0,1), the other two horizontal; granite: no beds, creek-stone boulders of 0.5–2.
- Trees 18–28 high, radius .15–.4, one per 4–6; lowest limbs at 8–12 inside, 2–4 at the edge; leaves .05–.12, held nearly flat; order 3–4 (21,600–86,400 leaves), otherwise bare.
- Christmas fern: flat `fern_fan`, .3–.7, 20–30 pairs, dark. Lady fern: `tree_fern`, but around the full circle (the code fans away from a wall, `compound.rs:41`).
- Virginia creeper: creeper with five leaflets. Skunk cabbage: the aroid.
- Moss: on trunks the lowest metre, on logs everywhere.
- Litter: the ravine has fewer than 2,000 loose dead leaves†. A forest floor is closed: 300–500 per m², 5–15 twigs.

**Missing:** lobed leaves (oak: `lobed_pinna`, `compound.rs:148`, with 3–4 lobe pairs; maple: five joined blades), needles, grass, flowers, logs, stumps, brambles, insect holes, different barks. Meadow: start from `tape` (`current.rs:423`) with wind instead of current: blades .2–.8 long, .002–.006 wide, 60–150 tufts per m², every tenth blade brown **[own]**. Scanned plants: skill `things`.

**Leave out:** palms, bamboo, nest ferns, orchids, hanging air roots: they say jungle at once **[own]**.
