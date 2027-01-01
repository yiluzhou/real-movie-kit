"""Searches 7,500 real sound recordings by professionals in a second (the free #GameAudioGDC bundles of Sonniss, 2015 to
2026, 214 GB) and fetches single files out of the big archives.

Nothing of Sonniss is in this kit, not even a list of the names: on first use the tool reads the tables of contents of
the 78 archives on the makers' server and keeps that list on this computer.

    python kit.py run sonniss index
        FIRST USE: shows the licence in short and stops. Show it to the user
    python kit.py run sonniss index --accepted 2.0
        after the user's yes to this version of the licence: notes the yes and makes the list (15 s, no sound is
        fetched). Again when a new bundle has come (March); the numbers of the files may change then
    python kit.py run sonniss find rain window [--not thunder,storm] [--max 20] [--year 2026] [--long 10-60] [--all]
        all words must fit; knows other words for the same thing (steps = footsteps, shoes). Prints number, MB, year,
        library, name. --max: at most so many MB. --long: only sounds of so many seconds, asks the net for each hit.
        --all: also monsters, weapons, magic, trailers, user interfaces. --n 40: so many lines
    python kit.py run sonniss shelves
        what there is for everyday films: twenty shelves, how many files
    python kit.py run sonniss look 1234 1240
        length, channels, sampling, without fetching the file (its first 64 KB); says if it holds hardly any sound
    python kit.py run sonniss get 1234 1240 [--to FOLDER]
        fetches them, checksum tested, and notes source and licence in FOLDER/FROM.md. ONLY AFTER THE USER HAS SAID YES
        to these files: name them, say the MB. Looks first whether the licence has changed
    python kit.py run sonniss test
        against a small server of its own, 5 s

THE LICENCE (version 2.0 of 27 August 2026, read on 2027-01-01, https://sonniss.com/gdc-bundle-license/). Yes: any
number of films, games, podcasts, for money or not, changed or not, nobody has to be named. NEVER: hand the sounds on as
sounds, also not changed, not in a public repository, a project template or a page for others (people who work on the
same film may have them); sell them as they are; say one made them; use them to train or improve any AI. Downloading
means accepting it. It is the licence of the day on which a file is fetched that counts.

NAMES ARE ALL ONE KNOWS BEFORE FETCHING. Of 95 files that we chose by name one was empty, two were far too quiet and
four were something else than the name lets one expect. So look at them: sound_card FOLDER --sheet OUT.png, then give
each a plain name with my_sounds add (it reads source and licence out of FROM.md). Thin in there: a quiet room at rest,
children who laugh, a dog that sighs. For those: find_sound, or a phone.
"""

# kit: runs=python card=no test=self:test from=sonniss

import sys, os, re, io, gzip, json, time, html, struct, zlib, urllib.request, collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import zip_from_afar as Z
WORK = moviekit.store('sonniss', must=False) + '/'
# the newest bundle, and all older ones
PAGES = ('https://gdc.sonniss.com/', 'https://sonniss.com/gameaudiogdc/')
SERVER = 'downloads.sonniss.com'
LICENCE = 'https://sonniss.com/gdc-bundle-license/'
SHORT = '''  Yes:    use the sounds in any number of films, games, podcasts, for money or not, changed or not;
          nobody has to be named.
  Never:  hand the sounds on as sounds, also not changed: no public repository, no project template, no page for others
          (people who work on the same film may have them); sell them as they are; say one made them;
          use them to train or improve any AI.
  Whoever downloads a file accepts this. Whole text: ''' + LICENCE
