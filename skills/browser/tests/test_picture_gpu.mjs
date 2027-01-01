// Is a film made with WebGPURenderer and node materials as exact in time as one made with WebGLRenderer?
//
//   python kit.py test test_picture_gpu          about 20 s, drawn by the processor; must end with ALL RIGHT
//
// Two plates fly past, one moved by at(), one by the shader's clock: both must have the motion blur of the formula and lie under
// each other. Once through WebGL 2 (frames.mjs), once through WebGPU drawn by the processor (page_look_gpu.mjs).

// kit: runs=node needs=node-modules

import { execFileSync } from 'node:child_process';
import { copyFileSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { python, temp } from '../../../lib/moviekit.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)),
  tools = path.join(here, '../scripts'),
  d = temp('test_picture_gpu'),
  run = (f, ...a) => execFileSync(process.execPath, [path.join(tools, f), ...a], { encoding: 'utf8' });
copyFileSync(path.join(here, 'bars_gpu.js'), path.join(d, 'bars_gpu.js'));
run('build.mjs', path.join(d, 'bars_gpu.js'));
const html = (name, before) => {
  const p = path.join(d, name);
  writeFileSync(
    p,
    `<!doctype html><body style="margin:0"><script>${before}</script><canvas></canvas><script src="bars_gpu.bundle.js"></script>`,
  );
  return p;
};
const film = to =>
  run('frames.mjs', html('gl.html', ''), path.join(d, to), '--from', '20', '--to', '20', '--looks', '16', '--size', '1920x1080');
film('a');
film('b');
const said = run(
  'page_look_gpu.mjs',
  html('gpu.html', "window.FORCE='gpu';window.SIZE=[1920,1080]"),
  path.join(d, 'gpu.png'),
  'window.PICTURE(20, 24, 16, 0.5)',
);
const adapter = (said.match(/adapter (.*)/) || [])[1] || said.trim();
const measure = `
import cv2, numpy as np, sys
d = sys.argv[1]
px = 1920 * 50 / 36 / 3                                                     # pixels a metre at the distance of the plates
for name, file in (('WebGL 2', d + '/a/0020.png'), ('WebGPU', d + '/gpu.png')):
    x = cv2.imread(file)[..., 1].astype(float) / 255
    x = np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
    place = []
    for what, y in (('moved by at()', 540 - .3 * px), ('moved by the shader', 540 + .3 * px)):
        r = x[int(y)]
        foot, top = np.nonzero(r > .02)[0], np.nonzero(r > .97)[0]
        a, b = np.ptp(foot) + 1, np.ptp(top) + 1
        good = abs(a - .225 * px) < 5 and abs(b - .175 * px) < 5
        place.append((r * np.arange(len(r))).sum() / r.sum())
        print('TEST %s %s, plate %s: foot %d px, should be %.0f; top %d px, should be %.0f' % ('ok ' if good else 'BAD', name, what, a, .225 * px, b, .175 * px))
    print('TEST %s %s: both plates at the same place, %.2f px apart' % ('ok ' if abs(place[0] - place[1]) < .6 else 'BAD', name, abs(place[0] - place[1])))
`;
writeFileSync(path.join(d, 'measure.py'), measure);
const r = execFileSync(python('base'), [path.join(d, 'measure.py'), d], { encoding: 'utf8' }).trim(),
  same = readFileSync(path.join(d, 'a', '0020.png')).equals(readFileSync(path.join(d, 'b', '0020.png')));
console.log(r);
console.log(`TEST ${same ? 'ok ' : 'BAD'} the same picture made twice is the same file`);
console.log(`TEST ${/swiftshader/i.test(adapter) ? 'ok ' : 'BAD'} WebGPU was drawn by the processor: ${adapter}`);
const good = !r.includes('BAD') && same && /swiftshader/i.test(adapter);
if (good) rmSync(d, { recursive: true, force: true });
console.log(good ? 'ALL RIGHT' : 'WRONG: see ' + d);
process.exit(good ? 0 : 1);
