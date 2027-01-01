// Films a rainforest gorge with waterfall and water, any camera, real 4K, with the motion blur of a real shutter.
//
//   python kit.py run ravine_film SHOT.json OUT.mp4|FOLDER [--gpu card|intel|soft] [--from 1 --to 120]
//
// SHOT.json, four to copy from in examples/ravine_shots/:
//   {"size": [3840, 2160], "fps": 24, "looks": 6, "shutter": 0.5, "warm": 4, "start": 20,
//    "way": [[0, 0, 1.63, 0, 0, 0.1], [5, 0, 1.5, -1.2, 0, 0.08]]}
//   way     [second, x, y, z, yaw, pitch] in the axes of Ravine: y up, it looks along -z at yaw 0. Room for the camera:
//           x -3 to 4, y -3.5 to 6, z 5 to -23.5 (the waterfall); below y = 0 it dives
//   looks   pictures through the open shutter: 6 is enough above water; bubbles and drops close to the camera need 16
//   warm    seconds the water runs before the first picture;  start: second of the world's clock
//
// An RTX 3090 needs 1.3 to 1.8 s a picture in 4K, 2.4 s under water, and about 100 s to load. It takes 4.5 GB of
// graphics memory and much main memory: that is watched (ravine_memory.py), below 7 GB the film waits, the numbers stand
// at the end. No sound comes with it. Build once: python kit.py run ravine_build page.
//
// The place is "Ravine" by Diffusion Studio Inc. (MIT): name it in the description of the film.

// kit: runs=node needs=ravine,node-modules card=yes from=ravine

import { spawn } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { ROOT, STORE, chrome, need, python, serve, tool } from '../../../lib/moviekit.mjs';

if (process.argv.length < 4) {
  console.log('python kit.py run ravine_film SHOT.json OUT.mp4|FOLDER ... (see the head of this file)');
  process.exit(1);
}
const ours = ROOT + '/skills/nature/scripts',
  page = STORE + '/made/ravine/page',
  a = process.argv.slice(2),
  opt = (n, d) => {
    const i = a.indexOf(n);
    return i < 0 ? d : a[i + 1];
  },
  S = { size: [3840, 2160], fps: 24, looks: 6, shutter: 0.5, warm: 4, start: 20, ...JSON.parse(readFileSync(a[0], 'utf8')) };
const out = path.resolve(a[1]),
  film = /\.(mp4|mov)$/i.test(out),
  last = S.way[S.way.length - 1][0],
  f0 = +opt('--from', 1),
  f1 = +opt('--to', Math.round(last * S.fps)),
  t0 = Date.now(),
  say = (...x) => console.log('FILM', ((Date.now() - t0) / 1000).toFixed(1) + ' s', ...x);
if (!film) mkdirSync(out, { recursive: true });
if (!existsSync(page + '/pkg/ravine.js')) {
  console.error('build it first: python kit.py run ravine_build page');
  process.exit(1);
}
for (const f of ['film.html', 'film.js']) copyFileSync(`${ours}/ravine_page/${f}`, `${page}/${f}`);
// main memory is shared with other programs: watched all the time; below 7 GB for all the film waits until there are 9 GB again
const mem = { free: 99, own: 0, low: 99, most: 0 },
  watch = spawn(python(), [ours + '/ravine_memory.py', String(process.pid)], {
    stdio: ['ignore', 'pipe', 'ignore'],
  });