# the same thing, each finds the others
ALSO = [('step', 'steps', 'footstep', 'footsteps'), ('walk', 'walking', 'footstep', 'footsteps'),
    ('car', 'cars', 'vehicle', 'automobile'), ('child', 'children', 'kid', 'kids'), ('house', 'home', 'household'),
    ('sea', 'ocean', 'surf'), ('creek', 'stream', 'brook'),
    ('suburb', 'suburban', 'neighborhood', 'neighbourhood', 'residential', 'backyard', 'hood'), ('evening', 'dusk'),
    ('morning', 'dawn'), ('plane', 'airplane', 'aircraft'), ('train', 'railway', 'locomotive'), ('tram', 'streetcar'),
    ('subway', 'metro', 'underground'), ('laugh', 'laughter', 'laughing', 'giggle', 'chuckle'),
    ('applause', 'clapping', 'apls'), ('cheer', 'cheering', 'cheers'),
    ('restaurant', 'cafe', 'diner', 'cafeteria', 'bistro'), ('shop', 'store', 'supermarket', 'grocery'),
    ('fridge', 'refrigerator'), ('lab', 'laboratory'), ('hen', 'chicken', 'chickens'), ('rooster', 'cock'),
    ('goose', 'geese'), ('cloth', 'clothes', 'fabric', 'textile'), ('tap', 'faucet'),
    ('roomtone', 'room tone', 'ambroom'), ('fall', 'drop'), ('truck', 'lorry'), ('bike', 'bicycle'),
    ('mower', 'lawnmower'), ('dishes', 'crockery', 'plates'), ('woods', 'forest', 'woodland'),
    ('fire', 'campfire', 'fireplace', 'bonfire')]
# a wide word finds the things that belong to it, not the other way round
WIDE = {'people': 'crowd walla audience pedestrian chatter',
    'bird': 'songbird blackbird robin seagull crow sparrow finch owl',
    'insect': 'cricket crickets bee bees cicada cicadas mosquito fly flies',
    'kitchen': 'cooking dishes cutlery frying kettle oven fridge microwave sink spoon pot pan',
    'water': 'watr splash pour pouring faucet drip dripping', 'river': 'stream creek brook rapids',
    'wind': 'breeze gust gusts', 'leaf': 'leaves foliage', 'city': 'urban street traffic downtown',
    'traffic': 'street cars', 'farm': 'cow sheep goat pig horse rooster barn tractor',
    'paper': 'page book newspaper envelope cardboard', 'clock': 'tick ticking',
    'machine': 'machinery motor servo mechanism',
    'medical': 'hospital thermometer stethoscope optometrist dentist syringe',
    'breath': 'breathing inhale exhale sigh gasp', 'toy': 'toys squeaky rattle balloon marble',
    'storm': 'thunder thunderstorm lightning gale', 'boat': 'ship harbor harbour canoe rowing',
    'dog': 'puppy border collie terrier', 'cat': 'kitten meow', 'glass': 'glas bottle jar',
    'metal': 'metl steel iron tin', 'ice': 'icicle frozen', 'heart': 'heartbeat pulse',
    'funny': 'cartoon boing comedy slapstick', 'room': 'roomtone indoor ambroom'}
# what films about everyday life do not need
GAME = (r'magic|spell|monster|creature|sci.?fi|spaceship|weapon|\bguns?\b|rifle|pistol|cannon|howitzer|grenade|zombie|'
    r'horror|undead|demon|alien|\bui\b|interface|glitch|whoosh|trailer|cinematic|braam|robot|robo|laser|explosion|'
    r'bestiae|ethereal|warfare|battle|sword|gore|swoosh|transition|riser|drone[s_ ]|dark|haunt|portal|hologram|dubstep|'
    r'synth|vocoder|submachine|ak.?47|shotgun|bullet|tank\b|fighter jet|hit & punch|impact_low|power.?up|level.?up|'
    r'slot machine|casino|orc\b|goblin|dragon|banshee|strange game|game material|sub drop|designed')
