# Every tool of the kit

Written by `python kit.py index`; do not edit by hand. `python kit.py show NAME` prints the manual of a tool, `python kit.py find WORDS` searches tools, pages and outside projects.

Runs in: **python** = basic environment, **torch**, **optics**, **voice** = environments of their own, **blender** = started with Blender, **module** = imported in a Blender script, **node**. Card: does it need an NVIDIA graphics card?

## start  (`skills/start`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`clay`](skills/start/scripts/clay.py) | Shows a scene as a grey model with a grown-up of 1.75 m in it, as three pictures of the shot and as a small film. | blender | no |  |
| [`takes`](skills/start/scripts/takes.py) | Keeps every try of a picture, says what really changed between two, and makes a page to choose from by tapping. | python | no |  |
| [`walk`](skills/start/scripts/walk.py) | Turns a Blender set into one HTML file in which the user walks around and chooses camera positions. | blender | no | node-modules |

## story  (`skills/story`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`camera_path`](skills/story/scripts/camera_path.py) | Writes down what the camera does inside every shot of a film, second by second, and a sheet with one line per shot to fill in by eye. | python | no |  |
| [`like_this`](skills/story/scripts/like_this.py) | Takes a film apart that somebody likes, shot by shot, into lengths, camera moves, light, colours and tempo. | python | no |  |
| [`plain_voice`](skills/story/scripts/plain_voice.py) | Reads a narrator's text (English) and names the sentences that sound written by a machine or are hard to follow by ear. | python | no |  |
| [`rhythm`](skills/story/scripts/rhythm.py) | Shows what the first seconds of a film say without sound, where it stands still, and where viewers leave. | python | no |  |

## camera  (`skills/camera`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`between`](skills/camera/scripts/between.py) | Flies the camera from one place to the next without losing the viewer, drawing back until both are in the picture. | module | no |  |
| [`camera_from_picture`](skills/camera/scripts/camera_from_picture.py) | Finds where the camera stood, where it looked and how wide its lens was, from ONE photo or video frame. | python | no |  |
| [`drone`](skills/camera/scripts/drone.py) | A camera on a real drone: give the places it passes and the seconds, the lean follows from physics. | module | no |  |
| [`film_pages`](skills/camera/scripts/film_pages.py) | Makes pages for looking at a finished film, with both sides of every cut, every shot in a row or pieces in full size. | python | no |  |
| [`handheld`](skills/camera/scripts/handheld.py) | Puts a camera into the hands of a real person, standing, walking or as in a filmed clip, in any Blender scene. | module | no |  |
| [`real_cameras`](skills/camera/scripts/real_cameras.py) | Makes Blender's camera exactly a certain real camera: 125 phones, drones, photo and cinema cameras, film formats. | python | no |  |
| [`screen_time`](skills/camera/scripts/screen_time.py) | Lists how near each thing comes to the camera, how large and how long it is seen, so that work goes where it pays. | blender | no |  |
| [`shots_check`](skills/camera/scripts/shots_check.py) | Says in plain words what a viewer could stumble over in a film, from the numbers that shots_measure wrote. | python | no |  |
| [`shots_measure`](skills/camera/scripts/shots_measure.py) | Measures every shot of a Blender film without rendering it, so that shots_check can say what a viewer stumbles over. | blender | no |  |

## light  (`skills/light`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`caustics`](skills/light/scripts/caustics.py) | Light patterns behind glass and water (caustics) for Blender's Cycles, which draws only a dull shadow there. | module | yes | env-optics |
| [`lights_apart`](skills/light/scripts/lights_apart.py) | Shows what every single lamp contributes to a picture, in one render: which light ruins the shot, which does nothing? "Too bright", "too white", "flat" are felt, the cause is mostly ONE light that hits ONE surface. | blender | no |  |
| [`motes`](skills/light/scripts/motes.py) | Dust that glitters in a sunbeam, for shots that were kept as pure light by record.py (skill look). | python | no |  |
| [`photons`](skills/light/scripts/photons.py) | Shoots the sun's rays through glass and water onto a flat thing and counts them there. | optics | yes |  |
| [`real_light`](skills/light/scripts/real_light.py) | Light and camera in the units of the real world (lux, lumen, nits, kelvin, EV, f-stop, ISO) for any Blender scene. | blender | no |  |
| [`sky`](skills/light/scripts/sky.mjs) | Skies of 360 degrees with real clouds, for any height of the sun, as pure light (.hdr) for Blender. | node | optional | node-modules, cloud-atlas |
| [`sky_for_sun`](skills/light/scripts/sky_for_sun.py) | A photographed or drawn sky that obeys our sun, in real numbers (1 unit of light on a surface = 1000 lux). | module | no | nanolize |
| [`sunplan`](skills/light/scripts/sunplan.py) | Any scene as a moving grey model with its true sun: where the patch of sun lies, where shadows fall, who stands in light. | blender | no |  |

