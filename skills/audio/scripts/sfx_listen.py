"""Makes a short clip that plays a dozen sounds of the SFX Kit with their names, for the user's ears.

    python kit.py run sfx_listen OUT.mp4 [name name ...]

Names come from sfxkit find. Without names: fourteen that a film with titles and drawings needs most often. 1280 x 720,
half a megabyte, so it also reaches a phone. Show it before a film is built on these sounds: all of them are calculated,
and not everybody likes that.
"""

# kit: runs=python needs=sfx-kit card=no test=test_sfxkit from=sfx-kit

import sys, os, subprocess, numpy as np, soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import sfxkit as K
from PIL import Image, ImageDraw, ImageFont


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    OUT = sys.argv[1]
    N = sys.argv[2:] or ['pop-small-in', 'pop-large-bubble', 'move-bounce', 'tone-step-1', 'tone-step-3', 'tone-step-5',
        'props-page-turn', 'writing-pencil-write', 'foley-glass-touch', 'money-coin-drop', 'time-clock',
        'shimmer-medium-soft', 'notification-success-chime', 'celebration-applause-small']
    f1, f2 = [ImageFont.truetype(moviekit.font(), q) for q in (54, 30)]
    t, L = .5, []
    for n in N:
        s = K.one(n)
        L.append((t, s))
        t += max(1.5, s['duration'] + .55)
    bus = np.zeros((int((t + .3) * K.SR), 2))
    for a, s in L:
        x, t0 = K.sound(s['id'], a + s['sync']['at'] + .02)
        i = int(t0 * K.SR)
        x = x[:len(bus) - i]
        bus[i:i + len(x)] += x
    bus *= 10 ** (-3 / 20) / np.abs(bus).max()
    w = OUT + '.wav'
    sf.write(w, bus, K.SR, subtype='PCM_16')
    q = subprocess.Popen([moviekit.tool("ffmpeg"), '-y', '-loglevel', 'error', '-f',
            'rawvideo', '-pix_fmt', 'rgb24', '-s', '1280x720', '-r', '24', '-i', '-', '-i', w, '-c:v', 'libx264',
            '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags',
            '+faststart', OUT],
        stdin=subprocess.PIPE)
    last = None
    for k in range(int((t + .3) * 24)):
        i = max([j for j, (a, _) in enumerate(L) if k / 24 >= a - .02], default=-1)
        if i != last:
            im = Image.new('RGB', (1280, 720), (244, 242, 236))
            d = ImageDraw.Draw(im)
            last = i
            if i >= 0:
                s = L[i][1]
                d.text((640, 300), s['name'], font=f1, fill=(30, 34, 40), anchor='mm')
                d.text((640, 380), s['description'], font=f2, fill=(95, 98, 104), anchor='mm')
                d.text((640, 640), '%d of %d' % (i + 1, len(L)), font=f2, fill=(160, 160, 158), anchor='mm')
            b = im.tobytes()
        q.stdin.write(b)
    q.stdin.close()
    q.wait()
    os.remove(w)
    print('%s: %d sounds, %.1f s, %.1f MB' % (OUT, len(L), t + .3, os.path.getsize(OUT) / 1e6))


if __name__ == '__main__':
    main()