SHELVES = {'dogs and cats': 'dog|cat|puppy|kitten',
    'farm animals': 'cow|sheep|horse|goat|pig|hen|chicken|rooster|duck|goose|donkey',
    'birds': 'bird|birds|seagull|crow|owl|sparrow|robin|songbird',
    'insects, frogs': 'cricket|crickets|cicada|cicadas|bee|bees|insect|insects|frog|frogs|fly|mosquito',
    'forest, wind, leaves': 'forest|woodland|leaves|wind|breeze|foliage|trees',
    'rain, thunder': 'rain|thunder|drizzle|raindrops',
    'river, sea, water': 'river|stream|creek|waterfall|ocean|sea|waves|water|splash|surf',
    'village, suburb, evening': 'suburb|suburban|neighborhood|village|residential|backyard|farm',
    'city, traffic, people': 'city|street|traffic|crowd|walla|market|mall|restaurant|cafe|pedestrian',
    'cars, buses': 'car|vehicle|bus|truck|pickup|van',
    'trains, boats, planes': 'train|tram|subway|boat|ship|airplane|aircraft|helicopter',
    'doors, locks, keys': 'door|doors|gate|lock|keys|latch',
    'steps': 'footstep|footsteps|steps|walk|walking|barefoot',
    'kitchen, food': 'kitchen|cooking|dishes|cutlery|frying|kettle|food|eating|knife|pan|pot',
    'rooms at rest': 'roomtone|room|interior|ventilation|fridge|office|classroom|hallway',
    'cloth, paper, small things': 'cloth|paper|jacket|book|bag|zipper|leather|cardboard|plastic',
    'wood, metal, glass, stone': 'wood|wooden|metal|glass|stone|rock|brick',
    'machines, laboratory, clocks':
        'machine|motor|clock|laboratory|hospital|medical|electric|hum|printer|servo|syringe',
    'children, laughing, clapping': 'children|kids|child|playground|laugh|laughter|applause|cheer|baby',
    'bells, toys, bubbles, ice': 'bell|bells|toy|bubble|bubbles|balloon|ice|chime|whistle'}


def words(s):
    s = re.sub(r'([a-z])([A-Z])|([A-Z]{2,})([A-Z][a-z])', lambda m: (m[1] or m[3]) + ' ' + (m[2] or m[4]), s)
    return [w for w in re.split(r'[^a-z0-9]+', s.lower()) if w]


def clean(n):
    n = n.replace('\\', '/')
    return re.sub(r'^Sonniss\.com[^/]*/', '', n)


def page(url):
    q = urllib.request.Request(url, headers=Z.AGENT)
    return urllib.request.urlopen(q, timeout=60).read().decode('utf-8', 'replace')


def licence():
    """(version, date from which it holds, whole text) as the makers' page says today; None if it does not answer"""
    try:
        t = re.sub(r'(?is)<(script|style|svg|noscript).*?</\1>', ' ', page(LICENCE))
    except OSError:
        return None
    t = re.sub(r'\s*\n\s*', '\n', html.unescape(re.sub(r'<[^>]+>', '\n', t)))
    m = re.search(r'Version\s+([\d.]+)\s*\S?\s*Effective\s+(\d+\s+\w+\s+\d{4})', t)
    return (m[1], m[2], t) if m else None


def accepted():
    """what was noted when the user said yes, or None"""
    p = WORK + 'licence.json'
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


def accept(version):
    """notes the user's yes to this version and keeps its text: the licence of the day of the download counts"""
    now = licence()
    if now and now[0] != version:
        raise SystemExit('the licence on the page is version %s of %s, not %s. Show this one to the user:\n%s' % (
                now[0], now[1], version, SHORT))
    os.makedirs(WORK, exist_ok=True)
    with open(WORK + 'licence.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(dict(version=version, effective=now[1] if now else '?', accepted_on=time.strftime('%Y-%m-%d'),
                page=LICENCE, page_answered=bool(now)), f, indent=1)
    if now:
        with open(WORK + 'licence_%s.txt' % version, 'w', encoding='utf-8', newline='\n') as f:
            f.write(now[2])


def ask_user():
    now = licence()
    raise SystemExit('THE SOUNDS OF SONNISS HAVE A LICENCE. Version %s, in short:\n%s\n\nShow this to your user and '
        'ask. After a yes:\n  python kit.py run sonniss index --accepted %s' % ('%s of %s' % now[:2] if now
            else '? (the page did not answer: the user has to open it)', SHORT, now[0] if now else 'VERSION'))


def index(version=None):
    if version:
        accept(version)
    if not accepted():
        ask_user()
    t = ''.join(page(p) for p in PAGES)
    U = list(dict.fromkeys(html.unescape(u) for u in re.findall(r'href="([^"]+\.zip)"', t) if SERVER in u))
    if not U:
        raise SystemExit('no archives found on the pages of Sonniss: has the page changed? ' + ' '.join(PAGES))
    from concurrent.futures import ThreadPoolExecutor

    def one(u):
        for k in range(3):
            try:
                return u, Z.contents(u)
            except BaseException as e:
                w = str(e)
                time.sleep(2)
        print('did not answer:', u, w)
        return u, (0, [])
    with ThreadPoolExecutor(5) as P:
        return keep(dict(P.map(one, U)))


