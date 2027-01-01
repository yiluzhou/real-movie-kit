# Where these movements come from

Small movement files for `moves.py`. `walking_kit.ready()` lists them; `.bvh.gz` files are unpacked into the scratch folder at their first use.

## Recorded: CMU Graphics Lab Motion Capture Database

| file | recording | what was done |
|---|---|---|
| `35_01.bvh.gz` | subject 35, trial 01: walk | unchanged, only packed |
| `sit.npz` | 14_32: sits down, gets up | seconds 0 to 8, turned onto the simple skeleton, feet pinned, 24 pictures a second |
| `turn_and_sit.npz` | 14_31: walks, turns, sits down | the same |
| `stool.npz` | 13_01: sits on a high stool, gets down | the same |

Source: http://mocap.cs.cmu.edu, as BVH converted by Bruce Hahne, from https://github.com/una-dinosauria/cmu-mocap (commit 09a07f5).

Terms on the database's page: free for all uses; the data may be copied, modified and passed on without permission and may be part of products that are sold, but the data itself must not be sold, not even converted. It asks for this line, also in the description of a film:

> The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

Made again with `python kit.py get cmu-clips`, then `python kit.py run soma_to_kit cmu 14_32.bvh sit.npz 0 8` (stored here with 32 bits a number).

## Computed: made for this kit with NVIDIA's Kimodo from our own key poses

`open_gate`, `sit_down`, `take_cup`, `carry_box`, `water_plant`, `come_home`, `talk_at_table`, `talk_at_table_2`, `listen_at_table`, `listen_at_table_2`, `drink_at_bar`, `wipe_counter` (77 joints, 30 pictures a second; numbers rounded to a thousandth of a degree and of a centimetre: `soma_to_kit pack`).

Model: Kimodo-SOMA-RP-v1.2, NVIDIA Open Model License, whose section 2.4 says "NVIDIA claims no ownership rights in outputs". The key poses are in `scripts/keyposes.py` and `scripts/movements.py`; each file is the best of six or eight versions. They may be used like the rest of this kit.
