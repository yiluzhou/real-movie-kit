# Really filmed material from the net

Your user's own phone is best: the right place, the right light, no question of rights. Second best are the free archives.

```bash
python "$KIT/kit.py" run find_footage steam rising from a kettle --film --html found.html        # four archives at once; downloads nothing
```

`find_footage` asks Wikimedia Commons, the Internet Archive, NASA and Openverse and marks every hit: YES, YES NAME IT, ASK, NO. More places, with their terms, in [resources/footage.md](../../../resources/footage.md): Library of Congress, NOAA Ocean Exploration, Netflix Open Content (camera masters, CC BY 4.0), Pexels and Pixabay, the camera plates of "Tears of Steel" (CC BY 3.0) for practice.

## Before a file is fetched

1. **Ask your user:** name, size, licence, page. One yes for each list, not for everything to come.
2. Open its page once. Is the uploader the MAKER? On the Internet Archive the licence is only what the uploader says.
3. **No derivatives (ND): no.** Cutting a clip into a film is a change. Share-alike (SA): the finished film might have to carry the same licence; ask. Non-commercial (NC): only while the film earns nothing. Films of US agencies (National Park Service, NOAA, NASA, USGS) are in the public domain unless a page says otherwise; their logos are not.
4. **No recognisable strangers, no homes of strangers in a new story, no brand names.** The licence is about the picture, not about the people in it. Never show a clip as something it is not.
5. One line in the film's list of credits at once: title, maker, licence, page.

## Using it

- **How far may it be enlarged?** (read, not tested) Old film 2.5 times, modern video 1.5 times, photos not at all. In a 4K film a 1080 clip gets a window, not the whole picture.
- One exposure and one colour correction for the whole clip, never a new one for each picture.
- Old film beside new pictures: give the new ones its look, not the other way round (skill `look`, tool `old_camera`).
- Something 3D shall stand in it: [lay-in.md](lay-in.md). Stock clips have cuts, captions and corrected lenses: `--from`, `--to`, `--hide`, `--bend no`.
- As a ruler instead of as a picture: 5 to 10 photos of such a place beside your own still (`ruler --photos`, skill `look`).
