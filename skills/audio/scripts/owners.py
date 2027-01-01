"""Checks that every sound has an owner and an end: finds what the ear calls "there is always something grinding".

It names a sound that runs on after its action, one that nobody ordered, one that is buried under the music, and a track
that is shifted as a whole. Needs the plan, the track of the effects alone and the finished mix, all from the same
timeline.

    python kit.py run owners PLAN.json EFFECTS.wav [MIX.wav] [--ring 0.35]
        PLAN.json: [{"t": 12.30, "until": 12.42, "what": "claw on wood", "why": "paw lands, shot 4a"}, ...] in seconds
        of the film; "hit": second of the hard part, if later than t. --ring: so long an echo may ring on
    python kit.py run owners --test                four planted faults are found, a clean film passes; 5 s

In a mix the plan writes itself (mixlib.put does it already):

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, owners
    owners.note(t, seconds, "claw on wood", "paw lands")     # in the function that lays a sound into the track; without
                                                             # words it takes the line of code that called that function
    owners.save("plan.json")

Rules behind it: every sound longer than 5 s gets a written end, the end of its action; only the echo of a hit may ring
on. The bed of a room (birds, clock, hum) is no effect: leave it out of EFFECTS.wav, or give it one entry from beginning
to end. Whether the seconds fit the picture is the matter of sync.
"""

# kit: runs=python card=no test=self:--test from=video-shotcraft,hyperframes

import sys, os, json, linecache
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# one value every 10 ms
PLAN = []
H = .010


def note(t, seconds, what=None, why='', hit=None):
    """a sound of so many seconds begins at t; hit: the second of its hard part, if that comes later"""
    if what is None:
        f = sys._getframe(2)
        what = '%s, line %d: %s' % (os.path.basename(f.f_code.co_filename), f.f_lineno,
            linecache.getline(f.f_code.co_filename, f.f_lineno).strip()[:70])
    PLAN.append(dict(t=round(float(t), 4), until=round(float(t + seconds), 4), what=str(what), why=str(why)))
    if hit is not None:
        PLAN[-1]['hit'] = round(float(hit), 4)


def save(path):
    json.dump(sorted(PLAN, key=lambda q: q['t']), open(path, 'w', encoding='utf-8'), indent=0, ensure_ascii=False)
    return len(PLAN)


def load(path):
    import soundfile as sf
    x, r = sf.read(path, always_2d=True)
    return x.astype(np.float64), r


def bands(x, r):
    """level in dB every 10 ms: whole, and in four bands"""
    from scipy import signal as S
    h = int(r * H)
    n = len(x) // h
    f = lambda y: 10 * np.log10((y[:n * h] ** 2).sum(1).reshape(n, h).mean(1) + 1e-12)
    out = [f(x)]
    for lo, hi in ((60, 250), (250, 1000), (1000, 4000), (4000, min(12000, r / 2 * .95))):
        out.append(f(S.sosfilt(S.butter(3, (lo, hi), 'band', fs=r, output='sos'), x, axis=0)))
    return np.array(out)


