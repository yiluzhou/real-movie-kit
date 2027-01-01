// Are flat films and ordinary pages filmed right? Motion blur of a canvas film against a formula, pages with at(t), film.frame and CSS.
//
//   python kit.py test test_flat          about 15 s, processor only; must end with ALL RIGHT

// kit: runs=node needs=node-modules

import { execFileSync } from 'node:child_process';
import { copyFileSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { python, temp } from '../../../lib/moviekit.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)),
  d = temp('test_flat'),
  film = (page, to, ...more) =>
    execFileSync(process.execPath, [path.join(here, '../scripts/frames.mjs'), path.join(d, page), path.join(d, to), ...more, '--size', '1920x1080'], {
      encoding: 'utf8',
    });
copyFileSync(path.join(here, '../scripts/src/flat.js'), path.join(d, 'flat.js'));
// a white bar, 100 wide, flies with 2400 a second; a small square stands still
writeFileSync(
  path.join(d, 'bar.html'),
  `<!doctype html><body style="margin:0"><canvas></canvas><script type="module">
import { picture2d } from './flat.js';
picture2d({ draw(c, t) { c.fillStyle = '#fff'; c.fillRect(200 + 2400 * t, 300, 100, 200); c.fillRect(900, 900, 50, 50); } });
window.READY = true;</script>`,
);
const square = (x, how) => `<!doctype html><body style="margin:0;background:#000"><div id="a" style="position:absolute;top:100px;left:${x};width:100px;height:100px;background:#fff"></div>${how}`;
writeFileSync(path.join(d, 'at.html'), square('0', '<script>window.at = t => { document.getElementById("a").style.left = 480 * t + "px"; }; window.READY = true;</script>'));
mkdirSync(path.join(d, 'deep'), { recursive: true });
writeFileSync(path.join(d, 'deep', 'film.html'), square('0', '<script type="module">import { way } from "/way.js"; window.film = { ready: new Promise(r => setTimeout(r, 200)), frame(t) { document.getElementById("a").style.left = way * t + "px"; } };</script>'));
writeFileSync(path.join(d, 'way.js'), 'export const way = 480;');
writeFileSync(path.join(d, 'css.html'), square('0', '<style>@keyframes go { to { left: 960px } } #a { animation: go 2s linear both }</style><script>window.READY = true;</script>'));
film('bar.html', 'bar', '--from', '5', '--to', '5', '--looks', '48');
film('bar.html', 'again', '--from', '5', '--to', '5', '--looks', '48');
for (const [page, to, ...more] of [['at.html', 'at'], ['deep/film.html', 'deepfilm', '--root', d], ['css.html', 'css']]) film(page, to, '--from', '13', '--to', '13', ...more);
film('at.html', 'large', '--from', '13', '--to', '13', '--size', '3840x2160');
let refused = false;
try {
  film('at.html', 'no', '--from', '1', '--to', '1', '--size', '1080x1080');
} catch {
  refused = true;
}
writeFileSync(
  path.join(d, 'measure.py'),
  `
import cv2, numpy as np, sys
d = sys.argv[1]
def light(p):
    x = cv2.imread(d + p)[..., 1].astype(float) / 255
    return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def say(name, got, want, off):
    print('TEST %s %s: %.2f, should be %.2f' % ('ok ' if abs(got - want) <= off else 'BAD', name, got, want))
a = light('/bar/0005.png')
row = a[400]
ends = np.nonzero(row > .01)[0]
x0, way = 200 + 2400 * 4 / 24, 2400 * .5 / 24
say('left end of the blur', ends[0], x0, 2)
say('width of the blur', np.ptp(ends) + 1, 100 + way, 3)
say('fully lit width', (row > .98).sum(), 100 - way, 4)
say('light of the whole row, pixels', row.sum(), 100, .5)
say('a thing that stands is untouched', a[900:950, 900:950].mean(), 1, 0)
for name in ('at', 'deepfilm', 'css'):
    x = np.nonzero(light('/%s/0013.png' % name)[150] > .5)[0]
    say('page %s, left side at .5 s' % name, x[0], 240, 1)
x = light('/large/0013.png')
say('the same page in 4K, left side', np.nonzero(x[300] > .5)[0][0], 480, 1)
say('4K: a hard edge, pixels in between', ((x[300] > .05) & (x[300] < .95)).sum(), 0, 1)
`,
);
const r = execFileSync(python('base'), [path.join(d, 'measure.py'), d], { encoding: 'utf8' }).trim();
console.log(r);
const same = readFileSync(path.join(d, 'bar/0005.png')).equals(readFileSync(path.join(d, 'again/0005.png')));
console.log(`TEST ${same ? 'ok ' : 'BAD'} the same picture made twice is the same file`);
console.log(`TEST ${refused ? 'ok ' : 'BAD'} a film of another shape than the page is refused`);
const good = !r.includes('BAD') && same && refused;
if (good) rmSync(d, { recursive: true, force: true });
console.log(good ? 'ALL RIGHT' : 'WRONG: see ' + d);
process.exit(good ? 0 : 1);
