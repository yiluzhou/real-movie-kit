"""Makes an ordinary clip out of what a phone hands over (HDR, uneven picture rate, lying on its side), step 0.

    python kit.py run phone CLIP.mov
          says in plain words what is in it, and whether it has to be changed
    python kit.py run phone CLIP.mov OUT.mp4 [--from 2 --to 12] [--fps 30]
          ordinary colours (BT.709), even rate, right way up, sound kept, hardly any loss
    python kit.py run phone --test
          a phone clip with known truth, 15 s

Why: iPhones film in HDR as they leave the shop (HLG, wide colours, 10 bit). Opened without a conversion such a clip is
too dark and pale, 7 to 16 steps of colour off, and different programs open it differently. Phones also change the
picture rate while they film; then the camera path does not fit the seconds any more. Easiest of all: switch HDR off in
the phone (iPhone: Settings, Camera, Record Video, HDR Video).

Processor only; takes about as long as the clip lasts. Needs an ffmpeg with the filter zscale.
Found in video-use (browser-use, MIT); the numbers were measured anew: white paper at 203 nits and a soft roll-off
(mobius) come within 1.4 steps of the truth, the chain given there within 5.9. Measured with a made-up phone file.
"""

# kit: runs=python card=no test=self:--test from=video-use

import sys, os, re, subprocess

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit



def run(*a):
    c = [moviekit.tool("ffmpeg"), '-hide_banner', '-y', '-threads', '4', *map(str, a)]
    return subprocess.run(c, capture_output=True, text=True, encoding='utf-8', errors='replace').stderr