watch.stdout.on('data', d => {
  const [f, o] = String(d).trim().split('\n').pop().split(' ').map(Number);
  if (f >= 0) {
    mem.free = f;
    mem.own = o;
    mem.low = Math.min(mem.low, f);
    mem.most = Math.max(mem.most, o);
  }
});
process.on('exit', () => watch.kill());
const room = async () => {
  if (mem.free >= 7) return;
  say('only', mem.free, 'GB can be reserved by all programs: waiting');
  const t = Date.now();
  while (mem.free < 9) {
    if (Date.now() - t > 600000) {
      say('ERROR no memory for ten minutes, I stop');
      await stop(5);
    }
    await new Promise(r => setTimeout(r, 2000));
  }
  say('going on');
};
const flags = {
  card: ['--force_high_performance_gpu'],
  intel: ['--force_low_power_gpu'],
  soft: ['--use-webgpu-adapter=swiftshader', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
}[opt('--gpu', 'card')];
const b = await need('playwright-core').chromium.launch({
    executablePath: chrome(),
    headless: true,
    args: [...flags, '--enable-unsafe-webgpu', '--ignore-gpu-blocklist', '--js-flags=--max-old-space-size=4096'],
  }),
  stop = async c => {
    await b.close();
    process.exit(c);
  };
const p = await b.newPage({ viewport: { width: 800, height: 450 } });
p.on('crash', () => {
  say('ERROR the page has crashed');
  process.exit(2);
});
p.on('pageerror', async e => {
  say('ERROR', new Date().toLocaleTimeString(), String(e).slice(0, 500));
  await stop(2);
});
p.on('console', m => {
  const s = m.text();
  if (['error', 'warning'].includes(m.type()) && !/404|powerPreference|ReadPixels/.test(s)) say(m.type(), s.slice(0, 300));
  if (/device.{0,20}lost|context.{0,12}lost/i.test(s)) {
    say('ERROR', new Date().toLocaleTimeString(), 'the graphics device was lost');
    stop(4);
  }
});
await p.addInitScript(s => {
  window.SHOT = s;
}, S);
await p.goto(await serve(page + '/film.html'));
say(
  'drawn by',
  await p.evaluate(async () => {
    const x = navigator.gpu && (await navigator.gpu.requestAdapter({ powerPreference: 'high-performance' }));
    return x ? x.info.vendor + ' ' + x.info.architecture + ' ' + x.info.description : 'no WebGPU';
  }),
);
await p.evaluate(async () => {
  const x = await navigator.gpu?.requestAdapter();
  const d = x && (await x.requestDevice());
  if (d) d.destroy();
});
const until = Date.now() + 240000;
while (!(await p.evaluate(() => window.READY === true))) {
  if (Date.now() > until) {
    say('not ready after four minutes:', await p.evaluate(() => window.STAGE));
    await stop(1);
  }
  await new Promise(r => setTimeout(r, 1500));
}
say('scene ready');
const enc = film
  ? spawn(
      tool('ffmpeg'),
      [
        '-v',
        'error',
        '-y',
        '-f',
        'image2pipe',
        '-c:v',
        'png',
        '-framerate',
        String(S.fps),
        '-i',
        '-',
        '-c:v',
        'libx264',
        '-crf',
        '15',
        '-preset',
        'medium',
        '-pix_fmt',
        'yuv420p',
        '-colorspace',
        'bt709',
        '-color_primaries',
        'bt709',
        '-color_trc',
        'bt709',
        out,
      ],
      { stdio: ['pipe', 'inherit', 'inherit'] },
    )
  : null;
let n = 0,
  spent = 0;
for (let f = f0; f <= f1; f++) {
  await room();
  const t = Date.now(),
    url = await Promise.race([
      p.evaluate(f => window.PICTURE(f), f),
      new Promise(r => setTimeout(() => r(''), n ? 90000 : 240000)),
    ]);
  if (!url) {
    say('ERROR', new Date().toLocaleTimeString(), 'picture', f, 'did not come: the card or the page stands still');
    await stop(3);
  }
  const png = Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
  if (n) spent += Date.now() - t;
  n++;
  if (n < 3 || n % 24 === 0) say('picture', f);
  if (film) {
    if (!enc.stdin.write(png)) await new Promise(r => enc.stdin.once('drain', r));
  } else writeFileSync(path.join(out, String(f).padStart(4, '0') + '.png'), png);
}
if (film) {
  enc.stdin.end();
  await new Promise(r => enc.on('close', r));
}
say(
  n +
    ' pictures ' +
    S.size.join('x') +
    ', ' +
    S.looks +
    ' looks each, ' +
    (spent / Math.max(n - 1, 1) / 1000).toFixed(2) +
    ' s a picture:',
  out,
);
say('main memory: the browser reserved up to', mem.most, 'GB; at least', mem.low, 'GB were left for all');
await stop(0);
