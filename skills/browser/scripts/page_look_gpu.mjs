// Opens a page that needs WebGPU and lets the processor do the work of the graphics card; stops if it would get a real one.
//
//   python kit.py run page_look_gpu PAGE.html OUT.png              a picture of the page when it has said window.READY = true
//   python kit.py run page_look_gpu PAGE.html OUT.png "JAVASCRIPT" asks the page; a data: address as answer is saved as OUT.png
//   python kit.py run page_look_gpu                                only says which adapter a page would get here
//
// For pages with WebGPURenderer, node materials or Gaussian splats while the card belongs to somebody else. Chrome calls this
// adapter SwiftShader; it is slow (a 640x360 page with a few things: seconds) but draws the same. Exit code 1 if the adapter is
// a real graphics chip: then nothing has been drawn.

// kit: runs=node needs=node-modules card=no test=test_picture_gpu from=playwright

import { mkdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { launch, serve, temp } from '../../../lib/moviekit.mjs';

const a = process.argv.slice(2),
  t0 = Date.now(),
  say = (...x) => console.log('GPU', ((Date.now() - t0) / 1000).toFixed(1) + ' s', ...x);
const b = await launch('soft', ['--enable-unsafe-webgpu', '--use-webgpu-adapter=swiftshader', '--force_low_power_gpu']);
const p = await b.newPage({ viewport: { width: 640, height: 360 } });
p.on('pageerror', e => say('ERROR', e.message));
p.on('console', m => {
  if (/error|warning/.test(m.type()) && !/Driver Message|404/.test(m.text())) say(m.type(), m.text().slice(0, 400));
});
// an empty page first: the adapter is looked at before anything of the user's page runs
const empty = path.join(temp('browser'), 'empty.html');
writeFileSync(empty, '<!doctype html><body>');
await p.goto(await serve(empty));
const who = await p.evaluate(async () => {
  const g = await navigator.gpu?.requestAdapter();
  return g
    ? {
        vendor: g.info.vendor,
        architecture: g.info.architecture,
        device: g.info.device,
        description: g.info.description,
        fallback: g.info.isFallbackAdapter ?? g.isFallbackAdapter,
      }
    : null;
});
say('adapter', JSON.stringify(who));
if (!who || !(who.fallback || /swiftshader/i.test(JSON.stringify(who)))) {
  say('not the processor: stop');
  await b.close();
  process.exit(1);
}
if (a[0]) {
  await p.goto(await serve(a[0]));
  await p.waitForFunction('window.READY === true', null, { timeout: 170000 });
  const got = await p.evaluate(a[2] || 'window.OUT');
  if (a[1]) mkdirSync(path.dirname(path.resolve(a[1])), { recursive: true });
  if (typeof got === 'string' && got.startsWith('data:') && a[1]) {
    writeFileSync(a[1], Buffer.from(got.split(',')[1], 'base64'));
    say('picture saved', a[1]);
  } else {
    say('answer', JSON.stringify(got));
    if (a[1]) {
      await p.screenshot({ path: a[1] });
      say('saved', a[1]);
    }
  }
}
await b.close();
process.exit(0);
