"""Makes one page on which the user hears sounds by tapping and marks what does not fit: for an agent that cannot
listen, the only real ears are theirs.

    python kit.py run listen_page OUT.html [--names a,b,c] [--shelf house] [--from FOLDER] [--title "New sounds"]
        sounds of your shelf (my_sounds), each as a film would get it, its parts one after the other. --from: only files
        below this folder of the shelf. --seconds 7: at most so long
    python kit.py run listen_page OUT.html --files take_1.wav take_2.wav mix_b.wav [--seconds 30]
        any sound files: voices to choose from, versions of a mix, places for a voice

One file, works on the phone and without the net; about 13 KB for each second of sound. All sounds are equally loud,
because the louder one of two always seems the better one. The crossed numbers stand at the bottom, the user only has to
say them; OUT_numbers.json says which name belongs to which number.

THE PAGE HOLDS THE SOUNDS THEMSELVES. With sounds of Sonniss in it, it is for the user alone and must never be published
or handed on (the page says so).
"""

# kit: runs=python card=no test=test_listen_page

import sys, os, json, base64, subprocess, html, io

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import my_sounds as O, numpy as np, soundfile as sf
ROOMS = dict(house='House and doors', kitchen='Kitchen', steps='Steps', animals='Animals',
    weather='Weather and nature', street='Street', people='People and children', toys='Toys and fun',
    science='Science')
HEAD = '''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>
*{box-sizing:border-box}html{color-scheme:dark;-webkit-text-size-adjust:100%%}body{margin:0;background:#2b2b2b;
color:#ececec;font:17px/1.4 system-ui,sans-serif}main{max-width:1180px;margin:auto;
padding:14px clamp(10px,2vw,28px) 120px}h1{font-size:clamp(22px,2.6vw,30px);font-weight:600;margin:4px 0 2px}
h2{font-size:18px;font-weight:600;margin:26px 0 8px}p{margin:4px 0 12px;max-width:75ch;color:#c9c9c9}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%%,330px),1fr));gap:8px}.t{display:flex;
background:#383838;border-radius:8px;overflow:hidden;position:relative}.t button{font:inherit;color:inherit;
background:none;border:0;cursor:pointer;min-height:56px;text-align:left}.p{flex:1;padding:9px 6px 9px 12px;
display:flex;gap:10px;align-items:baseline}.p b{font-weight:600;color:#a9a9a9;min-width:1.7em;
font-variant-numeric:tabular-nums}.p small{color:#b9b9b9;display:block;font-size:14px}
.x{width:52px;text-align:center!important;color:#9a9a9a!important;font-size:20px!important;
border-left:1px solid #2b2b2b!important}.x[aria-pressed=true]{background:#8d3a2c!important;color:#fff!important}
.t.on{background:#ececec;color:#1c1c1c}.t.on b,.t.on small{color:#4a4a4a}.t i{position:absolute;left:0;bottom:0;
height:3px;width:0;background:#c9632f}.t button:hover{background:rgba(255,255,255,.07)}
:focus-visible{outline:3px solid #fff;outline-offset:-3px}
#bar{position:fixed;left:0;right:0;bottom:0;background:#1c1c1c;padding:12px clamp(10px,2vw,28px);
border-top:1px solid #555;-webkit-user-select:text;user-select:text}</style></head><body><main>'''
TAIL = '''</main><div id="bar" role="status">Nothing marked yet.</div><script>
let a=new Audio(),now=null,t=0;const T=[...document.querySelectorAll('.t')];function stop(){a.pause();
if(now){now.classList.remove('on');now.querySelector('i').style.width='0';
now.querySelector('.p').setAttribute('aria-pressed','false')}now=null}
function run(){if(now&&a.duration){now.querySelector('i').style.width=100*a.currentTime/a.duration+'%'}
if(now)requestAnimationFrame(run)}
T.forEach(e=>{e.querySelector('.p').onclick=()=>{if(now===e){stop();return}stop();now=e;e.classList.add('on');
e.querySelector('.p').setAttribute('aria-pressed','true');a.src='data:audio/mpeg;base64,'+S[e.dataset.n];
a.play().catch(()=>{});run()};
e.querySelector('.x').onclick=()=>{const b=e.querySelector('.x');
b.setAttribute('aria-pressed',b.getAttribute('aria-pressed')!=='true');
const m=T.filter(q=>q.querySelector('.x').getAttribute('aria-pressed')==='true').map(q=>q.dataset.n);
document.getElementById('bar').textContent=
m.length?'Marked: '+m.join(', ')+'. Tell me these numbers.':'Nothing marked yet.'}
});a.onended=stop;
</script></body></html>'''
INTRO = '<h1>%s</h1><p>Tap a sound to hear it. Tap the cross if it %s; the numbers then stand at the bottom.%s</p>'
TILE = ('<div class="t" data-n="%d"><button class="p" aria-pressed="false"><b>%d</b><span>%s<small>%s</small></span>'
    '</button><button class="x" aria-pressed="false" aria-label="%d does not fit">&#10005;</button><i></i></div>')


