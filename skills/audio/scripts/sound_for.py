"""Makes a sound for a silent clip: the program watches the clip and proposes the sound that belongs to it, at roughly
the right moment (MMAudio).

LICENCE FIRST. MMAudio's code is MIT, its trained files CC BY-NC 4.0 (no film that earns money; name "MMAudio, Cheng et
al., CVPR 2025"). It also needs a picture model by Apple (mmaudio-clip) whose licence allows research purposes ONLY. As
we read it, the soundtrack of a film is not research. So show this to the user before anything is fetched, and for a
film take recordings: my_sounds, sonniss, find_sound.

    python kit.py run sound_for CLIP.mp4 OUT_FOLDER --say "a kitchen in the morning, a fridge hums, a door creaks"
        --not "..."        what it must not make; "speech, voices, music, singing" is set already
        --tries 4  --from 0  --seconds 8
        --box x,y,w,h      only this piece of the picture (shares from the top left): point it to the thing that makes
                           the sound; the small eye for timing sees only the square in the middle anyway
        --long             a clip longer than 10 s: pieces of 8 s that overlap by 2 s and flow into each other
        --blind            uses only the words and the movement, when it "hears" things that are not there
        --cpu THREADS      without the graphics card (12 GB of main memory; minutes instead of seconds for a try)
        --check 1.2,3.4    seconds at which something hits or lands in the picture: says how far the sound is from them
        --at 1.2,3.4       the same seconds, but it also CURES: every step, knock or click that it made is cut out and
                           laid on these moments (try_1_moved.wav). Seconds of steps: moves.walk(...)["steps"]

Result: try_1.wav ... (44.1 kHz, one channel), page.jpg (the pictures above the sound of every try), notes.json.
Somebody has to LISTEN to every try: listen_page OUT.html --files. Take the best one, or single pieces.

Measured on an RTX 3090: 60 to 100 s to start, 10 to 17 s a try, 6.3 GB on the card. The kind of sound is right, the
moment only roughly: a walking man got 9 of 10 steps, a quarter of a second late; a drawn bouncing ball was hardly
better than chance. With --at the single sounds lie within 20 ms. Good for steps, doors, water, wind, machines, animals.
Not for speech, music, stereo or a sound everybody knows exactly.
"""

# kit: runs=torch needs=mmaudio,mmaudio-weights,mmaudio-clip card=optional test=test_sound_for from=mmaudio

import sys, os, json, time, argparse, functools, builtins

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# nothing from the net while it works
os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ.setdefault('TORCH_HOME', moviekit.STORE + '/temp/torch')
os.environ.setdefault('HF_HOME', moviekit.STORE + '/temp/huggingface')
import numpy as np, cv2
print = functools.partial(builtins.print, flush=True)
SR = 44100