## look  (`skills/look`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`colour_table`](skills/look/scripts/colour_table.py) | Gives developed light the colours of a ready colour table (.cube): a film stock, a print, a look somebody graded. | python | no |  |
| [`develop`](skills/look/scripts/develop.py) | Develops a film that `record` kept as pure light, with air and light beams, calmer walls, exposure and the look of a camera. | python | no |  |
| [`greens`](skills/look/scripts/greens.py) | Measures whether the greens of a picture or film are as dull as in real life, and takes colour out of the greens only. | python | no |  |
| [`like_picture`](skills/look/scripts/like_picture.py) | Says how like a reference picture or drawing a model looks, in points for shape and colour of every place, and keeps the best version. | python | no |  |
| [`old_camera`](skills/look/scripts/old_camera.py) | Turns finished pictures or a clip into a passage "filmed by an old camera", a home video of the 1990s or a newsreel of the 1920s. | python | no |  |
| [`ordinary`](skills/look/scripts/ordinary.py) | Turns a sunny, rich-coloured scene into an everyday day, with greens as dull as they really are and a grey sky, and draws it before and after. | blender | optional |  |
| [`record`](skills/look/scripts/record.py) | Renders a film inside Blender as pure light instead of finished pictures, with all that `develop` needs to finish it later in seconds. | module | optional |  |
| [`row`](skills/look/scripts/row.py) | Puts the same view after every single change into one row, with a piece in full size and the numbers of real photos under it. | python | no |  |
| [`ruler`](skills/look/scripts/ruler.py) | Measures pictures with the same ruler as real photos, so that "it looks fake" becomes a number one can correct. | python | no |  |
| [`small_camera`](skills/look/scripts/small_camera.py) | Makes a clean film look recorded by a small real camera: phone, action camera, drone, doorbell, dash camera. | python | no |  |

## things  (`skills/things`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`front`](skills/things/scripts/front.py) | Draws when every point of a surface changes, for concrete that dries, water that soaks in, frost, rust, fire. | python | no |  |
| [`library`](skills/things/scripts/library.py) | Finds, fetches and credits free 3D objects, photographed surfaces and skies (Poly Haven, ambientCG, NVIDIA). | python | no | nanolize |
| [`nv_convert`](skills/things/scripts/nv_convert.py) | Converts one object of NVIDIA's SimReady collection (USD) for the object library; started by library.py only. | blender | no | nanolize |
| [`objects`](skills/things/scripts/objects.py) | Puts library objects, surfaces and skies into a Blender scene, and lets things really fall, bounce and rest. | module | no | nanolize |
| [`real_materials`](skills/things/scripts/real_materials.py) | Measured materials for Blender, 122 metals, glasses, wines and other liquids, foods, stones, skins, plastics. | python | no |  |
| [`screen_film`](skills/things/scripts/screen_film.mjs) | Films the screen of a phone with messages, a laboratory computer, a terminal or a lit sign out of a text file. | node | no | node-modules |
| [`screen_lay`](skills/things/scripts/screen_lay.py) | Lays the film on a screen, as light, into ONE picture of the scene: a minute of film in seconds instead of hours. | python | no |  |
| [`screens`](skills/things/scripts/screens.py) | A phone, a monitor or a lit sign in the scene with a film on it, as bright as a real one, behind real glass. | module | no |  |
| [`sweep`](skills/things/scripts/sweep.py) | Does a door, a lid, a drawer, the arm of a machine hit something on its way? Tries the whole way, not only open and shut. | blender | no |  |
| [`swing`](skills/things/scripts/swing.py) | Things that hang or turn on a hinge and hit something, computed with weight and friction, written as plain keyframes. | module | no |  |

