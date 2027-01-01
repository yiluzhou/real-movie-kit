// Skies of 360 degrees with real clouds, for any height of the sun, as pure light (.hdr) for Blender.
//
//   python kit.py run sky OUT_FOLDER --name evening --sun 12 [--weather fair|broken|overcast|storm] [--cover 0.4] [--holes 0.2]
//                         [--seed 7] [--size 4096x2048] [--samples 6] [--gpu low|card|soft]
//       --film 48 --fps 24 --speed 1     a row of skies: clouds drift; --speed 20 = time-lapse. Real clouds hardly move in
//                                        ten seconds: every 12th picture is enough, blend between two in Blender
//       --look                           also a small picture OUT_FOLDER/evening.png to choose by eye
//
// Then in Blender:  import moviekit, sky_for_sun; sky_for_sun.light(scene, elevation=12, azimuth=235, name="OUT_FOLDER/evening.hdr")
//                   turns it to our sun, in real lux, with a sun lamp of its own
//
// Beside every sky lies a .json that says where its sun stands (also when a cloud covers it): always the middle column = compass 90.
// Drawn by Cloud Atlas (MIT; what it exports is CC0) in an invisible Chrome. 4096 pixels in 17 s on the small chip of an Intel processor.

// kit: runs=node needs=node-modules,cloud-atlas card=optional from=cloud-atlas

import { mkdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { launch, serve, store } from '../../../lib/moviekit.mjs';

const ATLAS = store('cloud-atlas');
const { DEFAULT_SKY_RECIPE, WEATHER_REGIMES, encodeRecipeQuery } = await import(pathToFileURL(ATLAS + '/cli/sky-recipe.mjs').href);
const a = process.argv.slice(2),
  opt = (n, d) => {
    const i = a.indexOf(n);
    return i < 0 ? d : a[i + 1];
  },
  has = n => a.includes(n),
  t0 = Date.now(),
  say = (...x) => console.log('SKY', ((Date.now() - t0) / 1000).toFixed(1) + ' s', ...x);
if (!a[0] || a[0].startsWith('--')) {
  console.log('node sky.mjs OUT_FOLDER --name NAME --sun DEGREES ... (see the head of this file)');
  process.exit(1);
}
const out = path.resolve(a[0]),
  name = opt('--name', 'sky'),
  [W, H] = opt('--size', '4096x2048').split('x').map(Number),
  w = WEATHER_REGIMES[opt('--weather', 'fair')],
  n = +opt('--film', 1),
  fps = +opt('--fps', 24),
  speed = +opt('--speed', 1);
mkdirSync(out, { recursive: true });
const R = {
  ...DEFAULT_SKY_RECIPE,
  regime: w.id,
  coverage: +opt('--cover', w.coverage),
  breaks: +opt('--holes', w.breaks),
  cloudType: w.cloudType,
  density: w.density,
  detail: w.detail,
  seed: +opt('--seed', 7),
  manualSun: true,
  sunElevation: +opt('--sun', 25),
  sunAzimuth: 180,
  altitudeKm: 0.02,
  windSpeed: +opt('--wind', 0.65),
  pitchDeg: 12,
};
const b = await launch(opt('--gpu', 'low'));
const p = await b.newPage({ viewport: { width: 960, height: 540 } });
p.on('pageerror', e => say('ERROR', e.message));
p.on('console', m => {
  if (m.type() === 'error') say('error', m.text().slice(0, 200));
});
const url = await serve(ATLAS + '/dist/index.html');
await p.goto(url + '?' + encodeRecipeQuery(R));
await p.waitForFunction('Boolean(window.__skyFactory)', null, { timeout: 60000 });
say(
  'drawn by',
  await p.evaluate(() => {
    const g = document.querySelector('canvas').getContext('webgl2'),
      e = g && g.getExtension('WEBGL_debug_renderer_info');
    return e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : '?';
  }),
);
await p.evaluate(async r => {
  const s = window.__skyFactory;
  s.setQuality('high');
  s.applyRecipe(r);
  await s.waitForReady();
  s.setHudVisible(false);
}, R);
await p.waitForTimeout(400);
for (let i = 0; i < n; i++) {
  const m = await p.evaluate(
    ([W, H, k, t]) => {
      const e = window.__cloudEngine;
      e.simTime = t;
      if (e.cloudMaterial) e.cloudMaterial.uniforms.uTime.value = t;
      const r = window.__skyFactory.renderHDRBase64(W, H, k);
      window.B = r.base64;
      return { len: r.base64.length, peak: r.peakLuminance };
    },
    [W, H, +opt('--samples', 6), 100 + (i / fps) * speed],
  );
  let s = '';
  for (let o = 0; o < m.len; o += 4e6) s += await p.evaluate(([x, y]) => window.B.slice(x, y), [o, o + 4e6]);
  if (i === 0)
    writeFileSync(
      path.join(out, name + '.json'),
      JSON.stringify({
        sun: { height: +opt('--sun', 25), compass: 90 },
        weather: opt('--weather', 'fair'),
        cover: R.coverage,
        holes: R.breaks,
        seed: R.seed,
        made: 'Cloud Atlas (MIT), export CC0',
      }),
    );
  const f = path.join(out, n > 1 ? name + '_' + String(i + 1).padStart(4, '0') + '.hdr' : name + '.hdr');
  writeFileSync(f, Buffer.from(s, 'base64'));
  if (i === 0 || i === n - 1) say('saved', f, ((s.length * 0.75) / 1e6).toFixed(1) + ' MB, brightest', m.peak.toFixed(1));
}
if (has('--look')) {
  await p.evaluate(() => window.__skyFactory.renderConverged(12));
  await p.screenshot({ path: path.join(out, name + '.png') });
}
await b.close();
process.exit(0);