def frames(clip, a, sec, box=None):
    """the two sets of pictures the program wants: 8 a second as a square of 384 (whole picture, squeezed), 25 a
    second as a square of 224 (middle of the picture)"""
    c = cv2.VideoCapture(clip)
    fps = c.get(cv2.CAP_PROP_FPS) or 24
    n = int(c.get(cv2.CAP_PROP_FRAME_COUNT))
    sec = min(sec, n / fps - a)
    want = [(8.0, 384, []), (25.0, 224, [])]
    c.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(a * fps) - 1))
    k = max(0, int(a * fps) - 1)
    last = None
    while True:
        ok, im = c.read()
        if ok:
            last = im
        t = k / fps - a
        k += 1
        if last is None:
            raise SystemExit('cannot read ' + clip)
        if t < -.5 / fps and ok:
            continue
        im = last
        if box:
            h, w = im.shape[:2]
            x, y, bw, bh = box
            im = im[int(y * h):int((y + bh) * h), int(x * w):int((x + bw) * w)]
        for f, s, L in want:
            while len(L) < int(sec * f) and len(L) / f <= t + .5 / fps:
                if s == 384:
                    q = cv2.resize(im, (s, s), interpolation=cv2.INTER_AREA)
                else:
                    h, w = im.shape[:2]
                    m = min(h, w)
                    q = cv2.resize(im[(h - m) // 2:(h + m) // 2, (w - m) // 2:(w + m) // 2], (s, s),
                        interpolation=cv2.INTER_AREA)
                L.append(q[..., ::-1])
        if all(len(L) >= int(sec * f) for f, _, L in want):
            break
        if not ok and t > sec + 1:
            break
    return np.stack(want[0][2]), np.stack(want[1][2]), sec


class Ear:
    def __init__(s, steps=25, model='large_44k_v2', cpu=False):
        import torch
        sys.path.insert(0, moviekit.store('mmaudio'))
        W, clip = moviekit.store('mmaudio-weights'), moviekit.store('mmaudio-clip')
        s.on = 'cpu' if cpu else 'cuda'
        typ = torch.float32 if cpu else torch.bfloat16
        import torch, open_clip
        s.t = torch
        torch.backends.cuda.matmul.allow_tf32 = True
        import mmaudio.model.utils.features_utils as F, mmaudio.ext.autoencoder.autoencoder as AE
        from mmaudio.model.flow_matching import FlowMatching
        from mmaudio.model.networks import get_my_mmaudio
        from mmaudio.model.sequence_config import CONFIG_44K
        F.create_model_from_pretrained = lambda name, return_transform=False: open_clip.create_model_from_pretrained(
            'local-dir:' + clip, return_transform=return_transform)
        big = AE.BigVGANv2.from_pretrained
        AE.BigVGANv2.from_pretrained = lambda name, **k: big(W + '/bigvgan', **k)
        s.net = get_my_mmaudio(model).to(s.on, typ).eval()
        s.net.load_weights(torch.load(W + '/weights/mmaudio_%s.pth' % model, map_location=s.on, weights_only=True))
        s.fm = FlowMatching(min_sigma=0, inference_mode='euler', num_steps=steps)
        s.cfg = CONFIG_44K
        s.f = F.FeaturesUtils(tod_vae_ckpt=W + '/ext_weights/v1-44.pth',
            synchformer_ckpt=W + '/ext_weights/synchformer_state_dict.pth', enable_conditions=True, mode='44k',
            bigvgan_vocoder_ckpt=None, need_vae_encoder=False).to(s.on, typ).eval()

    def hear(s, clip, a, sec, say, no, seed, box=None, blind=False, cfg=4.5):
        from mmaudio.eval_utils import generate
        t = s.t
        A, B, sec = frames(clip, a, sec, box)
        s.cfg.duration = sec
        s.net.update_seq_lengths(s.cfg.latent_seq_len, s.cfg.clip_seq_len, s.cfg.sync_seq_len)
        c = t.from_numpy(A.copy()).permute(0, 3, 1, 2).float()[None] / 255
        y = (t.from_numpy(B.copy()).permute(0, 3, 1, 2).float()[None] / 255 - .5) / .5
        r = t.Generator(device=s.on)
        r.manual_seed(seed)
        with t.inference_mode():
            w = generate(None if blind else c, y, [say], negative_text=[no], feature_utils=s.f, net=s.net, fm=s.fm,
                rng=r, cfg_strength=cfg)
        w = w.float().cpu().numpy()[0].reshape(-1)
        return w[:int(sec * SR)]


def loud(w):
    """middle loudness in dB below full scale"""
    return 20 * np.log10(max(1e-9, float(np.sqrt(np.mean(w ** 2)))))


def onsets(w, most=12):
    """moments at which something starts suddenly: (second, strength in dB above the moment before)"""
    n = SR // 100
    e = np.array([np.sqrt(np.mean(w[i:i + n] ** 2)) + 1e-6 for i in range(0, len(w) - n, n)])
    d = 20 * np.log10(e)
    base = np.array([np.median(d[max(0, i - 25):i]) if i > 3 else d[i] for i in range(len(d))])
    r = d - base
    out = []
    for i in np.argsort(-r):
        if r[i] < 8 or len(out) >= most:
            break
        if all(abs(i - j) > 12 for j, _ in out):
            out.append((int(i), float(r[i])))
    return sorted((i / 100, v) for i, v in out)


def bumps(w, least=5.0, apart=.28):
    """single sounds, soft ones too (a scuffing shoe has no hard beginning): (begin, end) in samples"""
    from scipy.signal import butter, sosfiltfilt, find_peaks
    from scipy.ndimage import median_filter, uniform_filter1d
    h = SR // 200
    q = sosfiltfilt(butter(2, (250, 7000), 'bandpass', fs=SR, output='sos'), w)
    e = np.array([np.mean(q[i:i + h] ** 2) for i in range(0, len(q) - h + 1, h)])
    d = 10 * np.log10(uniform_filter1d(e, 7) + 1e-12)
    base = median_filter(d, 241, mode='nearest')
    r = d - base
    P, _ = find_peaks(r, height=least, prominence=least, distance=int(apart * 200))
    out = []
    for k in P:
        a = b = int(k)
        while a > 0 and r[a - 1] > max(1.5, .25 * r[k]) and k - a < 36:
            a -= 1
        while b < len(r) - 1 and r[b + 1] > max(1.5, .2 * r[k]) and b - k < 60:
            b += 1
        out.append((a * h, (b + 1) * h, float(r[k])))
    return out


def move_hits(w, want, seed=0):
    """takes the sudden sounds out of w and lays them on the moments `want` (seconds); what lies under them (birds,
    wind) goes on without a hole. Never the same one twice in a row"""
    n = len(w)
    f = int(.012 * SR)
    pre = int(.012 * SR)
    g = np.random.default_rng(seed)
    B = bumps(w)
    if not B:
        return w.copy(), 0
    seg = [(max(0, a - pre), min(n, b + pre)) for a, b, _ in B]
    seg = [(a, min(b, seg[i + 1][0]) if i + 1 < len(seg) else b) for i, (a, b) in enumerate(seg)]
    free = np.ones(n, bool)
    for a, b in seg:
        free[a:b] = False
    runs = []
    k = 0
    while k < n:
        if free[k]:
            e = k
            while e < n and free[e]:
                e += 1
            if e - k > .12 * SR:
                runs.append((k, e))
            k = e
        else:
            k += 1
    bed = w.copy()
    if runs:  # the holes are filled with quiet pieces of the same sound, faded at both ends
        for a, b in seg:
            l = b - a
            q = np.zeros(l + 2 * f)
            o = 0
            while o < len(q):
                r0, r1 = runs[g.integers(len(runs))]
                h = min(f, o)
                m = min(r1 - r0, len(q) - o + h)
                st = r0 + int(g.integers(max(1, r1 - r0 - m + 1)))
                z = w[st:st + m].copy()
                if h:
                    e = np.linspace(0, 1, h)
                    z[:h] = z[:h] * np.sqrt(e) + q[o - h:o] * np.sqrt(1 - e)
                q[o - h:o - h + m] = z
                o += m - h
            a0, b0 = max(0, a - f), min(n, b + f)
            q = q[:b0 - a0]
            e = np.ones(b0 - a0)
            e[:a - a0] = np.linspace(0, 1, a - a0, endpoint=False) if a > a0 else 1
            e[len(e) - (b0 - b):] = np.linspace(1, 0, b0 - b) if b0 > b else 1
            bed[a0:b0] = bed[a0:b0] * (1 - e) + q * e
    hits, lead = [], []
    # lead: from the cut to where the ear hears it begin
    for a, b in seg:
        h = w[a:b].copy()
        l = min(int(.10 * SR), len(h) // 2)
        h[:pre // 2] *= np.linspace(0, 1, pre // 2)
        h[len(h) - l:] *= np.linspace(1, 0, l) ** 2
        v = np.sqrt(np.convolve(h ** 2, np.ones(110) / 110, 'same'))
        hits.append(h)
        lead.append(int(np.argmax(v > .35 * v.max())))
    lv = np.array([np.sqrt(np.mean(h ** 2)) + 1e-9 for h in hits])
    good = [i for i in range(len(hits)) if lv[i] > .3 * np.median(lv)]
    out = bed
    last = -1
    for t in want:
        c = [i for i in good if i != last] or good
        i = c[int(g.integers(len(c)))]
        last = i
        h = hits[i] * (np.median(lv) / lv[i]) ** .6 * g.uniform(.85, 1.1)
        o = int(t * SR) - lead[i]
        a, b = max(0, o), min(n, o + len(h))
        if b > a:
            out[a:b] += h[a - o:b - o]
    return np.clip(out, -.98, .98), len(good)


def page(clip, a, sec, W, names, out, marks=()):
    c = cv2.VideoCapture(clip)
    fps = c.get(cv2.CAP_PROP_FPS) or 24
    w = 1600
    n = 10
    T = []
    for i in range(n):
        c.set(cv2.CAP_PROP_POS_FRAMES, int((a + (i + .5) * sec / n) * fps))
        ok, im = c.read()
        im = im if ok else np.zeros((90, 160, 3), np.uint8)
        T.append(cv2.resize(im, (w // n, round(w // n * im.shape[0] / im.shape[1])), interpolation=cv2.INTER_AREA))
    R = [np.hstack(T)]
    for s, nm in zip(W, names):
        p = np.full((110, w, 3), 24, np.uint8)
        q = max(1, len(s) // w)
        e = np.abs(s[:q * w]).reshape(-1, q).max(1) / max(1e-6, np.abs(s).max())
        for x, v in enumerate(e):
            cv2.line(p, (x, int(55 - 50 * v)), (x, int(55 + 50 * v)), (230, 190, 90), 1)
        for m in marks:
            x = int((m - a) / sec * w)
            cv2.line(p, (x, 0), (x, 110), (80, 80, 255), 1)
        cv2.putText(p, nm, (8, 18), 0, .5, (255, 255, 255), 1, cv2.LINE_AA)
        R.append(p)
    cv2.imencode('.jpg', np.vstack(R))[1].tofile(out)


def main():
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument('clip')
    P.add_argument('out')
    P.add_argument('--say', default='')
    P.add_argument('--not', dest='no', default='speech, voices, music, singing')
    P.add_argument('--tries', type=int, default=4)
    P.add_argument('--from', dest='a', type=float, default=0)
    P.add_argument('--seconds', type=float, default=8)
    P.add_argument('--box')
    P.add_argument('--long', action='store_true')
    P.add_argument('--blind', action='store_true')
    P.add_argument('--check')
    P.add_argument('--at')
    P.add_argument('--seed', type=int, default=1)
    P.add_argument('--steps', type=int, default=25)
    P.add_argument('--strength', type=float, default=4.5)
    P.add_argument('--cpu', type=int, default=0)
    A = P.parse_args()
    if A.cpu:
        import torch
        torch.set_num_threads(A.cpu)
    import soundfile as sf
    os.makedirs(A.out, exist_ok=True)
    box = [float(v) for v in A.box.split(',')] if A.box else None
    marks = [float(v) for v in (A.at or A.check).split(',')] if A.at or A.check else []
    t0 = time.time()
    E = Ear(A.steps, cpu=bool(A.cpu))
    card = lambda: E.t.cuda.max_memory_allocated() / 1e9 if E.on == 'cuda' else 0.
    print('ready after %.0f s, %.1f GB on the card' % (time.time() - t0, card()))
    W, notes = [], []
    c = cv2.VideoCapture(A.clip)
    whole = c.get(cv2.CAP_PROP_FRAME_COUNT) / (c.get(cv2.CAP_PROP_FPS) or 24) - A.a
    sec = whole if A.long else min(A.seconds, whole)
    for k in range(A.tries):
        t0 = time.time()
        if sec <= 10.01:
            w = E.hear(A.clip, A.a, sec, A.say, A.no, A.seed + k, box, A.blind, A.strength)
        else:  # pieces that overlap, the level of each fitted to the one before
            n = int(np.ceil((sec - 2) / 6))
            w = np.zeros(int(sec * SR))
            old = None
            for i in range(n):
                b = min(6.0 * i, sec - 8)
                q = E.hear(A.clip, A.a + b, 8, A.say, A.no, A.seed + k, box, A.blind, A.strength)
                o = int(b * SR)
                z = min(len(q), len(w) - o)
                q = q[:z]
                if i:
                    m = int(old_end - o)
                    g = np.sqrt((np.mean(w[o:o + m] ** 2) + 1e-9) / (np.mean(q[:m] ** 2) + 1e-9))
                    q = q * np.clip(g, .5, 2)
                    f = np.sin(np.linspace(0, np.pi / 2, m)) ** 2
                    w[o:o + m] = w[o:o + m] * np.sqrt(1 - f) + q[:m] * np.sqrt(f)
                    w[o + m:o + z] = q[m:]
                else:
                    w[:z] = q
                old_end = o + z
        on = onsets(w)
        far = [min((abs(m - A.a - s) for s, _ in on), default=9.9) for m in marks]
        f = '%s/try_%d.wav' % (A.out, k + 1)
        sf.write(f, w, SR)
        W.append(w)
        notes.append(dict(file=f, seed=A.seed + k, db=round(loud(w), 1), peak=round(float(np.abs(w).max()), 3),
                starts=[(round(s, 2), round(v)) for s, v in on], away=[round(v, 2) for v in far]))
        print('try %d: %.1f s of sound in %.1f s, %.0f dB, sudden sounds at %s%s' % (k + 1, len(w) / SR,
                time.time() - t0, loud(w), ', '.join('%.2f' % s for s, _ in on) or 'none',
                '; away from your moments: ' + ', '.join('%.2f s' % v for v in far) if marks else ''))
        if A.at:
            m, k2 = move_hits(w, [q - A.a for q in marks if 0 <= q - A.a < len(w) / SR], A.seed + k)
            sf.write(f.replace('.wav', '_moved.wav'), m, SR)
            print('   its %d single sounds laid on your %d moments -> %s' % (k2, len(marks),
                    f.replace('.wav', '_moved.wav')))
    json.dump(dict(clip=A.clip, say=A.say, no=A.no, start=A.a, seconds=sec, tries=notes),
        open(A.out + '/notes.json', 'w'), indent=1)
    page(A.clip, A.a, sec, W, ['try %d  %s dB' % (i + 1, n['db']) for i, n in enumerate(notes)], A.out + '/page.jpg',
        marks)
    print('most memory on the card %.1f GB -> %s' % (card(), A.out))


if __name__ == '__main__':
    main()