## places  (`skills/places`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`breeze`](skills/places/scripts/breeze.py) | Cheap wind for grass, branches and shrubs out of shape keys and plain keyframes that motion blur sees. | module | no |  |
| [`city`](skills/places/scripts/citykit/city.py) | American city for any Blender scene, with streets, cars that drive, people who walk, houses, trees and steam. | module | no | citykit |
| [`city_block`](skills/places/scripts/citykit/city_block.py) | Ready roads, crossings with traffic lights and brick buildings of an American town, used through city.py. | module | no | citykit |
| [`city_drive`](skills/places/scripts/citykit/city_drive.py) | Cars in traffic that keep their distance on any lanes, with wheels, springs and brake lights; for city.py. | module | no | citykit |
| [`city_walk`](skills/places/scripts/citykit/city_walk.py) | People who walk along any paths or cross any place without bumping into each other (citykit; steering, manners and the quality gate follow the film's people.py). | module | no | citykit |
| [`dirt`](skills/places/scripts/dirt.py) | Dirt and wear for any material, as finger marks, scratches, dust with lint, grime at a handle, chipped paint. | module | no | surfaces-rooms |
| [`floor`](skills/places/scripts/floor.py) | A wooden floor of single worn boards on which the light of a window breaks from board to board. | module | no | surfaces-rooms |
| [`garden_base`](skills/places/scripts/garden_base.py) | Shared small things of lawn, leaves, stains, breeze and sky_for_sun (seeded chance, meshes, copies, nodes). | module | no |  |
| [`land`](skills/places/scripts/land.py) | A real landscape in Blender with mountains from laser heights, rock, forest, houses, roads and horizon. | module | no |  |
| [`land_fetch`](skills/places/scripts/land_fetch.py) | Fetches heights, aerial photo, roads and buildings of a real place in the USA, and says where the sun stood. | python | no |  |
| [`lawn`](skills/places/scripts/lawn.py) | A mown home lawn of real grass with cut blades, straw, clover, weeds and longer grass at every edge. | module | no |  |
| [`leaves`](skills/places/scripts/leaves.py) | Leaves cut out of scanned sheets as solid meshes, a branch that carries them, far crowns, fallen leaves on the ground. | module | no | surfaces-garden |
| [`pane`](skills/places/scripts/pane.py) | Window glass that somebody has touched, half wiped and rained on. | module | no |  |
| [`room`](skills/places/scripts/room.py) | Furnished rooms by professionals (lounge, restaurant) in Blender, with lamps, cameras, seats for people, credit. | blender | no |  |
| [`room_clean`](skills/places/scripts/room_clean.py) | Takes real names, makers' signs and foreign words out of the pictures of a furnished room; once, after room_unpack. | python | no |  |
| [`room_film`](skills/places/scripts/room_film.py) | Films a finished scene as pure light for some minutes, then gives the graphics card back; go on by starting it again. | blender | yes |  |
| [`room_list`](skills/places/scripts/room_list.py) | Lists the 20 furnished rooms that can be fetched (kitchens, living rooms, bars, cafes), their size and folder. | python | no |  |
| [`room_look`](skills/places/scripts/room_look.py) | Draws one picture of a scene that is ready to render, for looking: any camera, size, number of samples. | blender | optional |  |
| [`room_packed`](skills/places/scripts/room_packed.py) | Reads the .packed files of Mitsuba 3.10: the shapes and pictures of a whole scene in one file. | python | no |  |
| [`room_plan`](skills/places/scripts/room_plan.py) | Draws the floor plan of a furnished room with the names of its things, seen from above, 1 m grid, cameras in green. | python | no |  |
| [`room_unpack`](skills/places/scripts/room_unpack.py) | Turns a fetched furnished room (.packed, .xml of Mitsuba) into plain files that Blender reads: pictures, shapes, one list. | python | no |  |
| [`rooms_base`](skills/places/scripts/rooms_base.py) | Shared small things of floor, pane, dirt and tufts (pictures out of numbers, nodes in short words, stored maps). | module | no |  |
| [`stains`](skills/places/scripts/stains.py) | Paints house walls, concrete slabs and fences with stains that all have a cause (rain, rust, pots, feet, tap). | module | no |  |
| [`touch`](skills/places/scripts/touch.py) | Do people stick in furniture, and does anything jump from one picture to the next? For every scene with people in it. | blender | no |  |
| [`tufts`](skills/places/scripts/tufts.py) | Rugs, door mats and bath mats out of real tufts that stand, lean, are trodden down or pressed flat by furniture. | module | no |  |

## nature  (`skills/nature`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`ravine_build`](skills/nature/scripts/ravine_build.py) | Builds the rainforest gorge once, as a page that ravine_film films and as a program that grows it for Blender. | python | no | ravine, cargo |
| [`ravine_film`](skills/nature/scripts/ravine_film.mjs) | Films a rainforest gorge with waterfall and water, any camera, real 4K, with the motion blur of a real shutter. | node | yes | ravine, node-modules |
| [`ravine_memory`](skills/nature/scripts/ravine_memory.py) | Prints every two seconds how much main memory is left for all programs and how much the browser of ravine_film has taken. | python | no |  |
| [`ravine_to_blender`](skills/nature/scripts/ravine_to_blender.py) | The rainforest gorge in Blender, its plants, moss, rock, water and wind, thinned to what the camera sees. | module | no |  |

## people  (`skills/people`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`clean_logos`](skills/people/scripts/clean_logos.py) | Takes the MakeHuman signs off the shirts of the wardrobe, so that no foreign name stands in a film. | python | no | makehuman-assets |
| [`cloth`](skills/people/scripts/cloth.py) | Lets shirt and trousers fall over a moving person by themselves, and flags, curtains, tablecloths and laundry hang. | module | optional | mpfb, makehuman-assets, nanolize, physika |
| [`cloth_look`](skills/people/scripts/cloth_look.py) | Finds what is wrong with computed clothes when the last line of cloth_solve.py says LOOK. | python | no | physika |
| [`cloth_solve`](skills/people/scripts/cloth_solve.py) | Computes how the clothes and cloths prepared by cloth.py fall, outside of Blender, with the cloth library of Physika. | python | optional | physika |
| [`keyposes`](skills/people/scripts/keyposes.py) | Says without words what a person shall do, as key poses and a path for NVIDIA's motion generator Kimodo. | module-python | no |  |
| [`kimodo_notext`](skills/people/scripts/kimodo_notext.py) | Makes new human movements with NVIDIA's Kimodo without its locked text part (Meta's Llama 3). | kimodo | optional | kimodo, kimodo-weights |
| [`kit_to_mpfb`](skills/people/scripts/kit_to_mpfb.py) | Puts a movement with pinned feet onto the skeleton of a person made with MPFB, as keys on its bones, inside Blender. | module | no | nanolize |
| [`move_preview`](skills/people/scripts/move_preview.py) | Draws one movement as a row of figures, the same man at several moments side by side, before it goes into a film. | blender | no | nanolize |
| [`movements`](skills/people/scripts/movements.py) | Makes movements that no library has (open this gate, sit on that chair, drink) from key poses, with NVIDIA's Kimodo. | kimodo | optional | kimodo, kimodo-weights |
| [`moves`](skills/people/scripts/moves.py) | Lets the people of people.py walk any path, sit, reach, hold and drink, with recorded movement and planted feet. | module | no | nanolize |
| [`people`](skills/people/scripts/people.py) | Makes people of every age for a film scene, dressed and with a skeleton, for the middle distance of the picture. | module | no | mpfb, makehuman-assets |
| [`soma_to_kit`](skills/people/scripts/soma_to_kit.py) | Turns a recorded or computed movement (BVH) into an action with pinned feet that our people can wear. | module-python | no | nanolize |
| [`walking_kit`](skills/people/scripts/walking_kit.py) | Reaches NVIDIA's movement pipeline (mocap.py, fetched as "nanolize") and our own movement files. | module-python | no | nanolize |

