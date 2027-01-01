"""Keeps every try of a picture, says what really changed between two, and makes a page to choose from by tapping.

    python kit.py run takes keep FOLDER "NAME" PICTURE.png [MORE.png] [--with build.py shots.py]
        [--set ev=12.0 hour=10.5] [--note "curtains whiter"]
    python kit.py run takes changed BEFORE.png AFTER.png [OUT.jpg]
    python kit.py run takes page OUT.html "The living room" [--intro "One sentence."] [--slide Hour]
        "Hour=8:30" A.png "Hour=10:30" B.png "Hour=10:30;Floor=oak" C.png ...

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, takes                               # in a script
    takes.keep(folder, name, [pictures], files=[scripts], note="", ev=12.0)

keep      a folder of its own for every try: the picture, a COPY of the scripts that made it, the numbers, the time. A
          name is used once, nothing is ever written over. Afterwards it says what has changed against the try before
          (same picture name, same size). To go back: copy the scripts out of the old try, never edit them there
changed   four answers, each means something else to do:
            NOTHING CHANGED     the edit never reached the picture: old .blend file, other object, outside the frame
            THE CAMERA MOVED    by so many pixels: everything else cannot be compared
            THE LIGHT CHANGED   everywhere by so many stops; what differs beyond that is named separately
            PLACES              boxes in shares of the picture (left, top, width, height), strongest first. A place that
                                nobody meant to change is a question
          Noise of the renderer and fine grain do not count. Smaller than a two-hundredth of the picture's width it
          finds nothing; a new lamp in ONE place shifts light everywhere, so several weak boxes follow a strong one
page      one file, also for the phone, without internet: all pictures lie in exactly the same place and change by
          tapping; press the picture to see the one before. That shows small differences that nobody sees side by side.
          Each picture has a number: "take 3" is an answer. Several properties ("Light=evening;Camera=low") become rows
          of buttons; --slide makes a slider out of one of them. Only pictures from the same camera and with the same
          exposure, or say in the intro that they differ

Processor only, a second or two.
"""

# kit: runs=python card=no test=self:test from=ashen-engine

import base64
import hashlib
import html
import json
import os
import re
import shutil
import sys
import tempfile
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit



def read(p):
    im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None:
        sys.exit('cannot read ' + str(p))
    im = im[..., :3] if im.ndim == 3 else np.repeat(im[..., None], 3, 2)
    return im.astype(np.float32) / (65535 if im.dtype == np.uint16 else 255)


def lin(x):
    return np.where(x <= .04045, x / 12.92, ((np.clip(x, 0, 1) + .055) / 1.055) ** 2.4).astype(np.float32)


def back(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055).astype(np.float32)


