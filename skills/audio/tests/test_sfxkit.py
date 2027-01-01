"""Does the table of the SFX Kit say the truth, and does sfxkit lay put every sound where and as loud as it should?

    python kit.py test test_sfxkit                 15 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=python needs=sfx-kit

import os, sys, io, contextlib, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import sfxkit as sfx, numpy as np, soundfile as sf
T0, bad = time.time(), []


def ok(name, good, what=''):
    print(('ok    ' if good else 'WRONG ') + name + '  ' + str(what))
    good or bad.append(name)

T = sfx.table()
D, P, E = [], [], []
for s in T.values():
    x = sfx._read(s)
    D.append(sfx.loudest(x) - s['level']['lufs'])
    P.append(20 * np.log10(np.abs(x).max()))
    E.append(abs(len(x) / sfx.SR - s['duration']))
    assert 0 <= s['sync']['at'] <= s['duration']
D = np.array(D)
ok('320 sounds, all there', len(T) == 320 and max(E) < .02, 'length off by at most %.3f s' % max(E))
ok('loudness as the table says', np.percentile(np.abs(D), 95) < .35,
    'middle %.2f dB, worst %.2f dB' % (np.median(D), np.abs(D).max()))
ok('no spot above -2.9 dB', max(P) < -2.9, round(max(P), 2))

# a made-up voice: speaks from 4 to 6 s and from 9 to 10 s (a buzz with the rhythm of syllables), -16 LUFS
n = int(14 * sfx.SR)
t = np.arange(n) / sfx.SR
v = sum(np.sin(2 * np.pi * 130 * k * t) / k for k in range(1,
        25)) * (.55 + .45 * np.sin(2 * np.pi * 4.3 * t)) * (((t > 4) & (t < 6)) | ((t > 9) & (t < 10)))
v = np.stack([v, v], 1)
on, L = sfx.speech(v)
v *= sfx.db(-16 - L)
on, L = sfx.speech(v)
ok('hears where somebody speaks', abs(on.mean() * 14 - 3 - 4 * .25) < .25 and on[500] and not on[200] and not on[750],
    '%.2f s with a margin of .25 s round it, %.1f LUFS' % (on.mean() * 14, L))


def lay(L, voice=None, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return sfx.lay([dict(line=i, db=0.0, **c) for i, c in enumerate(L, 1)], 14, voice, **k)


def where(bus, name, near, rate=1.0):
    """second at which the sync point of a sound really lies in the bus"""
    s = T[name]
    x = sfx._faster(sfx._read(s), rate).sum(1)
    a = int((near - s['sync']['at'] / rate - .12) * sfx.SR)
    y = bus.sum(1)[max(a, 0):max(a, 0) + len(x) + int(.24 * sfx.SR)]
    m = 1 << int(np.ceil(np.log2(len(x) + len(y))))
    c = np.fft.irfft(np.fft.rfft(y, m) * np.conj(np.fft.rfft(x, m)), m)
    return (max(a, 0) + int(np.argmax(c[:int(.26 * sfx.SR)]))) / sfx.SR + s['sync']['at'] / rate


C = [('pop-small-in', 1.0), ('props-page-turn', 2.5), ('money-coin-drop', 4.8), ('writing-pencil-write', 7.0),
    ('time-clock', 11.0)]
bus, say = lay([dict(t=b, id=a) for a, b in C], late=0.0)
d = [1000 * (where(bus, a, b) - b) for a, b in C]
ok('every sound meets its moment', max(np.abs(d)) < .1, 'off by %.3f ms at most' % max(np.abs(d)))
ok('nothing to complain about', not say, say)
bus, say = lay([dict(t=b, id=a) for a, b in C])
d = [1000 * (where(bus, a, b) - b) for a, b in C]
ok('sound 20 ms after its cause', max(np.abs(np.array(d) - 20)) < .1)

cut = lambda b, a, e: sfx.loudest(b[int(a * sfx.SR):int(e * sfx.SR)])
q = [dict(t=2.0, id='pop-medium-in'), dict(t=5.0, id='pop-medium-in'), dict(t=12.5, id='pop-medium-in')]
b1, _ = lay([q[0], q[2]], v)
b2, _ = lay([q[1]], v)
s = T['pop-medium-in']
free, under = cut(b1, 1.5, 3), cut(b2, 4.5, 6)
ok('middling effect 20 dB under the voice', abs(free - (L - 20 + 20.5 + s['level']['lufs'])) < .4,
    '%.1f LUFS beside a voice of %.1f' % (free, L))
ok('softer while somebody speaks', abs(free - under + s['under_voiceover_db']) < .3,
    '%.1f dB, the kit wants %.1f' % (under - free, s['under_voiceover_db']))
b, say = lay([dict(t=.3, id='riser-2s-soft'), dict(t=5, id='boom-hit-medium')], v)
ok('warns: swelling kinds, over a voice, cut beginning',
    sum('strong wind' in x for x in say) == 2 and any('covers a voice' in x for x in say)
    and any('cut off' in x for x in say), len(say))
ok('no click where the beginning was cut', np.abs(b[:3]).max() < 1e-3)
b, _ = lay([dict(t=1, id='pop-small-in'), dict(t=2, id='pop-small-in'), dict(t=3, id='pop-small-in')])
a = [b[k * sfx.SR - 4800:k * sfx.SR + 14400] for k in (1, 2, 3)]
ok('never the same twice', np.abs(a[0] - a[1]).max() > 1e-4 and np.abs(a[1] - a[2]).max() > 1e-4)
x, t0 = sfx.sound('data-countup-medium', 3.0, long=1.2)
sp = T['data-countup-medium']
r = sp['span_seconds'] / 1.2
ok('fitted to a length',
    abs(len(x) / sfx.SR - sp['duration'] / r) < .002 and abs(t0 + sp['sync']['at'] / r - 3) < 1e-6, 'speed %.3f' % r)
ok('finds by what one hears',
    [sfx.find(w.split(), 1)[0][1]['id'] for w in ('pencil writes', 'page turns', 'coin drops',
            'clock ticking')] == ['writing-pencil-write', 'props-page-turn', 'money-coin-drop', 'time-clock'],
    [sfx.find(w.split(), 1)[0][1]['id'] for w in ('pencil writes', 'page turns', 'coin drops', 'clock ticking')])
ok('hides what swells', all(s['category'] not in sfx.SWELL for _, s in sfx.find(['transition', 'air', 'boom'], 30)))
f = moviekit.temp('test_sfxkit_%d' % os.getpid()) + '/'
with open(f + 'cues.txt', 'w') as h:
    h.write('1.0 pop-small-in\n#49 props-page-turn -3 pan=-.5   // picture 49 at 24 = 2.0 s\n')
c = sfx.cues(f + 'cues.txt', 24)
ok('reads a list', c[1]['t'] == 2.0 and c[1]['db'] == -3 and c[1]['pan'] == -.5)
import sfx_listen, subprocess
sys.argv = ['sfx_listen', f + 'two.mp4', 'pop-small-in', 'time-clock']
with contextlib.redirect_stdout(io.StringIO()):
    sfx_listen.main()
r = subprocess.run([moviekit.tool('ffmpeg'), '-v', 'error', '-i', f + 'two.mp4', '-f', 'f32le', '-ac', '1', '-ar',
        '48000', '-'], capture_output=True)
x = np.frombuffer(r.stdout, np.float32)
ok('the clip for the ears plays both', 3 < len(x) / 48000 < 9 and np.abs(x[24000:48000]).max() > .05,
    '%.1f s' % (len(x) / 48000))
import shutil
shutil.rmtree(f)
print('%s  %.0f s' % ('ALL RIGHT' if not bad else 'WRONG: ' + ', '.join(bad), time.time() - T0))
sys.exit(bool(bad))