def check(plan, fx, r, mix=None, ring=.35):
    """rows: (kind, second, text)"""
    E = bands(fx, r)
    n = E.shape[1]
    rows = []
    top = np.percentile(E[0], 99.5)
    quiet = max(-66.0, top - 46)
    own = np.zeros(n, bool)
    for q in plan:
        a, b = q['t'], q['until']
        if b - a > 60 and not q.get('why'):
            rows.append(('no end', a,
                    '"%s" is ordered for %.0f s without a reason: what ends it?' % (q['what'], b - a)))
        own[max(0, int((a - .05) / H)):int((b + ring) / H) + 1] = True
    loud = (E[0] > quiet) & ~own
    k = np.flatnonzero(np.diff(np.r_[0, loud.astype(int), 0]))
    runs = [[a, b] for a, b in zip(k[::2], k[1::2])]
    join = []
    for a, b in runs:
        if join and a - join[-1][1] < 12:
            join[-1][1] = b
        else:
            join.append([a, b])
    face, prev = None, None
    for a, b in join:
        if (b - a) * H < .08:
            continue
        now = np.median(E[1:, a:b], axis=1)
        # the same sound, only covered by another one in between
        if prev is not None and np.abs(now - face).max() < 5 and rows and rows[-1][0] == 'runs on':
            rows[-1] = (*rows[-1][:2],
                rows[-1][2].split(' and is still')[0] + ' and is still heard until %.2f s' % (b * H))
            continue
        face, prev = now, b
        before = [q for q in plan if q['until'] <= a * H + .02]
        last = max(before, key=lambda q: q['until']) if before else None
        on = last and a * H - (last['until'] + ring) < .06
        rows.append(('runs on', a * H,
                '"%s" should have ended at %.2f s and is still heard until %.2f s' % (last['what'], last['until'],
                    b * H)) if on else ('nobody ordered it', a * H,
                'a sound from %.2f to %.2f s (%.0f dB) that is not in the plan' % (a * H, b * H, E[0][a:b].max())))
    late = []
    for q in plan:  # the hard part: the steepest rise near the ordered moment
        want = q.get('hit', q['t'])
        i = int(want / H)
        a, b = max(2, i - 15), min(n - 2, i + 25)
        if b - a < 10:
            continue
        w = E[1:, a - 2:b + 2]
        d = (w[:, 4:] - w[:, :-4]).max(0)
        j = int(d.argmax())
        if d[j] > 9 and E[0][min(n - 1, a + j + 3)] > quiet:
            late.append((a + j + 2) * H - want)
    if len(late) >= 6:
        m = float(np.median(late))
        s = float(np.median(np.abs(np.array(late) - m)))
        if abs(m) > .025 and s < .012:
            rows.append(('all shifted', 0,
                    'all sounds come %.0f ms too %s, by the same amount (%d of them): correct the one number of the '
                    'track, not the list' % (
                        abs(1000 * m), 'late' if m > 0 else 'early', len(late))))
    if mix is not None:
        rest = mix[:len(fx)] - fx[:len(mix)]
        Q = bands(rest, r)
        M = min(n, Q.shape[1])
        for q in plan:
            a, b = max(0, int(q['t'] / H)), min(M, int(min(q['until'], q['t'] + .6) / H) + 2)
            if b - a < 2:
                continue
            over = (E[1:, a:b] - Q[1:, a:b]).max()
            level = E[0][a:b].max()
            if level < -70:
                rows.append(('silent', q['t'], '"%s" is in the plan but not in the track' % q['what']))
            elif over < -5:
                rows.append(('buried', q['t'],
                        '"%s" cannot be heard: %.0f dB below the rest, even in its best band' % (q['what'], -over)))
    return sorted(rows, key=lambda q: q[1])


def test():
    r = 48000
    T = 24
    g = np.random.default_rng(3)
    bad = []
    hit = lambda: g.normal(size=int(.12 * r)) * np.exp(-np.arange(int(.12 * r)) / r / .02) * .3
    def film(fault):
        fx = np.zeros((T * r, 2))
        plan = []
        lay = lambda t, x: fx.__setitem__(slice(int(t * r), int(t * r) + len(x)),
            fx[int(t * r):int(t * r) + len(x)] + x[:, None])
        shift = .040 if fault == 'all shifted' else 0
        for k in range(12):
            t = 1 + 1.6 * k + .03 * g.random()
            lay(t + shift, hit())
            plan.append(dict(t=t, until=t + .12, what='step %d' % k))
        a = 2.0
        s = np.arange(int((5.0 if fault == 'runs on' else 1.2) * r)) / r
        lay(a + shift, .04 * np.sin(2 * np.pi * 700 * s))
        plan.append(dict(t=a, until=a + 1.2, what='glide'))
        if fault == 'nobody ordered it':
            lay(21.6, .1 * g.normal(size=int(.5 * r)))
        music = .02 * g.normal(size=(T * r, 2))
        music[:, 0] = np.convolve(music[:, 0], np.ones(8) / 3, 'same')
        if fault == 'buried':
            fx[int(9.8 * r):int(9.8 * r) + 4800] += .0010 * g.normal(size=(4800, 1))
            plan.append(dict(t=9.8, until=9.9, what='whisper'))
        return plan, fx, fx + music
    for f in ('', 'runs on', 'nobody ordered it', 'buried', 'all shifted'):
        p, x, m = film(f)
        rows = check(p, x, r, m)
        kinds = {q[0] for q in rows}
        good = (not rows) if not f else f in kinds and len(kinds) == 1
        print('TEST %-4s %s' % ('ok' if good else 'BAD', f or 'a clean film passes'), '|',
            '; '.join(q[2] for q in rows)[:170])
        good or bad.append(f)
    print('ALL RIGHT' if not bad else 'WRONG: ' + ', '.join(bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    if '--test' in sys.argv:
        test()
    A = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith('--') and sys.argv[i - 1] != '--ring']
    if len(A) < 2:
        sys.exit(__doc__)
    P = json.load(open(A[0], encoding='utf-8'))
    fx, r = load(A[1])
    mix = load(A[2])[0] if len(A) > 2 else None
    rows = check(P, fx, r, mix, float(sys.argv[sys.argv.index('--ring') + 1]) if '--ring' in sys.argv else .35)
    for k, t, s in rows:
        print('%-18s %7.2f s  %s' % (k, t, s))
    print('%d sounds in the plan, %d to look at' % (len(P), len(rows)))