def difference(A, B):
    """dict(what, shift, stops, share, places=[(left, top, width, height, how strong)], mask)"""
    if A.shape != B.shape:
        return dict(what='size',
            text='different sizes: %d x %d and %d x %d' % (A.shape[1], A.shape[0], B.shape[1], B.shape[0]))
    h, w = A.shape[:2]
    k = 960 / w if w > 960 else 1.0
    if k < 1:
        A, B = (cv2.resize(x, (960, round(h * k)), interpolation=cv2.INTER_AREA) for x in (A, B))
    h1, w1 = A.shape[:2]
    g = [cv2.GaussianBlur(x.mean(2), (0, 0), 1.2) for x in (A, B)]
    edge = [cv2.Laplacian(x, cv2.CV_32F) for x in g]
    win = cv2.createHanningWindow((w1, h1), cv2.CV_32F)
    (dx, dy), sure = cv2.phaseCorrelate(edge[0], edge[1], win)
    same = float((edge[0] * edge[1]).sum() / (np.sqrt((edge[0] ** 2).sum() * (edge[1] ** 2).sum()) + 1e-9))
    far = float(np.hypot(dx, dy))
    if far > .6 and sure > .12 and same < .9:  # do the two fit better when one is pushed over the other?
        M = np.float32([[1, 0, dx], [0, 1, dy]])
        moved = cv2.warpAffine(g[0], M, (w1, h1))
        m = max(8, int(far) + 2)
        err = lambda p, q: float(np.abs(p - q)[m:-m, m:-m].mean())
        if err(moved, g[1]) < .72 * err(g[0], g[1]):
            return dict(what='camera', shift=(dx / k, dy / k),
                text='THE CAMERA MOVED by about %.1f pixels to the %s and %.1f %s (of %d): nothing else can be compared' % (
                    abs(dx) / k, 'left' if dx > 0 else 'right', abs(dy) / k, 'up' if dy > 0 else 'down', w))
    a, b = lin(cv2.GaussianBlur(A, (0, 0), w1 / 420)), lin(cv2.GaussianBlur(B, (0, 0), w1 / 420))
    y = [x @ np.float32([.0722, .7152, .2126]) for x in (a, b)]
    ok = (y[0] > .008) & (y[0] < .8) & (y[1] > .008) & (y[1] < .8)
    q = np.log2(y[1][ok] / y[0][ok]) if ok.sum() > 500 else np.zeros(1)
    stops = float(np.median(q))
    wide = float((np.abs(q - stops) < .12 + .35 * abs(stops)).mean())
    light = abs(stops) > .045 and wide > .6
    # what the noise can do after the blur; measured in the fine detail only, so that a large change does not hide
    # itself
    D = np.abs(back(b) - back(a * (2 ** stops if light else 1))).max(2)
    e = B - A
    fine = float(np.median(np.abs(e - cv2.GaussianBlur(e, (0, 0), 2)))) / .6745
    t = min(max(.022, 5 * fine / (3.54 * w1 / 420)), .06)

    def spots(t):
        mask = cv2.morphologyEx((D > t).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, L, S, _ = cv2.connectedComponentsWithStats(cv2.dilate(mask, np.ones((9, 9), np.uint8)))
        P = []
        for i in range(1, n):
            m = (L == i) & (mask > 0)
            size = int(m.sum())
            if size >= (w1 / 200) ** 2:
                P.append((S[i, 0] / w1, S[i, 1] / h1, S[i, 2] / w1, S[i, 3] / h1, float(D[m].mean()), size, i))
        P.sort(key=lambda p: -p[4] * p[5] ** .5)
        return P, np.isin(L, [p[6] for p in P]) & (mask > 0)
    P, keep = spots(t)
    share = float(keep.mean())
    T = []
    most = share > .35
    # nearly everything is a little different: then only the strongest eighth is worth a box
    if most:
        P, keep = spots(max(t, float(np.percentile(D[keep], 88))))
    if light:
        T.append('THE LIGHT CHANGED everywhere: %+.2f stops' % stops)
    if P:
        T.append('%.1f %% of the picture changed%s, %s%d place%s:' % (100 * share, ' beyond that' if light else '',
                'strongest: ' if most else '', len(P), 's' if len(P) > 1 else ''))
    for p in P[:6]:
        T.append('  %.2f,%.2f  %.2f x %.2f   by %d of 255' % (p[0], p[1], p[2], p[3], round(255 * p[4])))
    if not T:
        T.append('NOTHING CHANGED: the edit did not reach the picture (old file, other object, outside the frame?)')
    return dict(what='light' if light and not P else 'places' if P else 'nothing', stops=stops if light else 0.0,
        share=share, places=[p[:5] for p in P], text='\n'.join(T), mask=keep)


def changed(a, b, out=None):
    A, B = read(a), read(b)
    r = difference(A, B)
    print('CHANGED %s -> %s\n%s' % (os.path.basename(a), os.path.basename(b), r['text']))
    if out and 'mask' in r:
        h, w = r['mask'].shape
        q = [cv2.resize(x, (w, h), interpolation=cv2.INTER_AREA) for x in (A, B)]
        m = q[1] * .35 + .10
        m[r['mask']] = q[1][r['mask']]
        m = (np.clip(m, 0, 1) * 255).astype(np.uint8)
        for p in r['places'][:6]:
            cv2.rectangle(m, (int(p[0] * w), int(p[1] * h)), (int((p[0] + p[2]) * w), int((p[1] + p[3]) * h)),
                (255, 255, 255), 2)
        cv2.imencode('.jpg', np.hstack([(np.clip(x, 0, 1) * 255).astype(np.uint8) for x in q] + [m]),
            [1, 90])[1].tofile(out)
        print('picture:', out)
    return r


def keep(folder, name, pictures, files=(), note='', **values):
    """one try: its own folder, never written over"""
    pictures = [pictures] if isinstance(pictures, str) else list(pictures)
    d = os.path.join(folder, name)
    if os.path.exists(d):
        raise SystemExit('%s exists. Keep that try and give this one a new name.' % d)
    for p in [*pictures, *files]:
        if not os.path.isfile(p):
            raise SystemExit('missing: ' + p)
    old = []
    for n in os.listdir(folder) if os.path.isdir(folder) else []:
        try:
            old.append((json.load(open(os.path.join(folder, n, 'take.json'), encoding='utf8'))['made'], n))
        except (OSError, ValueError, KeyError):
            pass
    os.makedirs(d)
    T = dict(name=name, made=time.time(), when=time.strftime('%Y-%m-%d %H:%M:%S'), note=note, values=values,
        pictures={}, scripts={})
    for kind, L in (('pictures', pictures), ('scripts', files)):
        for p in L:
            q = os.path.join(d, os.path.basename(p))
            shutil.copy2(p, q)
            T[kind][os.path.basename(p)] = hashlib.sha256(open(q, 'rb').read()).hexdigest()[:16]
    json.dump(T, open(os.path.join(d, 'take.json'), 'w', encoding='utf8'), indent=1, ensure_ascii=False)
    print('KEPT', d, values or '', note)
    for p in map(os.path.basename, pictures):  # against the last try with the same picture
        for _, n in sorted(old, reverse=True):
            q = os.path.join(folder, n, p)
            if os.path.isfile(q):
                print('against "%s":' % n)
                print(difference(read(q), read(os.path.join(d, p)))['text'])
                break
    return d


PAGE = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%(title)s</title><style>
*{box-sizing:border-box}html{color-scheme:dark;-webkit-text-size-adjust:100%%}body{margin:0;background:#2b2b2b;color:#ececec;font:17px/1.45 system-ui,sans-serif}main{max-width:1500px;margin:auto;padding:14px clamp(10px,2vw,28px) 40px}
h1{font-size:clamp(21px,2.4vw,30px);font-weight:600;margin:4px 0 2px}p{margin:4px 0 12px;max-width:95ch;color:#c9c9c9}#stage{position:relative;background:#1c1c1c;cursor:pointer;touch-action:pan-y;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}#stage img{display:block;width:100%%;height:auto;pointer-events:none}
#no{position:absolute;left:10px;top:8px;background:rgba(20,20,20,.72);padding:3px 11px;border-radius:5px;font-size:15px}fieldset{border:0;padding:0;margin:14px 0 0}legend{padding:0;color:#c9c9c9;font-size:15px;margin-bottom:5px}.b{display:flex;flex-wrap:wrap;gap:8px}
button{font:inherit;color:#ececec;background:#3a3a3a;border:1px solid #6a6a6a;border-radius:7px;min-height:44px;padding:7px 16px;cursor:pointer}button:hover{background:#484848}button[aria-pressed=true]{background:#ececec;color:#1c1c1c;border-color:#ececec;font-weight:600}button:disabled{opacity:.35;cursor:default}
:focus-visible{outline:3px solid #fff;outline-offset:2px}input[type=range]{width:100%%;height:44px;accent-color:#ececec;display:block}#say{margin-top:16px;color:#ececec}</style></head><body><main><h1>%(title)s</h1><p>%(intro)s</p>
<div id="stage" role="img" aria-live="polite"><img alt=""><div id="no"></div></div><div id="rows"></div><p id="say"></p></main><script>
const P=%(data)s,SLIDE=%(slide)s;const $=q=>document.querySelector(q),im=$('#stage img'),L=P.map(p=>{const i=new Image();i.src=p.s;return i});let now=0,before=0,held=false;
const groups=[];P.forEach(p=>Object.entries(p.t).forEach(([k,v])=>{let g=groups.find(g=>g.k===k);if(!g)groups.push(g={k,v:[]});if(!g.v.includes(v))g.v.push(v)}));
const words=p=>Object.entries(p.t).map(([k,v])=>k+' '+v).join(', ');
function show(i){im.src=L[i].src;const p=P[i];$('#no').textContent=(i+1)+(held?'  (before)':'');$('#stage').setAttribute('aria-label','Picture '+(i+1)+': '+words(p))}
function paint(){show(now);document.querySelectorAll('[data-k]').forEach(b=>b.setAttribute('aria-pressed',P[now].t[b.dataset.k]===b.dataset.v));document.querySelectorAll('input[data-k]').forEach(r=>{const g=groups.find(g=>g.k===r.dataset.k);r.value=g.v.indexOf(P[now].t[g.k]);r.setAttribute('aria-valuetext',P[now].t[g.k]||'');r.previousElementSibling.textContent=g.k+': '+(P[now].t[g.k]||'')});
 $('#say').innerHTML='You see <b>number '+(now+1)+'</b> ('+words(P[now]).replace(/[<&]/g,'')+').'+(before!==now?' Press the picture to see number '+(before+1)+' again.':'')}
function go(i){if(i===now)return;before=now;now=i;paint()}
function pick(k,v){let best=-1,score=-1;P.forEach((p,i)=>{if(p.t[k]!==v)return;const s=groups.filter(g=>g.k!==k&&p.t[g.k]===P[now].t[g.k]).length;if(s>score){score=s;best=i}});if(best>=0)go(best)}
groups.forEach(g=>{const f=document.createElement('fieldset');if(g.k===SLIDE){f.innerHTML='<legend></legend>';const r=document.createElement('input');r.type='range';r.autocomplete='off';r.min=0;r.max=g.v.length-1;r.step=1;r.dataset.k=g.k;r.setAttribute('aria-label',g.k);r.oninput=()=>pick(g.k,g.v[+r.value]);f.append(r)}
 else{const l=document.createElement('legend');l.textContent=g.k;const d=document.createElement('div');d.className='b';g.v.forEach(v=>{const b=document.createElement('button');b.type='button';b.textContent=v;b.dataset.k=g.k;b.dataset.v=v;b.onclick=()=>pick(g.k,v);d.append(b)});f.append(l,d)}$('#rows').append(f)});
const st=$('#stage'),down=e=>{held=true;show(before)},up=()=>{if(held){held=false;show(now)}};st.addEventListener('pointerdown',down);['pointerup','pointerleave','pointercancel'].forEach(n=>st.addEventListener(n,up));st.addEventListener('contextmenu',e=>e.preventDefault());
document.addEventListener('keydown',e=>{if(e.target.matches&&e.target.matches('input'))return;if(e.key==='ArrowRight')go((now+1)%%P.length);if(e.key==='ArrowLeft')go((now+P.length-1)%%P.length);if(/^[1-9]$/.test(e.key)&&P[+e.key-1])go(+e.key-1)});
paint();window.READY=true;</script></body></html>'''


def page(out, title, pics, intro='', slide=None, wide=1600):
    """pics: [(tags, file)], tags = dict or 'Light=evening;Camera=low'"""
    D = []
    for t, p in pics:
        t = t if isinstance(t, dict) else dict(q.split('=', 1) for q in t.split(';'))
        im = read(p)
        h, w = im.shape[:2]
        if w > wide:
            im = cv2.resize(im, (wide, round(h * wide / w)), interpolation=cv2.INTER_AREA)
        D.append(dict(t=t,
                s='data:image/jpeg;base64,'
                + base64.b64encode(cv2.imencode('.jpg', (np.clip(im, 0, 1) * 255 + .5).astype(np.uint8),
                        [1, 90])[1].tobytes()).decode()))
    if len({json.dumps(d['t'], sort_keys=True) for d in D}) < len(D):
        raise SystemExit('two pictures have the same properties: nobody could choose between them')
    s = PAGE % dict(title=html.escape(title),
        intro=html.escape(intro
            or 'Tap to change the picture. Everything stays in its place, so you see exactly what differs.'),
        data=json.dumps(D, ensure_ascii=False).replace('</', '<\\/'), slide=json.dumps(slide))
    open(out, 'w', encoding='utf8').write(s)
    print('PAGE %s: %d pictures, %.1f MB' % (out, len(D), os.path.getsize(out) / 1e6))
    return out


def test():
    bad = []
    ok = lambda c, n: (print('  %s  %s' % ('right' if c else 'WRONG', n)), None if c else bad.append(n))
    g = np.random.default_rng(3)
    y, x = np.mgrid[0:540, 0:960].astype(np.float32)
    base = np.stack([.25 + .3 * x / 960, .3 + .2 * y / 540, .35 + .1 * np.sin(x / 40)], 2)
    for i in range(60):
        a, b = g.integers(0, 900), g.integers(0, 500)
        base[b:b + g.integers(8, 60), a:a + g.integers(8, 60)] *= g.uniform(.5, 1.4)
    base = np.clip(cv2.GaussianBlur(base, (0, 0), .8), 0, 1)
    noise = lambda im, s=.008: np.clip(im + g.normal(0, s, im.shape).astype(np.float32), 0, 1)
    r = difference(noise(base), noise(base))
    ok(r['what'] == 'nothing', 'other noise only: nothing changed')
    b = base.copy()
    b[300:340, 700:760] = (.2, .3, .7)
    r = difference(noise(base), noise(b))
    p = r['places'][0] if r.get('places') else (0,) * 5
    ok(r['what'] == 'places' and len(r['places']) == 1 and abs(p[0] - 700 / 960) < .02 and abs(p[1] - 300 / 540) < .03
        and abs(p[2] - 60 / 960) < .03, 'one new box: found where it is (%.2f %.2f, %.2f wide)' % p[:3])
    b = base.copy()
    b[100:107, 100:107] = .95
    r = difference(noise(base), noise(b))
    ok(r['what'] == 'places' and len(r['places']) == 1, 'a thing of 7 pixels in 960')
    b = base.copy()
    b[:, 500:] = b[:, 500:] * (.75, .9, 1.1) + .06
    b[60:400, 40:300] *= .55
    r = difference(noise(base), noise(b))
    ok(r['what'] == 'places' and .55 < r['share'] < .72,
        'more than half of the picture new: %.0f %% (a large change must not hide itself)' % (100 * r.get('share',
                0)))
    r = difference(noise(base, .03), noise(base, .03))
    ok(r['what'] == 'nothing', 'four times as much noise: still nothing')
    r = difference(noise(base), noise(back(lin(base) * 2 ** .3)))
    ok(r['what'] == 'light' and abs(r['stops'] - .3) < .04, 'a third of a stop brighter: %+.2f' % r.get('stops', 0))
    b = back(lin(base) * 2 ** -.25)
    b[60:120, 60:200] = (.7, .6, .1)
    r = difference(noise(base), noise(b))
    ok(r['what'] == 'places' and abs(r['stops'] + .25) < .04 and len(r['places']) == 1,
        'darker AND one new thing: both told apart (%+.2f, %d place)' % (r.get('stops', 0), len(r.get('places', []))))
    r = difference(noise(base), noise(np.roll(base, (3, -7), (0, 1))))
    ok(r['what'] == 'camera' and abs(r['shift'][0] + 7) < .6 and abs(r['shift'][1] - 3) < .6,
        'camera moved by -7, 3: found %s' % (tuple(round(v, 1) for v in r.get('shift', (0, 0))),))
    with tempfile.TemporaryDirectory() as d:
        w = lambda n, im: (cv2.imencode('.png', (im * 255).astype(np.uint8))[1].tofile(os.path.join(d, n)),
            os.path.join(d, n))[1]
        a = w('a.png', base)
        s = os.path.join(d, 'shot.py')
        open(s, 'w').write('EV = 12')
        keep(d + '/T', 'one', a, [s], ev=12.0)
        open(s, 'w').write('EV = 11')
        w('a.png', back(lin(base) * 2))
        t = keep(d + '/T', 'two', a, [s], ev=11.0)
        ok(open(d + '/T/one/shot.py').read() == 'EV = 12'
            and json.load(open(t + '/take.json'))['values'] == {'ev': 11.0},
            'the first try still has its own script, the second its number')
        try:
            keep(d + '/T', 'one', a)
            ok(False, 'an old name is refused')
        except SystemExit:
            ok(True, 'an old name is refused')
        q = page(d + '/p.html', 'A </script> & title',
            [('Light=day;Camera=low', a), ('Light=night;Camera=low', a), ('Light=night;Camera=high', a)])
        s = open(q, encoding='utf8').read()
        ok(s.count('data:image/jpeg') == 3 and 'http' not in s and '<h1>A &lt;/script&gt; &amp; title</h1>' in s,
            'page: three pictures inside, nothing from outside, title safe')
        try:
            page(d + '/q.html', 'x', [('A=1', a), ('A=1', a)])
            ok(False, 'two alike are refused')
        except SystemExit:
            ok(True, 'two alike are refused')
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    return not bad


if __name__ == '__main__':
    A = sys.argv[1:]
    if not A or A[0] not in ('keep', 'changed', 'page', 'test'):
        sys.exit(__doc__)
    def many(n):  # all words after --n up to the next --option
        if n not in A:
            return []
        i = A.index(n) + 1
        j = next((k for k in range(i, len(A)) if A[k].startswith('--')), len(A))
        return A[i:j]
    free = lambda: A[1:next((k for k in range(1, len(A)) if A[k].startswith('--')), len(A))]
    num = lambda v: int(v) if re.fullmatch(r'-?\d+', v) else float(v) if re.fullmatch(r'-?\d+\.\d+', v) else v
    if A[0] == 'test':
        sys.exit(0 if test() else 1)
    if A[0] == 'changed':
        changed(*A[1:4])
    if A[0] == 'keep':
        f = free()
        keep(f[0], f[1], f[2:], many('--with'), ' '.join(many('--note')),
            **{k: num(v) for k, v in (q.split('=', 1) for q in many('--set'))})
    if A[0] == 'page':
        o = {}
        R = A[1:]
        for n in ('--intro', '--slide'):
            if n in R:
                i = R.index(n)
                o[n[2:]] = R[i + 1]
                del R[i:i + 2]
        page(R[0], R[1], list(zip(R[2::2], R[3::2])), **o)