def keep(J):
    """J: {address: (size, files)} -> the list on this computer, only sounds"""
    Y = lambda u: int((re.search(r'GDC\s*(20\d\d)', u.replace('%20', ' ')) or ['', '2015'])[1])
    U = sorted(J, key=lambda u: (Y(u), u))
    L = []
    for i, u in enumerate(U):
        for e in sorted(J[u][1], key=lambda e: e['name']):
            if e['name'].lower().endswith(('.wav', '.aif', '.aiff', '.flac',
                    '.mp3')) and '__MACOSX' not in e['name'] and e['size'] > 2000:
                L.append([i, e['name'], e['packed'], e['size'], e['method'], e['crc'], e['at']])
    B = dict(made=time.strftime('%Y-%m-%d'), zips=[[u, Y(u), J[u][0]] for u in U], files=L)
    os.makedirs(WORK, exist_ok=True)
    with gzip.open(WORK + 'list.json.gz', 'wt', encoding='utf-8') as f:
        f.write(json.dumps(B, ensure_ascii=False))
    print('%d sounds in %d archives, %.0f GB, %s' % (len(L), len(U), sum(j[0] for j in J.values()) / 1e9,
            WORK + 'list.json.gz'))
    return B


def book():
    p = WORK + 'list.json.gz'
    if not os.path.exists(p):
        ask_user()
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        return json.load(f)


def fits(want, have):
    """how well this wanted word stands in the name: 3 the word itself (dog, dogs), 2 its beginning (rain in raining,
    glass in RAINGlas), 1 another word for it or a thing that belongs to it, 0 not"""
    w = want.lower()
    one = w[:-1] if w.endswith('s') and len(w) > 3 else w
    if w in have or one in have or one + 's' in have:
        return 3
    if len(one) > 3 and any(h.startswith(one) or (len(h) > 3 and one.startswith(h) and len(one) - len(h) < 2)
        for h in have):
        return 2
    wide = WIDE.get(w, WIDE.get(one, '')).split()
    return 1 if any(w in g and any(q in have for q in g) for g in ALSO) or any(q in have for q in wide) else 0


def find(q, no=(), most=1e9, year=None, everything=False, B=None):
    B = B or book()
    out = []
    for k, (i, n, p, s, *_) in enumerate(B['files']):
        c = clean(n)
        u, y, _ = B['zips'][i]
        if (year and y != year) or p > most * 1e6 or (not everything and re.search(GAME, c, re.I)):
            continue
        lib, _, name = c.rpartition('/')
        a, b = set(words(name)), set(words(lib))
        score = 0
        for w in q:
            f = max(fits(w, a) * 2, fits(w, b))
            score += f
            if not f:
                break
        else:
            if not any(max(fits(w, a), fits(w, b)) > 1 for w in no):
                out.append((-score, p, k, y, lib, name))
    return sorted(out)


def ours():
    """{library/name: what we know of it, because it lies on the user's shelf already}"""
    import my_sounds
    D = {}
    for r in my_sounds.table().values():
        m = re.match(r'Sonniss \d+: (.*)', r.get('source', ''))
        if m:
            D[m[1]] = 'ON THE SHELF: ' + r['name'] + (', weak' if r.get('weak') else '')
    return D


def head(B, k):
    """(seconds, channels, samples a second, bits) out of the first 64 KB"""
    i, n, p, s, m, c, at = B['files'][k]
    u = B['zips'][i][0]
    h = Z.ask(u, at, at + 29)
    ln, le = struct.unpack('<HH', h[26:30])
    a = at + 30 + ln + le
    r = Z.ask(u, a, a + min(p, 65536) - 1)
    d = r if m == 0 else zlib.decompressobj(-15).decompress(r)
    return wave_head(d, s)


