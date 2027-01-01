// Does frames.mjs behave like a real camera? Motion blur, lens opening and repeatability against formulas.
//
//   python kit.py test test_frames          about 20 s, drawn by the processor; must end with ALL RIGHT
//
// A bar of known width flies past at a known speed: its foot must be wider and its top narrower by exactly the way it goes
// while the shutter is open, and its light must add up to the bar that stands still. A dot behind the focus must become a disc
// of the size the lens formula gives. The same picture made twice must be the same file.

// kit: runs=node needs=node-modules

import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { python, temp } from '../../../lib/moviekit.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)),
  tools = path.join(here, '../scripts'),
  d = temp('test_frames'),
  run = (f, ...a) => execFileSync(process.execPath, [path.join(tools, f), ...a], { encoding: 'utf8' });
copyFileSync(path.join(here, 'bar.js'), path.join(d, 'bar.js'));
run('build.mjs', path.join(d, 'bar.js'));
writeFileSync(
  path.join(d, 'bar.html'),
  '<!doctype html><body style="margin:0"><canvas></canvas><script src="bar.bundle.js"></script>',
);
const page = path.join(d, 'bar.html'),
  film = (to, ...more) =>
    run('frames.mjs', page, path.join(d, to), '--from', '20', '--to', '20', '--looks', '32', '--size', '1920x1080', ...more);
console.log(film('a').trim().split('\n').pop());
film('b');
film('c', '--shutter', '0');
const measure = `
import cv2, numpy as np, sys
d = sys.argv[1]
def light(p):
    x = cv2.imread(p)[..., 1].astype(float) / 255
    return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
a, c = light(d + '/a/0020.png'), light(d + '/c/0020.png')
row, still, px = a[390], c[390], 1920 * 50 / 36 / 3                      # pixels a metre at the distance of the bar
wide = lambda r, t: int(np.ptp(np.nonzero(r > t)[0]) + 1)
q = a[600:, 1100:]
y, x = np.nonzero(q > .02)
disc, lens = int(np.ptp(x) + 1), 50 / 1.4 / 1000 * (6 - 3) / 3 / 6 * 1920 * 50 / 36 + .008 * 1920 * 50 / 36 / 6
for name, got, want, off in (('light of the moving bar', row.sum(), .2 * px, 2), ('light of the bar that stands still', still.sum(), .2 * px, 2),
                             ('foot of the blur, pixels', wide(row, .02), (.2 + 1.2 * .5 / 24) * px, 5), ('top of the blur, pixels', wide(row, .97), (.2 - 1.2 * .5 / 24) * px, 5),
                             ('dot behind the focus, pixels', disc, lens, 5)):
    print('TEST %s %s: %.1f, should be %.1f' % ('ok ' if abs(got - want) < off else 'BAD', name, got, want))
`;
writeFileSync(path.join(d, 'measure.py'), measure);
const r = execFileSync(python('base'), [path.join(d, 'measure.py'), d], { encoding: 'utf8' }).trim();
console.log(r);
const sum = f =>
    createHash('sha256')
      .update(readFileSync(path.join(d, f, '0020.png')))
      .digest('hex'),
  same = sum('a') === sum('b');
console.log(`TEST ${same ? 'ok ' : 'BAD'} the same picture made twice is the same file`);
const before = readFileSync(path.join(d, 'a', '0020.png')).length;
writeFileSync(path.join(d, 'a', '0020.png'), 'mine');
film('a', '--go-on');
const kept = readFileSync(path.join(d, 'a', '0020.png'), 'utf8') === 'mine' && before > 1000;
console.log(`TEST ${kept ? 'ok ' : 'BAD'} --go-on leaves finished pictures alone`);
const good = !r.includes('BAD') && same && kept;
if (good) rmSync(d, { recursive: true, force: true });
console.log(good ? 'ALL RIGHT' : 'WRONG: see ' + d);
process.exit(good ? 0 : 1);
