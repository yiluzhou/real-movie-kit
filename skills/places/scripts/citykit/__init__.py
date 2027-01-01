"""citykit: American city things for Blender. Start with city.py.

Two halves that act as one package: the files here are ours; lib, assets and village come from "Cinematic City Blender"
(MIT), fetched by `python kit.py get citykit` and changed by setup/patches/citykit.patch.
"""

import moviekit

__path__.append(moviekit.store("citykit", "citykit"))