def wave_head(d, size):
    if d[:4] not in (b'RIFF', b'RF64') or d[8:12] != b'WAVE':
        return None
    q, f, n = 12, None, 0
    while q + 8 <= len(d):
        t, l = d[q:q + 4], struct.unpack('<I', d[q + 4:q + 8])[0]
        if t == b'fmt ':
            f = struct.unpack('<HHIIHH', d[q + 8:q + 24])
        if t == b'data':
            n = l if 0 < l < 0xfffffff0 else size - q - 8
            break
        q += 8 + l + (l & 1)
    if not f:
        return None
    return (n or size) / max(f[3], 1), f[1], f[2], f[5]


def get(ks, to, B=None, hands=3):
    """three at a time; what lies there already is not fetched again; one that does not come does not stop the others:
    call it again"""
    from concurrent.futures import ThreadPoolExecutor
    B = B or book()
    yes, now = accepted(), licence()
    if not yes or now and now[0] != yes['version']:
        if yes:
            print('the licence has changed since the yes of %s (then version %s).' % (yes['accepted_on'],
                    yes['version']))
        ask_user()
    q = os.path.join(to, 'FROM.md')
    os.makedirs(to, exist_ok=True)
    t = open(q, encoding='utf-8').read() if os.path.exists(q) else ''
    there = {int(k): f for f, k in re.findall(r'^- `([^`]+)`: number (\d+),', t,
            re.M) if os.path.exists(os.path.join(to, f))}
    todo = [k for k in dict.fromkeys(ks) if k not in there]
    took = [(os.path.join(to, there[k]), k) for k in dict.fromkeys(ks) if k in there]
    lost = []
    if todo and 'gdc-bundle-license' not in t:
        with open(q, 'w', encoding='utf-8', newline='\n') as h:
            h.write('Sounds of the #GameAudioGDC bundles, Sonniss Ltd., licence %s of %s, %s : in any film, no name '
                'needed. **Never hand these files on as sounds, never train AI with them.**\n\n%s' % (yes['version'],
                    yes['effective'], 'https://sonniss.com/gdc-bundle-license/', t))

    def one(k):
        i, n, p, s, m, c, at = B['files'][k]
        try:
            return k, Z.fetch(B['zips'][i][0], dict(name=n, packed=p, size=s, method=m, crc=c, at=at, locked=False),
                to), None
        except (SystemExit, Exception) as e:
            return k, None, str(e)
    with ThreadPoolExecutor(hands) as P:
        for k, f, w in P.map(one, todo):
            i, n, p, s, *_ = B['files'][k]
            if w:
                lost.append(k)
                print('DID NOT COME: %d %s: %s' % (k, os.path.basename(clean(n)), w), flush=True)
                continue
            took.append((f, k))
            print('%.1f MB  %s' % (s / 1e6, f), flush=True)
            with open(q, 'a', encoding='utf-8', newline='\n') as h:
                h.write('- `%s`: number %d, %s, "%s", %.1f MB, fetched %s\n' % (os.path.basename(f), k,
                        B['zips'][i][0], clean(n), s / 1e6, time.strftime('%Y-%m-%d')))
    print('%d of %d are there%s' % (len(took), len(took) + len(lost),
            ', missing: ' + ' '.join(map(str, lost)) if lost else ''))
    took and print('now look at them:  python kit.py run sound_card "%s" --sheet OUT.png\nthen name them:    '
        'python kit.py run my_sounds add FILE NAME --shelf house --what "..."' % to)
    return took


