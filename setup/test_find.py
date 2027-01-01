"""Does `kit.py find` lead to the right tool? Wishes in everyday words, each with the tools that would be a good answer.

    python setup/test_find.py            must end with ALL RIGHT: nine of ten wishes find a good tool among the first five
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import kit

WISHES = {
    "my render looks fake": "tells ruler ordinary",
    "what gives the picture away as computer-made": "tells",
    "make it look filmed with an iphone": "small_camera real_cameras",
    "phone camera look": "small_camera real_cameras",
    "sun through a window": "sunplan real_light",
    "how bright is a light bulb": "real_light",
    "a sky with clouds": "sky sky_for_sun",
    "a glass throws only a dull shadow": "caustics",
    "dust in a sunbeam": "motes",
    "camera held by a hand": "handheld",
    "flight of a drone": "drone",
    "find the camera of a filmed clip": "solve follow scan",
    "put a 3d object into a real video": "footage over solve",
    "one photo in which the camera moves": "photo3d photo_in_blender",
    "a place out of photos": "splats scan",
    "a person walks along a path": "moves people",
    "dressed people": "people cloth",
    "clothes that fold": "cloth",
    "a dog that runs": "dog",
    "fur for an animal": "fur",
    "find a wooden chair": "library",
    "values for gold, glass, wine": "real_materials",
    "a phone with messages on the screen": "screens screen_film",
    "a lamp that swings": "swing",
    "a lawn": "lawn",
    "wooden floor": "floor",
    "a street in an american city": "city",
    "real landscape of the usa": "land land_fetch",
    "a room with furniture": "room library",
    "rainforest with a waterfall": "ravine_to_blender ravine_film",
    "sound of a door": "my_sounds find_sound sonniss",
    "a voice behind a door": "voice_place",
    "music too loud under the voice": "carve",
    "clicks in the sound": "sound_faults",
    "does the sound fit the picture": "sync owners",
    "narrator for a film": "narrate",
    "sound for a silent clip": "sound_for",
    "flicker in the film": "viewings flicker mend",
    "black picture in the film": "mend one_picture viewings",
    "compare two versions of a film": "two_versions same_film",
    "haze and light beams": "develop",
    "colours of cinema film": "develop colour_table",
    "home video of the 1990s": "old_camera",
    "greens too strong": "greens",
    "how many samples": "enough",
    "check the scene before a long render": "scene_check shots_check tells",
    "render on several computers": "farm farm_share",
    "cut the ums out of an interview": "talk talk_words",
    "join my clips into one film": "cutlist",
    "slideshow out of photos with music": "cutlist",
    "karaoke words for a song": "lit_words",
    "thumbnail for youtube": "cover",
    "text is cut off on the screen": "words_fit",
    "make my model look like this drawing": "like_picture",
    "film an html page": "frames page_look",
    "animated map with a flight route": "map_film",
    "demo video of my web app": "screen_demo",
    "lip sync for a cartoon character": "mouths",
    "claymation stop motion": "handmade",
    "cut the film to the beat of the music": "beats",
    "make a filmed talk shorter": "talk talk_words",
    "the camera finder fails in a room with plain walls": "cameras_in",
    "a place generated from text as a background": "splats",
    "stop and continue a render": "render_film record",
    "a film with three.js": "frames",
    "take a screenshot of a web page": "page_look",
    "how long are the shots of a film i like": "like_this",
    "narration sounds like a machine": "plain_voice",
    "walk through the set before rendering": "walk",
    "grey model with a person": "clay",
    "title that moves softly": "eases titles",
}


def main():
    T = kit.tools()
    rows = [(t["name"].replace("_", " ") + " " + t["skill"], t["does"] + " " + " ".join(t.get("for", [])), t) for t in T]
    have = {t["name"] for t in T}
    missed = []
    for wish, good in WISHES.items():
        good = [g for g in good.split() if g in have]
        first = [t["name"] for s, t in kit.rank(wish, rows)[:5]]
        if not set(good) & set(first):
            missed.append("%-46s wanted %s, found %s" % (wish, "/".join(good) or "(tool is not in the kit)", ", ".join(first)))
    for m in missed:
        print("missed  " + m)
    share = 1 - len(missed) / len(WISHES)
    print("%d of %d wishes lead to a good tool" % (len(WISHES) - len(missed), len(WISHES)))
    print("ALL RIGHT" if share >= .9 else "WRONG: only %.0f %%" % (100 * share))
    sys.exit(0 if share >= .9 else 1)


if __name__ == "__main__":
    main()