def mp3(x):
    r = subprocess.run([moviekit.tool('ffmpeg'), '-v', 'error', '-f', 'f32le', '-ar', '48000', '-ac', '2', '-i', '-',
            '-c:a', 'libmp3lame', '-b:a', '80k', '-f', 'mp3', '-'], input=np.asarray(x, np.float32).tobytes(),
        capture_output=True)
    assert not r.returncode, r.stderr
    return base64.b64encode(r.stdout).decode()


def even(x, target, w):
    """equally loud, but a fire, a lock or drops keep their hard peaks: at most 4 dB of them are held down, otherwise
    the sound stays quieter"""
    return O._level(x, min(target, O.loud(x, w) + 20 * np.log10(.88 / np.abs(x).max()) + 4), w)


def cut(r, long):
    """what one hears of a sound: samples at 48 kHz, two sides"""
    if r.get('path'):
        x, sr = sf.read(r['path'], always_2d=True, dtype='float64', frames=-1)
        x = O._pace((x if x.shape[1] > 1 else np.repeat(x, 2, 1))[:int(long * sr), :2], sr, 1)
        return even(x, -19., .4)
    if r.get('bed'):
        return even(O.bed(r['name'], min(long, r['bed'][1] - r['bed'][0]), None, fade=.25), -25., None)
    V = list(r.get('parts', {}).values())
    a, b = r.get('hear') or (min(v[0] for v in V), max(v[1] for v in V)) if V else (0, r['seconds'])
    x, h = O.sound(r['name'], None, None, span=(a, min(b, a + long)))
    x = even(x, -19., .4)
    n = int(long * O.SR)
    if len(x) > n:
        x = x[:n].copy()
        f = int(.4 * O.SR)
        x[-f:] *= np.cos(np.linspace(0, np.pi / 2, f))[:, None] ** 2
    return np.r_[np.zeros((int(.05 * O.SR), 2)), x, np.zeros((int(.10 * O.SR), 2))]


def page(R, out, title, long=7.):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as P:
        M = list(P.map(lambda r: mp3(cut(r, long)), R))
    own = any(r['licence'] == 'sonniss' for r in R)
    h = HEAD % html.escape(title) + INTRO % (html.escape(title),
        'is not the one you want' if R[0].get('path') else 'does not fit its name',
        ' This page is only for you: these sounds may be used in films, but not passed on.' if own else '')
    last = None
    J = {}
    for i, (r, m) in enumerate(zip(R, M), 1):
        if r['shelf'] != last:
            room = ROOMS.get(r['shelf'], r['shelf'].capitalize())
            h += ('</div>' if last else '') + '<h2>%s</h2><div class="g">' % html.escape(room)
            last = r['shelf']
        w = r['what']
        w = w[0].upper() + w[1:]
        a, _, b = w.partition(': ') if ': ' in w else w.partition(', ')
        J[i] = m
        b = b[:1].upper() + b[1:]
        h += TILE % (i, i, html.escape(a), html.escape(b), i)
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(h + '</div>' + '<script>const S=' + json.dumps(J) + '</script>' + TAIL)
    print('%d sounds, %.1f MB, %s' % (len(R), os.path.getsize(out) / 1e6, out))
    return [(i, r['name']) for i, r in enumerate(R, 1)]


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
    if not A:
        sys.exit(__doc__)
    if '--files' in A:
        F = A[A.index('--files') + 1:]
        F = F[:next((i for i, a in enumerate(F) if a.startswith('--')), len(F))]
        R = [dict(name=os.path.basename(f), what=os.path.splitext(os.path.basename(f))[0].replace('_', ' '), path=f,
                shelf=os.path.basename(os.path.dirname(os.path.abspath(f))).replace('_', ' ') or 'files',
                licence='own') for f in F]
    else:
        names, where = opt('--names') and opt('--names').split(','), opt('--from', '')
        R = [r for r in O.table().values() if (not names or r['name'] in names) and where in r['file']
            and opt('--shelf', r['shelf']) == r['shelf'] and not r.get('weak')]
    if not R:
        sys.exit('no sounds to show. The shelf is %s (my_sounds); or give --files' % O.folder())
    L = page(R, A[0], opt('--title', 'Sounds'), float(opt('--seconds', 60 if '--files' in A else 7)))
    with open(os.path.splitext(A[0])[0] + '_numbers.json', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(dict(L), f, indent=0)