def look(p, seconds=12):
    e = run('-i', p)
    v = next((l for l in e.splitlines() if ' Video:' in l), None)
    if not v:
        raise SystemExit('no picture in %s:\n%s' % (p, e[-300:]))
    w, h = map(int, re.search(r', (\d{2,5})x(\d{2,5})', v).groups())
    t = 'HLG' if 'arib-std-b67' in v else 'PQ' if 'smpte2084' in v else ''
    f = re.search(r'([\d.]+) fps', v)
    d = re.search(r'Duration: (\d+):(\d+):([\d.]+)', e)
    r = re.search(r'rotation of (-?[\d.]+)', e)
    n = run('-copyts', '-t', seconds, '-i', p, '-an', '-vf', 'showinfo', '-fps_mode', 'passthrough', '-f', 'null',
        '-')
    q = sorted(float(z) for z in re.findall(r'pts_time:([\d.]+)', n))
    s = [b - a for a, b in zip(q, q[1:])]
    m = sorted(s)[len(s) // 2] if s else 1
    u = sum(abs(z / m - 1) > .25 for z in s) / max(len(s), 1)
    base = re.search(r'([\d.]+) tbr', v)
    return dict(w=w, h=h, hdr=t, bits=10 if '10le' in v else 8, fps=float(f.group(1)) if f else 0.0,
        seconds=int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0,
        turn=float(r.group(1)) if r else 0.0, uneven=u, base=float(base.group(1)) if base else 0.0,
        sound=' Audio:' in e, dolby='DOVI' in e)


def say(p, i):
    print('%s: %d x %d, %.2f pictures a second, %.1f s, %s sound' % (os.path.basename(p), i['w'], i['h'], i['fps'],
            i['seconds'], 'with' if i['sound'] else 'NO'))
    if i['hdr']:
        print('  HDR (%s%s): has to be turned into ordinary colours' % (i['hdr'],
                ', Dolby Vision' if i['dolby'] else ''))
    if i['uneven'] > .005:
        print(
            '  the picture rate changes while it films (%.0f %% of the pictures): has to be made even' % (
                100 * i['uneven']))
    if i['turn']:
        print('  turned by %.0f degrees: is set upright' % i['turn'])
    need = bool(i['hdr'] or i['uneven'] > .005 or i['turn'] or i['bits'] > 8)
    print('  -> kit.py run phone CLIP OUT.mp4 first' if need else '  -> ordinary clip, can be used as it is')
    return need


def make(p, out, a=0.0, b=None, fps=None, crf=12):
    # base = the rate the camera wanted to hold; the average of an uneven clip lies below it
    i = look(p)
    fps = fps or min((24, 25, 30, 50, 60),
        key=lambda q: abs(q - (i['base'] if i['fps'] - .5 < i['base'] <= 61 else i['fps'])))
    f = []
    # 23.976, 29.97, 59.94
    if abs(fps - i['fps']) < .1 and i['fps'] != fps:
        fps = '%d000/1001' % round(fps)
    if i['hdr']:
        f.append(
            'zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,'
            'tonemap=tonemap=mobius:param=.8:desat=0,zscale=t=bt709:m=bt709:r=tv')
    f += ['fps=%s' % fps, 'scale=trunc(iw/2)*2:trunc(ih/2)*2', 'format=yuv420p']
    e = run(*(['-ss', a] if a else []), *(['-t', b - a] if b else []), '-i', p, '-vf', ','.join(f), '-c:v', 'libx264',
        '-preset', 'medium', '-crf', crf, '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
        '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', out)
    if not os.path.exists(out) or os.path.getsize(out) < 1000:
        raise SystemExit(e[-600:])
    j = look(out)
    print('made', out)
    say(out, j)
    return i, j


def test():
    import numpy as np, cv2
    d = moviekit.temp('phone_test')
    W, H = 960, 540
    S = [d + n for n in ('/true.mp4', '/phone.mp4', '/out.mp4')]
    bad = 0
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.stack([60 + 150 * x / W, 40 + 170 * y / H, 200 - 140 * x / W], -1)
    q = subprocess.Popen([moviekit.tool("ffmpeg"), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
            '-s', '%dx%d' % (W, H), '-r', '30', '-i', '-', '-vf',
            'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v',
            'libx264', '-crf', '8', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', S[0]],
        stdin=subprocess.PIPE)
    for k in range(60):
        im = base.copy()
        cv2.rectangle(im, (40 + 8 * k, 200), (140 + 8 * k, 320), (235, 235, 235), -1)
        cv2.rectangle(im, (700, 60), (860, 160), (30, 30, 190), -1)
        q.stdin.write(np.clip(im, 0, 255).astype(np.uint8).tobytes())
    q.stdin.close()
    q.wait()
    run('-i', S[0], '-an', '-vf',
        "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,"
        "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt2020:t=arib-std-b67:m=bt2020nc:r=tv:npl=203,"
        "format=yuv420p10le,select='not(eq(mod(n,7),3))'",
        '-fps_mode', 'vfr', '-c:v', 'libx265', '-x265-params',
        'log-level=error:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc', '-crf', '10', S[1])
    i = look(S[1])
    say(S[1], i)
    make(S[1], S[2])
    j = look(S[2])
    def at(f, t):
        c = [moviekit.tool("ffmpeg"), '-v', 'error', '-ss', str(t), '-i', f, '-an', '-frames:v', '1', '-vf',
            'scale=in_color_matrix=bt709:in_range=tv,format=bgr24', '-f', 'rawvideo', '-']
        return np.frombuffer(subprocess.run(c, capture_output=True).stdout, np.uint8).reshape(H, W, 3)
    lab = lambda c: cv2.cvtColor(c.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
    D = [float(np.linalg.norm(lab(at(S[0], t)) - lab(at(S[2], t)), axis=-1).mean()) for t in (.4, 1.2)]
    N = float(np.linalg.norm(lab(at(S[0], .4)) - lab(at(S[1], .4)), axis=-1).mean())
    for n, ok, v in (('it sees HDR', i['hdr'] == 'HLG', i['hdr']),
        ('it sees the uneven rate', i['uneven'] > .02, round(i['uneven'], 3)),
        ('result has an even rate', j['uneven'] < .005 and abs(j['fps'] - 30) < .1, (j['fps'], j['uneven'])),
        ('result is ordinary', not j['hdr'] and j['bits'] == 8, (j['hdr'], j['bits'])),
        ('colours like the truth (below 3)', max(D) < 3, [round(v, 1) for v in D]),
        ('without the conversion it would be worse', N > max(D) + 1, round(N, 1)),
        ('an ordinary clip is left alone', not say(S[0], look(S[0])), '')):
        print('%-44s %s %s' % (n, 'ok' if ok else 'WRONG', v))
        bad += not ok
    print('ALL RIGHT' if not bad else '%d WRONG' % bad)
    return bad


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda n, d=None: float(A[A.index(n) + 1]) if n in A else d
    if not A:
        sys.exit(__doc__)
    if A[0] == '--test':
        sys.exit(test())
    if len(A) < 2 or A[1].startswith('--'):
        say(A[0], look(A[0]))
    else:
        make(A[0], A[1], opt('--from', 0.0), opt('--to'), int(opt('--fps')) if '--fps' in A else None)
