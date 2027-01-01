// Does the page of `splats page` show every spot where it is, in its colour, the near one before the far one?
//
//   python kit.py test test_splat_page          10 s, drawn by the processor; must end with ALL RIGHT
//
// Four balls of known place, size and colour are written as a PLY file and made into a page. An invisible browser looks at
// it from the front and from behind: each ball must lie where a pinhole camera puts it, and the one in front must hide the
// other. Then one key is held down: the camera must have walked forward.

// kit: runs=node needs=node-modules

import { execFileSync } from 'node:child_process';
import { rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { launch, python, serve, temp } from '../../../lib/moviekit.mjs';

const tools = path.join(path.dirname(fileURLToPath(import.meta.url)), '../scripts'),
  d = temp('test_splat_page'),
  W = 1000,
  H = 600;
// place, half width in metres, colour
const balls = [
  { name: 'red', at: [-1, 4, 0], size: 0.12, colour: [0.9, 0.1, 0.1] },
  { name: 'green', at: [0, 3, 0], size: 0.15, colour: [0.1, 0.8, 0.2] },
  { name: 'blue', at: [0, 5, 0], size: 0.3, colour: [0.1, 0.2, 0.9] },
  { name: 'white', at: [1, 4, 0.8], size: 0.12, colour: [0.95, 0.95, 0.95] },
];
const names = ['x', 'y', 'z', 'f_dc_0', 'f_dc_1', 'f_dc_2', 'opacity'];
for (const k of [0, 1, 2]) names.push('scale_' + k);
for (const k of [0, 1, 2, 3]) names.push('rot_' + k);
const rows = balls.map(b => [
  ...b.at,
  ...b.colour.map(c => (c - 0.5) / 0.28209479177387814),
  7,
  ...Array(3).fill(Math.log(b.size)),
  1,
  0,
  0,
  0,
]);
const header =
  `ply\nformat binary_little_endian 1.0\nelement vertex ${balls.length}\n` +
  names.map(n => `property float ${n}\n`).join('') +
  'end_header\n';
const file = path.join(d, 'balls.ply'),
  page = path.join(d, 'balls.html');
writeFileSync(file, Buffer.concat([Buffer.from(header), Buffer.from(new Float32Array(rows.flat()).buffer)]));
execFileSync(python('base'), [
  path.join(tools, 'splats.py'),
  'page',
  file,
  page,
  '--at',
  '0,0,0',
  '--to',
  '0,1,0',
  'Four <balls>',
]);

const b = await launch('soft'),
  p = await b.newPage({ viewport: { width: W, height: H } }),
  errors = [];
p.on('pageerror', e => errors.push(e.message));
await p.goto(await serve(page));
let good = true;
const say = (ok, what, more = '') => {
  good = good && ok;
  console.log(`TEST ${ok ? 'ok ' : 'BAD'} ${what}  ${more}`);
};

/** the colour of the picture at some pixels, after the page has sorted its spots for this look */
async function colours(at, yaw, pixels) {
  await p.evaluate(([a, y]) => window.place.go(a, y, 0), [at, yaw]);
  await p.waitForTimeout(150);
  await p.waitForFunction(() => window.place.state().have > 0 && !window.place.state().busy);
  await p.waitForTimeout(400);
  const png = (await p.screenshot()).toString('base64');
  return p.evaluate(
    async ([data, at]) => {
      const im = await createImageBitmap(await (await fetch('data:image/png;base64,' + data)).blob()),
        c = new OffscreenCanvas(im.width, im.height).getContext('2d');
      c.drawImage(im, 0, 0);
      return at.map(([x, y]) => [...c.getImageData(Math.round(x), Math.round(y), 1, 1).data].slice(0, 3));
    },
    [png, pixels],
  );
}

const f = Math.max(H * 0.72, W * 0.62),
  near = (a, c, off = 12) => a.every((v, i) => Math.abs(v - 255 * c[i]) < off),
  front = balls.map(q => [W / 2 + (f * q.at[0]) / q.at[1], H / 2 - (f * q.at[2]) / q.at[1]]);
const a = await colours([0, 0, 0], Math.PI / 2, [...front, [W / 2, H / 2 - 150]]);
say(near(a[0], balls[0].colour), 'red lies on the left', a[0]);
say(near(a[1], balls[1].colour), 'green hides blue, which stands behind it', a[1]);
say(near(a[3], balls[3].colour), 'white lies above, on the right', a[3]);
say(near(a[4], [27 / 255, 27 / 255, 27 / 255], 6), 'between them nothing is drawn', a[4]);
const c = await colours([0, 8, 0], -Math.PI / 2, [
  [W / 2, H / 2],
  [W / 2 + f / 4, H / 2],
]);
say(near(c[0], balls[2].colour), 'from behind blue hides green', c[0]);
say(near(c[1], balls[0].colour), 'and red lies on the right', c[1]);
await p.evaluate(y => window.place.go([0, 0, 0], y, 0), Math.PI / 2);
await p.keyboard.down('ArrowUp');
await p.waitForTimeout(600);
await p.keyboard.up('ArrowUp');
const walked = (await p.evaluate(() => window.place.state())).at[1];
say(walked > 0.05 && walked < 0.5, 'the arrow key walks forward, but not out of its box', walked.toFixed(2) + ' m');
say((await p.title()) === 'Four <balls>' && !errors.length, 'title and no errors', errors.join('; '));
await b.close();
if (good) rmSync(d, { recursive: true, force: true });
console.log(good ? 'ALL RIGHT' : 'WRONG: see ' + d);
process.exit(good ? 0 : 1);