## animals  (`skills/animals`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`build_shiba`](skills/animals/scripts/build_shiba.py) | Builds the furred Shiba for dog.py out of the free model "Animated Dog, Shiba Inu" by quander (CC BY 4.0). | blender | no | shiba |
| [`dog`](skills/animals/scripts/dog.py) | Makes a furry Shiba dog that walks, trots, lies down, sleeps and greets people like a real dog, for a Blender scene. | module | no | shiba, dog-motion |
| [`fur`](skills/animals/scripts/fur.py) | Gives any animal mesh real hairs that lie like a real coat, follow the moving skin and give way under a hand. | module | no |  |
| [`see_move`](skills/animals/scripts/see_move.py) | Shows a movement of the dog before it goes into a film, as a quick clip without fur on a floor with 10 cm squares. | python | no |  |

## footage  (`skills/footage`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`adjust`](skills/footage/scripts/adjust.py) | Puts cameras right that are nearly right: all cameras, the lens and the marks in the photos at once, held gently by where the cameras were said to be (the work behind `cameras_in --refine`). | module-python | no |  |
| [`cameras_in`](skills/footage/scripts/cameras_in.py) | Takes over cameras that another program has found, for the photos in which scan finds nothing: plain walls, few pictures, hardly any overlap. | python | optional | colmap |
| [`camfile`](skills/footage/scripts/camfile.py) | The camera of a filmed clip as solve, scan and place write it, with lens, bending and its place in every picture. | module | no |  |
| [`find_footage`](skills/footage/scripts/find_footage.py) | Looks for real film and photos that may be used in a film, with licence, maker and page. | python | no |  |
| [`follow`](skills/footage/scripts/follow.py) | Follows a few hundred small spots through a clip, step 1 of laying 3D things into it (camera tracking). | python | no |  |
| [`footage`](skills/footage/scripts/footage.py) | Makes a filmed clip the stage for 3D things inside Blender, with camera, shadows and light, steps 5 and 7. | module | optional |  |
| [`over`](skills/footage/scripts/over.py) | Learns the light from a clip and lays the rendered 3D things over it with shadow and grain, steps 4, 6 and 8. | python | no |  |
| [`phone`](skills/footage/scripts/phone.py) | Makes an ordinary clip out of what a phone hands over (HDR, uneven picture rate, lying on its side), step 0. | python | no |  |
| [`photo3d`](skills/footage/scripts/photo3d.py) | One photo becomes a place with the distance of everything in metres, the lens, the floor and the camera height. | torch | yes | moge |
| [`photo_in_blender`](skills/footage/scripts/photo_in_blender.py) | A photo stands in Blender as a relief in true size and the camera really moves in it, where the photographer stood. | blender | optional |  |
| [`photo_layers`](skills/footage/scripts/photo_layers.py) | Cuts a photo where near things stand before far ones and paints what a small camera move uncovers, for photo3d. | module-python | no |  |
| [`place`](skills/footage/scripts/place.py) | Gives the found camera of a clip an up, a ground, metres, and measures in its pictures (sizes, sun, plans), step 3. | python | no |  |
| [`rolling_shutter`](skills/footage/scripts/rolling_shutter.py) | Takes the skew out of phone clips that comes from reading a picture row by row, step 1b before solve. | python | no | blender |
| [`scan`](skills/footage/scripts/scan.py) | A walk through a place, or a handful of photos, becomes cameras, points and a model (COLMAP behind four commands). | python | optional | colmap |
| [`solve`](skills/footage/scripts/solve.py) | Finds the camera of a filmed clip, its lens and its place in every picture (matchmove), step 2 after follow. | blender | no |  |
| [`splat_exam`](skills/footage/scripts/splat_exam.py) | How good is a learned place where the phone never was? Twelve control views against a room whose truth is known. | torch | no |  |
| [`splat_exam_make`](skills/footage/scripts/splat_exam_make.py) | Draws the exam for splats: a walk through the workshop of the kit as a phone would film it, with its true cameras, and twelve control views from places where the phone never was. | blender | no |  |
| [`splat_page`](skills/footage/scripts/splat_page.py) | Writes one web page, without internet, in which one walks through a place of splats, on a PC or a phone (WebGL 2). | module-python | no |  |
| [`splats`](skills/footage/scripts/splats.py) | A real place out of photos, as a scene in which our camera can move. | torch | optional |  |

