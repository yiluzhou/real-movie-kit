// Opens an HTML page in an invisible browser, waits until it is ready and takes a picture of it; can also ask the page something.
//
//   python kit.py run page_look FILE.html OUT.png [--size 1600x900] [--wait 0.5]
//   python kit.py run page_look FILE.html OUT.png --js "WALK.setLens(24)"       does something in the page first and prints the answer
//   python kit.py run page_look FILE.html OUT.png --any                         a page that never says window.READY = true
//
//   --gpu soft|low|card  soft = the processor draws (default, touches no graphics card), low = the small chip of the processor,
//                        card = the NVIDIA card: look first whether somebody else uses it
//   --wait 0.4           seconds between "ready" (or the answer) and the picture
//
// The page comes from a small server that only this computer can reach and that ends with the program, so it may load files
// beside it (glb, hdr, json). Errors and warnings of the page are printed. Needs Chrome, Edge or Chromium.
// With a page that uses WebGPU take page_look_gpu: without its switches such a page may ask for the graphics card.

// kit: runs=node needs=node-modules card=optional test=test_page_look from=playwright

import path from 'node:path';
import { mkdirSync } from 'node:fs';
import { launch, serve } from '../../../lib/moviekit.mjs';

const a = process.argv.slice(2),
  opt = (n, d) => {
    const i = a.indexOf(n);
    return i < 0 ? d : a[i + 1];
  };
if (a.length < 2 || a[0].startsWith('--') || a[1].startsWith('--')) {
  console.error('page_look FILE.html OUT.png [--size 1600x900] [--js CODE] ...    (python kit.py show page_look)');
  process.exit(1);
}
const [w, h] = opt('--size', '1600x900').split('x').map(Number),
  t0 = Date.now(),
  say = (...x) => console.log('LOOK', ((Date.now() - t0) / 1000).toFixed(1) + ' s', ...x);
let wrong = 0;
const b = await launch(opt('--gpu', 'soft'));
const p = await b.newPage({ viewport: { width: w, height: h } });
p.on('pageerror', e => {
  wrong++;
  say('ERROR', e.message);
});
p.on('console', m => {
  if (m.type() === 'error' || m.type() === 'warning') say(m.type(), m.text().slice(0, 300));
});
await p.goto(/^https?:/.test(a[0]) ? a[0] : await serve(a[0]));
if (!a.includes('--any')) await p.waitForFunction('window.READY === true', null, { timeout: 80000 });
say(
  'ready; drawn by',
  await p.evaluate(() => {
    const c = document.querySelector('canvas'),
      g = c && c.getContext('webgl2'),
      e = g && g.getExtension('WEBGL_debug_renderer_info');
    return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'no WebGL';
  }),
);
if (opt('--js')) say('answer', JSON.stringify(await p.evaluate(opt('--js'))));
await p.waitForTimeout(1000 * Number(opt('--wait', '0.4')));
mkdirSync(path.dirname(path.resolve(a[1])), { recursive: true });
await p.screenshot({ path: a[1] });
say('saved', a[1]);
await b.close();
process.exit(wrong ? 1 : 0);