def test():
    import zipfile, threading, http.server, tempfile, shutil, wave, contextlib
    import my_sounds
    global WORK, PAGES, LICENCE, SERVER
    d = tempfile.mkdtemp(dir=moviekit.temp()).replace('\\', '/')
    b = io.BytesIO()
    w = wave.open(b, 'wb')
    w.setnchannels(2)
    w.setsampwidth(3)
    w.setframerate(48000)
    w.writeframes(os.urandom(6 * 48000 // 2) * 3)
    w.close()
    W = b.getvalue()
    z = io.BytesIO()
    q = zipfile.ZipFile(z, 'w')
    for n, m in (('Sonniss.com - GDC 2019 - Part 1of1/Lib - Dog Vocalisations/ANMLDog_Dog Lying Down_X.wav', 8),
        ('Lib - Rain/RAINGlas_Heavy Rain On Window_01.wav', 0), ('Lib - Monster Roars/Dog Monster 01.wav', 0),
        ('__MACOSX/Lib/._Dog.wav', 0), ('License.pdf', 0), ('Lib - Shoes/Footstep Gravel.wav', 0)):
        q.writestr(n, W if n.endswith('.wav') else 'x' * 3000, m)
    q.close()
    data, version = z.getvalue(), ['2.0']

    class H(http.server.BaseHTTPRequestHandler):
        def do_HEAD(s):
            s.send_response(200)
            s.send_header('Content-Length', str(len(data)))
            s.send_header('Accept-Ranges', 'bytes')
            s.end_headers()

        def do_GET(s):
            m = re.match(r'bytes=(\d+)-(\d+)', s.headers.get('Range') or '')
            if m:
                r = data[int(m[1]):int(m[2]) + 1]
            elif 'licence' in s.path:
                r = ('<p>Version %s &middot; Effective 27 August 2026 &middot;</p>' % version[0]).encode()
            else:
                r = ('<a href="http://127.0.0.1:%d/GDC%%202019.zip">all</a>' % s.server.server_port).encode()
            s.send_response(206 if m else 200)
            s.send_header('Content-Length', str(len(r)))
            s.end_headers()
            s.wfile.write(r)

        def log_message(s, *a):
            pass

    def stops(f, *a):
        """what it says when it refuses"""
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                f(*a)
            except SystemExit as e:
                return str(e)
        return ''

    v = http.server.HTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=v.serve_forever, daemon=True).start()
    u = 'http://127.0.0.1:%d/' % v.server_port
    old = WORK, PAGES, LICENCE, SERVER
    WORK, PAGES, LICENCE, SERVER = d + '/work/', (u + 'pages',), u + 'licence', '127.0.0.1'
    my_sounds.use(d + '/shelf')
    first = stops(index)
    ok = [('without a yes: shows the licence and makes no list', 'Never:' in first and '--accepted 2.0' in first
            and not os.path.exists(WORK)),
        ('a yes to another version than the one on the page is refused', 'not 1.0' in stops(index, '1.0'))]
    with contextlib.redirect_stdout(io.StringIO()):
        index('2.0')
    B = book()
    ok += [('the yes is noted, with the text of the licence', accepted()['version'] == '2.0'
            and 'Effective 27 August 2026' in open(WORK + 'licence_2.0.txt', encoding='utf-8').read()),
        ('only the four sounds are in the list', len(B['files']) == 4 and B['zips'][0][1] == 2019)]
    N = lambda *a, **k: [r[5] for r in find(*a, B=B, **k)]
    ok += [('dog: the lying dog, not the monster', N(['dog']) == ['ANMLDog_Dog Lying Down_X.wav']),
        ('--all brings the monster too', len(N(['dog'], everything=True)) == 2),
        ('another word: steps', N(['steps', 'gravel']) == ['Footstep Gravel.wav']),
        ('glass finds RAINGlas', N(['rain', 'glass']) == ['RAINGlas_Heavy Rain On Window_01.wav']),
        ('--not', N(['rain'], no=['window']) == [])]
    k = find(['dog'], B=B)[0][2]
    h = head(B, k)
    ok.append(('length out of the first part (1.5 s, 2 channels, 48000, 24 bits)',
            h and abs(h[0] - 1.5) < .01 and h[1:] == (2, 48000, 24)))
    with contextlib.redirect_stdout(io.StringIO()):
        f = get([k], d + '/to', B)[0][0]
        g = get([k, k], d + '/to', B)
        broken = dict(B, files=[list(r) for r in B['files']])
        j = (k + 1) % 4
        broken['files'][j][5] = 1
        l = [q for q in range(4) if q not in (j, k)]
        r = get([k, j] + l, d + '/to', broken)
        e = my_sounds.add(f, 'dog_down', 'animals', 'a dog lies down', bed=True)
    notes = open(d + '/to/FROM.md', encoding='utf-8').read()
    ok += [('not fetched twice', len(g) == 1 and notes.count('number %d,' % k) == 1),
        ('a damaged one does not stop the others', sorted(q[1] for q in r) == sorted([k] + l)),
        ('fetched whole', open(f, 'rb').read() == W),
        ('licence and source are noted', 'Never hand' in notes and 'licence 2.0' in notes and 'number %d' % k in notes),
        ('the shelf takes them over, and the list marks it', e['licence'] == 'sonniss'
            and ours() == {clean(B['files'][k][1]): 'ON THE SHELF: dog_down'})]
    version[0] = '3.0'
    ok.append(('a new licence: nothing is fetched before a new yes', '--accepted 3.0' in stops(get, l, d + '/to2', B)
            and not os.path.exists(d + '/to2')))
    v.shutdown()
    shutil.rmtree(d)
    WORK, PAGES, LICENCE, SERVER = old
    [print('TEST', 'ok ' if q else 'BAD', w) for w, q in ok]
    bad = [w for w, q in ok if not q]
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    sys.exit(bool(bad))


def show(L, B, long=None, n=40):
    if long:
        from concurrent.futures import ThreadPoolExecutor
        L = L[:80]
        with ThreadPoolExecutor(5) as P:
            H = list(P.map(lambda r: head(B, r[2]), L))
        L = [(r, h) for r, h in zip(L, H) if h and long[0] <= h[0] <= long[1]]
    else:
        L = [(r, None) for r in L]
    O = ours()
    for (s, p, k, y, lib, name), h in L[:n]:
        print('%5d %7.1f MB %s %d  %s | %s%s' % (k, p / 1e6, '%6.1f s %d ch ' % h[:2] if h else '', y, lib[:44],
                name[:150], '   <- ' + O[lib + '/' + name] if lib + '/' + name in O else ''))
    print('%d fit%s' % (len(L), ', the first %d are shown (--n)' % n if len(L) > n else ''))


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
    if not A or A[0] not in ('find', 'shelves', 'look', 'get', 'index', 'test'):
        sys.exit(__doc__)
    skip = {A.index(n) + 1 for n in ('--not', '--max', '--year', '--long', '--n', '--to', '--accepted') if n in A}
    free = [a for i, a in enumerate(A) if i and not a.startswith('--') and i not in skip]
    if A[0] == 'test':
        test()
    elif A[0] == 'index':
        index(opt('--accepted'))
    elif A[0] == 'find':
        B = book()
        l = opt('--long')
        show(find(free, [w for w in opt('--not', '').split(',') if w], float(opt('--max', 1e9)),
                int(opt('--year', 0)) or None, '--all' in A, B), B, [float(q) for q in l.split('-')] if l else None,
            int(opt('--n', 40)))
    elif A[0] == 'shelves':
        B = book()
        C = collections.Counter()
        M = collections.Counter()
        plain = 0
        X = {k: set(v.split('|')) for k, v in SHELVES.items()}
        for i, n, p, *_ in B['files']:
            c = clean(n)
            if re.search(GAME, c, re.I):
                continue
            plain += 1
            w = set(words(c))
            [(C.update([k]), M.update({k: p})) for k, v in X.items() if w & v]
        print('%d sounds, %d of them for everyday films (no monsters, weapons, magic, trailers)' % (len(B['files']),
                plain))
        [print('  %5d files %6.1f GB  %-32s find %s' % (C[k], M[k] / 1e9, k, SHELVES[k].split('|')[0]))
            for k in SHELVES]
    elif A[0] == 'look':
        B = book()
        for k in map(int, free):
            h = head(B, k)
            print('%5d  %s  %s%s' % (k,
                    '%.1f s, %d channels, %d samples a second, %d bits, %.1f MB' % (*h,
                        B['files'][k][2] / 1e6) if h else 'no WAV', clean(B['files'][k][1]),
                    '   <- ONLY %.0f %% OF THIS FILE IS SOUND' % (
                        100 * h[0] * h[1] * h[2] * h[3] / 8 / B['files'][k][3]) if h
                    and h[0] * h[1] * h[2] * h[3] / 8 < .1 * B['files'][k][3] else ''))
    else:
        get([int(k) for k in free], opt('--to') or WORK + 'fetched')