## audio  (`skills/audio`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`beats`](skills/audio/scripts/beats.py) | Finds the beat of a piece of music: tempo, every beat, the strong moments, and where the cuts of a film could lie. | python | no |  |
| [`carve`](skills/audio/scripts/carve.py) | Clears the way for a voice in the music under it: while somebody speaks, only those tones of the music step back that cover the voice. | python | no |  |
| [`find_sound`](skills/audio/scripts/find_sound.py) | Finds real recordings that may be used (CC0 and CC BY, mostly from freesound.org) through the open search of Openverse. | python | no |  |
| [`listen_page`](skills/audio/scripts/listen_page.py) | Makes one page on which the user hears sounds by tapping and marks what does not fit: for an agent that cannot listen, the only real ears are theirs. | python | no |  |
| [`mixlib`](skills/audio/scripts/mixlib.py) | The mixing desk: lays recordings on the seconds of a film, puts them into one place, and writes a finished soundtrack. | module-python | no |  |
| [`my_sounds`](skills/audio/scripts/my_sounds.py) | Finds a recorded sound (a door, steps, rain) on your own shelf and gives the right piece of it ready for a film: cut, faded, cleaned below, as loud as wanted, fit for a phone, with the moment that has to meet the picture. | python | no |  |
| [`narrate`](skills/audio/scripts/narrate.py) | Records the narration of a whole film with ONE narrator (Qwen3-TTS): every line goes on from the same reference recording. | voice | yes | qwen3-tts-voicedesign |
| [`narrate_audition`](skills/audio/scripts/narrate_audition.py) | Lets several invented narrators speak the same sentences, so that the user can choose a voice (Qwen3-TTS VoiceDesign). | voice | yes | qwen3-tts-voicedesign |
| [`owners`](skills/audio/scripts/owners.py) | Checks that every sound has an owner and an end: finds what the ear calls "there is always something grinding". | python | no |  |
| [`same_voice`](skills/audio/scripts/same_voice.py) | Measures whether recordings are the same person: voice print and pitch of every line against a reference. | voice | no | qwen3-tts-base |
| [`scratch_voice`](skills/audio/scripts/scratch_voice.py) | Speaks a text with the voice that the computer has built in, for the first timing of a film and for tests. | python | no |  |
| [`sfx_listen`](skills/audio/scripts/sfx_listen.py) | Makes a short clip that plays a dozen sounds of the SFX Kit with their names, for the user's ears. | python | no | sfx-kit |
| [`sfxkit`](skills/audio/scripts/sfxkit.py) | Finds one of 320 short free sounds (SFX Kit by Wyzowl, CC0) for titles, labels, numbers and drawings, and lays a whole list of them exactly in time and in level, quieter while somebody speaks. | python | no | sfx-kit |
| [`sonniss`](skills/audio/scripts/sonniss.py) | Searches 7,500 real sound recordings by professionals in a second (the free #GameAudioGDC bundles of Sonniss, 2015 to 2026, 214 GB) and fetches single files out of the big archives. | python | no |  |
| [`sound_card`](skills/audio/scripts/sound_card.py) | Says what is in a sound file, for somebody who cannot listen: numbers in one line, the seconds at which something happens, and a picture of many sounds on one sheet. | python | no |  |
| [`sound_faults`](skills/audio/scripts/sound_faults.py) | Finds faults in a finished sound file and says when they happen: clicks, holes, missing highs, mains hum. | python | no |  |
| [`sound_for`](skills/audio/scripts/sound_for.py) | Makes a sound for a silent clip: the program watches the clip and proposes the sound that belongs to it, at roughly the right moment (MMAudio). | torch | optional | mmaudio, mmaudio-weights, mmaudio-clip |
| [`spoken`](skills/audio/scripts/spoken.py) | Writes down which words are spoken in a recording, and how sure it is of them: before a street, a crowd or playing children come into a film, and to check a narration against its text. | voice | no | whisper-turbo |
| [`sync`](skills/audio/scripts/sync.py) | Measures in the finished film whether every sound starts when the picture shows its cause. | python | no |  |
| [`voice_place`](skills/audio/scripts/voice_place.py) | Puts a dry voice into a real place: the next room behind a closed door, a telephone, a hall, a bathroom, a car, a yard, a loudspeaker in a station. | python | no |  |
| [`zip_from_afar`](skills/audio/scripts/zip_from_afar.py) | Looks into a zip on the net without downloading it, and fetches only the files one wants out of it. | python | no |  |

## edit  (`skills/edit`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`cutlist`](skills/edit/scripts/cutlist.py) | Makes a film out of one list in plain text: shots, stills, titles, voice, music and sounds, each with its seconds. | python | no |  |
| [`cuts`](skills/edit/scripts/cuts.py) | Looks at every cut of a finished film or a preview, and at the whole film as small as on a phone. | python | no |  |
| [`cutting`](skills/edit/scripts/cutting.py) | Repairs and measures filmed clips and finished films, from the colours of two cameras to hum, loops and loudness. | python | no |  |
| [`eases`](skills/edit/scripts/eases.py) | Says how a movement starts, travels and stops, with shapes for hands, titles, slow cameras and shoved things, for Blender keys and ffmpeg. | module-python | no |  |
| [`graph`](skills/edit/scripts/graph.py) | Draws graphs that grow and cannot lie, because line, dot, bar, mark and number all come from the same value. | python | no |  |
| [`lit_words`](skills/edit/scripts/lit_words.py) | Writes spoken or sung words under a film and lights each one up while it is heard: sing-along songs, upright films, clips without sound. | python | no |  |
| [`recap`](skills/edit/scripts/recap.py) | Makes a recap and a card with the key points for the end of a film out of pictures that already exist, without rendering anything. | python | no |  |
| [`same_film`](skills/edit/scripts/same_film.py) | Answers whether a new version is still the film that was approved, and names every place where the two differ. | python | no |  |
| [`talk`](skills/edit/scripts/talk.py) | Cuts a filmed talk, interview or explanation by its words: strike them out in a text file, picture and sound follow. | python | no |  |
| [`talk_words`](skills/edit/scripts/talk_words.py) | Writes down every word of a filmed talk with the moment at which it is spoken: the first step of `talk`, which cuts the clip by its words. | voice | no | whisper-turbo |
| [`titles`](skills/edit/scripts/titles.py) | Draws words, lines and rings into a picture, exact to a fraction of a pixel, so that nothing shimmers when it glides. | module-python | no |  |
| [`two_versions`](skills/edit/scripts/two_versions.py) | Lists every difference between two versions of the same film of equal length, in the picture and in the sound. | python | no |  |

## graphics  (`skills/graphics`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`map_film`](skills/graphics/scripts/map_film.mjs) | Makes a map that moves: from the whole globe to one place, lands that take colour, ways that grow, names at their place. | node | no | node-modules, world-atlas |
| [`screen_demo`](skills/graphics/scripts/screen_demo.mjs) | Films how a web page or program in the browser is used: a cursor that glides, real clicks, real typing, the camera goes near. | node | no | node-modules |
| [`words_fit`](skills/graphics/scripts/words_fit.mjs) | Finds words in a graphics page that are cut off, lie over each other, are too small for a phone or stand too short to be read. | node | no | node-modules |

## cartoon  (`skills/cartoon`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`handmade`](skills/cartoon/scripts/handmade.py) | Lets a Blender scene look and move as if made by hand: claymation with finger marks, flat cartoon colours with an outline, stop-motion on twos. | module | no |  |
| [`mouths`](skills/cartoon/scripts/mouths.py) | Gives a figure the mouth shapes for what it says or sings, picture by picture, out of the words, their times and the sound. | module | no |  |

## check  (`skills/check`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`enough`](skills/check/scripts/enough.py) | Finds how many samples are enough, by rendering small pieces of ONE picture twice with different noise. | blender | optional |  |
| [`film_vs_pictures`](skills/check/scripts/film_vs_pictures.py) | Compares every picture of a finished film with the one it was made from, and names black, missing and doubled ones. | python | no |  |
| [`flicker`](skills/check/scripts/flicker.py) | Measures how much a film crawls and flickers from picture to picture, in places that hardly move. | python | no |  |
| [`mend`](skills/check/scripts/mend.py) | Makes single missing or spoiled pictures of a film out of their neighbours, so that nothing has to be rendered again. | python | no |  |
| [`one_picture`](skills/check/scripts/one_picture.py) | Finds things that look wrong in ONE picture only, for 1/24 of a second, also small ones and beside quick movement. | python | no |  |
| [`pictures`](skills/check/scripts/pictures.py) | Reads the pictures of a film one by one, from a folder of numbered pictures or from a finished film file. | module-python | no |  |
| [`scene_check`](skills/check/scripts/scene_check.py) | Checks in seconds what the renderer will really get from a Blender scene, without rendering and without the card. | blender | no |  |
| [`tells`](skills/check/scripts/tells.py) | Names what gives a picture away as computer-made, by looking at a Blender scene through its camera. | blender | no |  |
| [`viewings`](skills/check/scripts/viewings.py) | Prepares three viewings of a finished shot or preview, each with one job, and a table for what you see. | python | no |  |

## render  (`skills/render`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`farm`](skills/render/scripts/farm.py) | Runs commands on the other computers of a home network, sends files there, looks at jobs, stops them, gets results. | python | no |  |
| [`farm_clean`](skills/render/scripts/farm_clean.py) | Cleans the noise out of pictures that farm_raw_layers.py has saved, exactly as Blender itself would have done it. | blender | optional |  |
| [`farm_raw_layers`](skills/render/scripts/farm_raw_layers.py) | Leaves the noise in the pictures of any drawing program in Blender and saves all that cleaning them later needs. | blender | no |  |
| [`farm_remap`](skills/render/scripts/farm_remap.py) | Turns the file paths of a scene to their place on another computer, and ends Blender if a file is missing. | blender | no |  |
| [`farm_share`](skills/render/scripts/farm_share.py) | Lets several computers draw one film in small batches and checks every picture that comes back before it is used. | python | optional | blender |
| [`farm_there`](skills/render/scripts/farm_there.py) | The helper that farm.py puts on every other computer; it takes files, gives files, starts jobs and says how they are. | python | no |  |
| [`picture_gate`](skills/render/scripts/picture_gate.py) | Finds single faulty pictures in a rendered film, like a lamp that dropped out, a missing thing, a half written file. | python | no |  |
| [`render_film`](skills/render/scripts/render_film.py) | Draws a long film on this computer without waste, every sixth picture first, and goes on after a crash or a stop. | python | optional | blender |

## browser  (`skills/browser`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`build`](skills/browser/scripts/build.mjs) | Packs a page script and everything it imports (Three.js) into one file that runs without internet. | node | no | node-modules |
| [`frames`](skills/browser/scripts/frames.mjs) | Films a page picture by picture in real 4K: Three.js with the motion blur and the open lens of a camera, or any HTML page. | node | optional | node-modules |
| [`page_look`](skills/browser/scripts/page_look.mjs) | Opens an HTML page in an invisible browser, waits until it is ready and takes a picture of it; can also ask the page something. | node | optional | node-modules |
| [`page_look_gpu`](skills/browser/scripts/page_look_gpu.mjs) | Opens a page that needs WebGPU and lets the processor do the work of the graphics card; stops if it would get a real one. | node | no | node-modules |

## publish  (`skills/publish`)

| tool | what it does | runs in | card | needs |
|---|---|---|---|---|
| [`cover`](skills/publish/scripts/cover.py) | Makes the cover (thumbnail) of a film: puts a title on a still and says whether it can be read at the size of a stamp. | python | no |  |
