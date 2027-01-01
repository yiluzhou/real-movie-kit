"""Lists the 20 furnished rooms that can be fetched (kitchens, living rooms, bars, cafes), their size and folder.

    python kit.py run room_list                    the table, with what is here already
    python kit.py run room_list AI57_001           one room: address, folder, how to bring it here

In a script: import room_list; room_list.folder("AI57_009")   the folder; if missing, the error says how to get it

Made by Evermotion (Archinteriors vol. 43 and 57), converted to Mitsuba 3 by Arthur Herbette and Wenzel Jakob (Realistic
Graphics Lab, EPFL) and freed under CC BY 4.0: room.credit(NAME) gives the line that has to stand in the description of
every film. Two of them are ready downloads of this kit with real names already taken out: room-lounge, room-restaurant.
Sizes and addresses checked on 2027-01-01.
"""

# kit: runs=python card=no from=evermotion-rooms

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

URL = "https://files.mitsuba-renderer.org/evermotion/%s.zip"
READY = {"AI57_009": "room-lounge", "AI57_010": "room-restaurant"}
# name: (GB, what one sees)
ROOMS = {
    "AI43_001": (.59, "white kitchen, mint green fronts, long wooden table, chairs of every kind"),
    "AI43_002": (.65, "white dining kitchen, two high windows, black fronts, laid table"),
    "AI43_003": (.79, "white country kitchen, old refrigerator, blue grey table with benches (a maker's name on it)"),
    "AI43_004": (.96, "old flat with stucco, white kitchen block, black lounge chair"),
    "AI43_005": (.23, "light wooden dining table, open kitchen, stairs"),
    "AI43_006": (.36, "white room by a window, desk, stools, old tiled stove"),
    "AI43_007": (.52, "green grey kitchen, white table with old chairs"),
    "AI43_008": (.53, "living room, brown sofa and armchair, round table, window in the middle"),
    "AI43_009": (.51, "living room with two dark windows, black sofa, long desk"),
    "AI43_010": (.58, "flat with parquet floor, grey dining corner, sofa, candles"),
    "AI57_001": (1.55, "restaurant in green and brown, mirrors, green bar, tiled floor"),
    "AI57_002": (2.75, "restaurant with white paper lamps, curved green bar"),
    "AI57_003": (2.35, "high dark green hall, chandeliers, armchairs, checked floor"),
    "AI57_004": (2.37, "dark industrial cafe, plants, large windows, many bulbs"),
    "AI57_005": (3.59, "brick and stone bar at night, warm lamps, wooden stairs"),
    "AI57_006": (1.23, "bright cafe, blue chairs, wooden beams, hanging plants"),
    "AI57_007": (1.80, "dark restaurant, golden lamps, purple chairs, tiled bar"),
    "AI57_008": (1.89, "sunny cafe under a wooden vault, green trees outside"),
    "AI57_009": (1.85, "lounge with a bar: brick, leather, wooden floor, city behind the windows, late afternoon"),
    "AI57_010": (1.13, "sunny restaurant: green tiles, wooden ceiling, long and round tables, bar")}
# sha256 of the two large files inside, as tested
SHA = {
    "AI57_009": {"meshes.packed": "719bb522a1878a48d7abf8ed33ba3ff0ef0ec20c365e34fd55bcb13e5e118228",
        "textures.packed": "30a879485bd550806320f2a0d50ee5e8562c27052c6825f1628053f748a22451"},
    "AI57_010": {"meshes.packed": "84ad03c952176e0548cbdefe1e8137496ce8c65311cf6aa5b2f1fd7b97180b94",
        "textures.packed": "8f9f141103ef99907f80fc929e0ed8ef98ea672f7289b2bc56c43b439fa15742"}}


def how(name):
    """how a room comes here, in words"""
    if name in READY:
        return "python kit.py get %s --yes" % READY[name]
    return ("curl -L -C - -o %s.zip %s\n  python kit.py run room_unpack %s --zip %s.zip      then look at the sheets, see "
        "references/furnished-rooms.md" % (name, URL % name, name, name))


def folder(name, must=True):
    """the folder of a room: its name, the name of its download, or a folder"""
    if os.path.isdir(name):
        return os.path.abspath(name).replace("\\", "/")
    name = next((k for k, v in READY.items() if v == name), name)
    p = moviekit.store(READY[name], must=False) if name in READY else moviekit.STORE + "/rooms/" + name
    if must and not os.path.isdir(p):
        raise moviekit.Missing("the room %s is not on this computer%s\n  Ask the user (%s GB, CC BY 4.0), then:\n  %s" % (name,
                "" if name in ROOMS else ", and there is no such room. All: python kit.py run room_list",
                ROOMS.get(name, ("?",))[0], how(name)))
    return p


if __name__ == "__main__":
    for n, (gb, what) in ROOMS.items():
        if len(sys.argv) > 1 and n not in sys.argv[1:]:
            continue
        here = os.path.isdir(folder(n, must=False))
        print("%s  %5.2f GB  %-5s %s" % (n, gb, "here" if here else "-", what))
        if len(sys.argv) > 1:
            print("  address: %s\n  folder:  %s%s" % (URL % n, folder(n, must=False), "" if here else "\n  " + how(n)))
