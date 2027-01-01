// Films a Three.js page picture by picture in real 4K, with the motion blur and the open lens of a camera.
//
// Every picture is the mean of many short looks through the open shutter, so motion blur and soft shadows come out like in a
// camera, and nothing depends on how fast the computer is. The looks are added up in linear light inside the page.
//
//   python kit.py run frames PAGE.html OUT.mp4 --from 1 --to 120              a film
//   python kit.py run frames PAGE.html OUT_FOLDER --from 1 --to 120 --go-on   single pictures 0001.png ..., what is there already is kept
//
//   --size 3840x2160     --fps 24
//   --looks 16           looks for each picture: 16 for motion blur, 64 to 128 when wander.js lets sun and sky throw soft shadows
//   --shutter 0.5        how long it is open, as a share of the time between two pictures: 0.5 = the 180 degrees of a film camera, 0 = frozen
//   --gpu soft|low|card  soft = the processor draws (default, touches no graphics card), low = the small chip of the processor,
//                        card = the NVIDIA card: look first whether somebody else uses it
//
// What the page has to do (example: examples/still_life.js):
//   picture({ renderer, scene, camera, at(time, look, looks) { ... } });  window.READY = true;            from 'studio/picture.js'
//   at(time) puts everything that moves to its place at this second. No clock, no Math.random() without a seed: the same time
//   must always give the same picture. Pack the page first: python kit.py run build PAGE.js
//
// Measured: a laboratory bench in 4K 0.7 s a picture with 16 looks on an RTX 3090; 1920x1080 with 32 looks 2 to 4 s on the processor.
// The film is H.264 (crf 14, bt709) without sound.

// kit: runs=node needs=node-modules card=optional test=test_frames from=three,teddyaisi

import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, renameSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { launch, serve, tool } from '../../../lib/moviekit.mjs';

const a = process.argv.slice(2),
  opt = (n, d) => {
    const i = a.indexOf(n);
    return i < 0 ? d : a[i + 1];
  };
if (a.length < 2 || a[0].startsWith('--') || a[1].startsWith('--')) {
  console.error('frames PAGE.html OUT.mp4|OUT_FOLDER --from 1 --to 120 ...    (python kit.py show frames)');
  process.exit(1);
}
const [W, H] = opt('--size', '3840x2160').split('x').map(Number),
  f0 = +opt('--from', 1),
  f1 = +opt('--to', 24),
  fps = +opt('--fps', 24),
  looks = +opt('--looks', 16),
  shutter = +opt('--shutter', 0.5);
const out = path.resolve(a[1]),
  film = /\.(mp4|mov)$/i.test(out),
  t0 = Date.now(),
  say = (...x) => console.log('FRAMES', ((Date.now() - t0) / 1000).toFixed(1) + ' s', ...x);
const file = f => path.join(out, String(f).padStart(4, '0') + '.png');
mkdirSync(film ? path.dirname(out) : out, { recursive: true });
let wrong = 0;
const b = await launch(opt('--gpu', 'soft'), ['--js-flags=--max-old-space-size=4096']);
const p = await b.newPage({ viewport: { width: 640, height: 360 } });
p.on('pageerror', e => {
  wrong++;
  say('ERROR', e.message);
});
p.on('console', m => {
  if (m.type() === 'error') say('error', m.text().slice(0, 300));
});
await p.addInitScript(
  ([w, h]) => {
    window.SIZE = [w, h];
  },
  [W, H],
);
await p.goto(await serve(a[0]));
await p.waitForFunction('window.READY === true', null, { timeout: 80000 });
say(
  'ready; drawn by',
  await p.evaluate(() => {
    const g = document.querySelector('canvas').getContext('webgl2'),
      e = g && g.getExtension('WEBGL_debug_renderer_info');
    return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'no WebGL 2 (a page with WebGPU?)';
  }),
);
// the looks are added up in the page in linear light and leave it as one PNG
const colours = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709'],
  from = ['-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'png', '-framerate', String(fps), '-i', '-'],
  as = ['-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p'];
const enc = film ? spawn(tool('ffmpeg'), [...from, ...as, ...colours, out], { stdio: ['pipe', 'inherit', 'inherit'] }) : null;
let draw = 0,
  n = 0;
for (let f = f0; f <= f1; f++) {
  if (!film && a.includes('--go-on') && existsSync(file(f))) continue;
  const t = Date.now(),
    url = await p.evaluate(async q => await window.PICTURE(...q), [f, fps, looks, shutter]),
    png = Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
  draw += Date.now() - t;
  n++;
  if (film) {
    if (!enc.stdin.write(png)) await new Promise(r => enc.stdin.once('drain', r));
  } else {
    writeFileSync(file(f) + '.part', png);
    renameSync(file(f) + '.part', file(f));
  }
}
await b.close();
if (film) {
  enc.stdin.end();
  const code = await new Promise(r => enc.on('close', r));
  if (code) {
    say('ERROR the film file could not be written');
    process.exit(1);
  }
}
say(`${n} pictures of ${W}x${H}, ${looks} looks each: ${(draw / Math.max(n, 1) / 1000).toFixed(2)} s a picture`, out);
process.exit(wrong ? 1 : 0);
