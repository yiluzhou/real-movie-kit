"""Reads the pictures of a film one by one, from a folder of numbered pictures or from a finished film file.

The common base of one_picture, flicker and film_vs_pictures; useful in every checker of your own.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, pictures
    P = pictures.Pictures("renders/final")          # 00000.png, 0001.jpg, shot_0001.tif ... or "FILM.mp4"
    P.numbers                                       # the picture numbers that are there; a film starts at 0
    P.read(120)                                     # array (height, width, 3), 8 bit, blue green red; None: missing
    P.small(120)                                    # the same 960 pixels wide
    for number, im in P.run(100, 140): ...          # a stretch, read in one go

Small copies are kept in the scratch folder of the store: a second look at the same pictures is quick, and a folder that
is still being rendered can be looked at again and again. Put the picture numbers of films and folders beside each other
with care: most programs call the first picture 1, a film file begins with 0.
"""

# kit: runs=module-python card=no test=test_pictures

import hashlib
import os
import re
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

SMALL = 960
NUMBERED = re.compile(r'^(.*?)(\d{3,})(\.(?:png|jpg|jpeg|tif|tiff))$', re.I)


class Pictures:
    def __init__(self, path, name=None):
        """name: the pattern of the files, "%05d.png", if the folder holds more than one row"""
        self.path, self.film = os.path.abspath(path), os.path.isfile(path)
        self.pattern = None
        if self.film:
            self._film()
        elif os.path.isdir(path):
            self._folder(name)
        else:
            sys.exit('there is no film and no folder ' + path)
        key = self.path + ('|%d|%d' % (os.path.getsize(path), int(os.path.getmtime(path))) if self.film else '')
        self.cache = moviekit.temp('small', hashlib.sha1(key.encode()).hexdigest()[:16])

    def _film(self):
        t = subprocess.run([moviekit.tool('ffmpeg'), '-hide_banner', '-i', self.path], capture_output=True, text=True,
            encoding='utf-8', errors='replace').stderr
        size = re.search(r'Video:.*?, (\d{2,5})x(\d{2,5})', t)
        if not size:
            sys.exit('cannot read ' + self.path)
        h, m, s = re.search(r'Duration: (\d+):(\d+):([\d.]+)', t).groups()
        self.width, self.height = map(int, size.groups())
        self.fps = float(re.search(r'([\d.]+) fps', t)[1])
        self.numbers = list(range(int(round((int(h) * 3600 + int(m) * 60 + float(s)) * self.fps))))

    def _folder(self, name):
        rows = {}
        for q in os.listdir(self.path):
            m = NUMBERED.match(q)
            if m:
                rows.setdefault('%s%%0%dd%s' % (m[1].replace('%', '%%'), len(m[2]), m[3]), []).append(int(m[2]))
        if name:
            rows = {k: v for k, v in rows.items() if k == name}
        if not rows:
            sys.exit('no numbered pictures%s in %s' % (' called ' + name if name else '', self.path))
        self.pattern = max(rows, key=lambda k: len(rows[k]))
        self.numbers, self.fps = sorted(rows[self.pattern]), None
        im = self.read(self.numbers[0])
        self.height, self.width = im.shape[:2]

    def file(self, f):
        return os.path.join(self.path, self.pattern % f)

    def read(self, f):
        if self.film:
            return next((im for _, im in self.run(f, f)), None)
        if not os.path.exists(self.file(f)):
            return None
        im = cv2.imdecode(np.fromfile(self.file(f), np.uint8), cv2.IMREAD_UNCHANGED)
        if im is None:
            return None
        im = im[..., :3] if im.ndim == 3 else np.repeat(im[..., None], 3, 2)
        return (im >> 8).astype(np.uint8) if im.dtype == np.uint16 else im

    def run(self, a, b, width=None):
        """pictures a to b, both included, one after the other: (number, picture); width: made smaller"""
        if not self.film:
            for f in range(a, b + 1):
                im = self.read(f)
                if im is not None:
                    yield f, _shrink(im, width) if width else im
            return
        w = width or self.width
        h = int(round(w * self.height / self.width))
        # ffmpeg gives the first picture at or after a time: aim a little before the wanted one
        p = subprocess.Popen([moviekit.tool('ffmpeg'), '-v', 'error', '-ss', '%.4f' % max((a - .4) / self.fps, 0),
                '-i', self.path, '-frames:v', str(b - a + 1), '-an', '-vf', 'scale=%d:%d:flags=area' % (w, h),
                '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
        for f in range(a, b + 1):
            x = p.stdout.read(w * h * 3)
            if len(x) < w * h * 3:
                break
            yield f, np.frombuffer(x, np.uint8).reshape(h, w, 3)
        p.stdout.close()
        p.wait()

    def _kept(self, f):
        return '%s/%06d.png' % (self.cache, f)

    def prepare(self, a, b):
        """small copies of a whole stretch of a film in one go; of a folder they are made when they are asked for"""
        if self.film and not all(os.path.exists(self._kept(f)) for f in range(a, b + 1)):
            for f, im in self.run(a, b, min(SMALL, self.width)):
                _write(self._kept(f), im)

    def small(self, f):
        q = self._kept(f)
        if self.film:
            if not os.path.exists(q):
                self.prepare(f, f)
        else:
            p = self.file(f)
            if not os.path.exists(p):
                return None
            if not os.path.exists(q) or os.path.getmtime(q) < os.path.getmtime(p):
                im = self.read(f)
                if im is None:
                    return None
                _write(q, _shrink(im, SMALL))
        return cv2.imdecode(np.fromfile(q, np.uint8), cv2.IMREAD_COLOR) if os.path.exists(q) else None


def _shrink(im, width):
    h, w = im.shape[:2]
    return im if w <= width else cv2.resize(im, (width, int(round(h * width / w))), interpolation=cv2.INTER_AREA)


def _write(path, im):
    cv2.imencode('.png', im, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tofile(path)
