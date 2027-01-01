// Is the light of wander.js the light of a real sky, a real sun and a real ground? Measured against formulas.
//
//   python kit.py test test_wander          about 40 s, drawn by the processor; must end with ALL RIGHT
//
// A white matt surface under an open sky of brightness 0.5 must show 0.5, one that looks down the 0.2 of the ground, an upright
// one the mean of both. The floor beside a long wall must get (1 + cos(atan(height / distance))) / 2 of the sky. The edge of a
// shadow must be as wide as the disc of the sun makes it: ten times wider when the slab hangs ten times higher.

// kit: runs=node needs=node-modules

import { execFileSync } from 'node:child_process';
import { copyFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { python, temp } from '../../../lib/moviekit.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)),
  tools = path.join(here, '../scripts'),
  d = temp('test_wander'),
  run = (f, ...a) => execFileSync(process.execPath, [path.join(tools, f), ...a], { encoding: 'utf8' });
copyFileSync(path.join(here, 'soft_light.js'), path.join(d, 'soft_light.js'));
run('build.mjs', path.join(d, 'soft_light.js'));
const view = (name, looks, set) => {
  const html = path.join(d, name + '.html');
  writeFileSync(
    html,
    `<!doctype html><body style="margin:0"><script>Object.assign(window,${JSON.stringify(set)})</script><canvas></canvas><script src="soft_light.bundle.js"></script>`,
  );
  const said = run('frames.mjs', html, path.join(d, name), '--from', '1', '--to', '1', '--looks', String(looks), '--size', '1200x120');
  if (/ERROR/.test(said)) console.log(said);
};
const sky = { sky: 0.5, ground: 0.2 };
view('floor', 64, { VIEW: 'floor', LIGHT: sky });
view('under', 64, { VIEW: 'under', LIGHT: sky });
view('upright', 64, { VIEW: 'upright', LIGHT: sky });
view('wall', 256, { VIEW: 'wall', LIGHT: { sky: 1, half: 8 } });
view('edge_high', 128, { VIEW: 'edge', HIGH: 2, LIGHT: { sun: Math.PI * Math.SQRT2, disc: 2 } });
view('edge_low', 128, { VIEW: 'edge', HIGH: 0.2, LIGHT: { sun: Math.PI * Math.SQRT2, disc: 2, half: 1 } });
const measure = `
import cv2, numpy as np, sys
d = sys.argv[1]
def light(n):
    x = cv2.imread('%s/%s/0001.png' % (d, n))[..., 1].astype(float) / 255
    return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
def say(name, got, want, off):
    print('TEST %s %s: %.4g, should be %.4g' % ('ok ' if abs(got - want) < off else 'BAD', name, got, want))
say('floor under the open sky', light('floor').mean(), .5, .01)
say('a plate that looks down', light('under').mean(), .2, .005)
say('an upright wall', light('upright').mean(), .35, .008)
w = light('wall')
for m in (.2, 1, 2):
    i = int(m / 4 * 1200)
    say('floor %g m beside a wall of 1 m' % m, w[30:90, i - 4:i + 5].mean(), (1 + np.cos(np.arctan(1 / m))) / 2, .015)
for n, h in (('edge_high', 2), ('edge_low', .2)):
    e = light(n)[30:90].mean(0)
    e = e / e.max()
    a, b = np.argmax(e > .1), np.argmax(e > .9)
    say('edge of a shadow %g m above the floor, mm from 10 to 90 %%' % h, abs(b - a) * .1 * h / 1200 * 1000, .687 * 2 * h * np.radians(2) * 1000, .06 * .687 * 2 * h * np.radians(2) * 1000)
`;
writeFileSync(path.join(d, 'measure.py'), measure);
const r = execFileSync(python('base'), [path.join(d, 'measure.py'), d], { encoding: 'utf8' }).trim(),
  good = !r.includes('BAD') && (r.match(/TEST ok/g) || []).length === 8;
console.log(r);
if (good) rmSync(d, { recursive: true, force: true });
console.log(good ? 'ALL RIGHT' : 'WRONG: see ' + d);
process.exit(good ? 0 : 1);
