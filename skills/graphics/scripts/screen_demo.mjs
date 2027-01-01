// Films how a web page or program in the browser is used: a cursor that glides, real clicks, real typing, the camera goes near.
//
//   python kit.py run screen_demo STEPS.txt OUT.mp4                         1920x1080, 30 pictures a second
//   python kit.py run screen_demo STEPS.txt OUT.mp4 --size 3840x2160        sharp in 4K, also when near
//   python kit.py run screen_demo STEPS.txt OUT.mp4 --only-plan             only goes through the steps and says when what happens
//
// STEPS.txt, one step a line, # begins a remark:
//
//   page demo/index.html 1280x720          a file beside the list or an address; the size of the window
//   hold 1                                 seconds in which nothing happens
//   click "text=Create"                    the cursor glides there, then clicks; any selector of Playwright: "#save", "text=Save", ".row >> nth=2"
//   type "#name" "Ada Example"             clicks into the field and types letter by letter
//   key Enter                              a key
//   scroll "#prices"                       until this is in the middle; or: scroll 600 (pixels down)
//   near ".card" 1.8                       the camera goes to this thing, 1.8 times as large
//   far                                    the whole page again
//   point "#total"                         the cursor goes there and does not click
//   wait "#done"                           the program works: waits until this is there, in the film half a second
//
// What one sees is what the page really did: a picture is taken after every step, every typed letter, every bit of scrolling; the film is
// put together from them afterwards, so nothing stutters. Movement that the page makes by itself (a turning wheel) is not filmed.
// OUT.json beside the film holds the seconds of all clicks and keys: for sounds, a voice, `cutlist`.
//
// Take a test account with invented names: everything on the page will be seen. It really clicks: never let it run on a page where a click
// buys, sends or deletes. No passwords in the list. Measured: 11 s of film in Full HD in one minute, processor only.

// kit: runs=node needs=node-modules card=no test=test_screen_demo from=playwright,demo-recorders

// The cursor that glides and the camera that goes near are the habit of the screen recorders in the catalogue (Argo, Openscreen). Own code.

import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { launch, serve, temp } from '../../../lib/moviekit.mjs';

const a = process.argv.slice(2),
  opt = (n, d) => {
    const i = a.indexOf(n);
    return i < 0 ? d : a[i + 1];
  };
if (a.length < 2 || a[0].startsWith('--') || a[1].startsWith('--')) {
  console.error('screen_demo STEPS.txt OUT.mp4 [--size 3840x2160]    (python kit.py show screen_demo)');
  process.exit(2);
}
const NEED = { page: 1, hold: 1, click: 1, type: 2, key: 1, scroll: 1, near: 1, far: 0, point: 1, wait: 1 },
  steps = [];
readFileSync(a[0], 'utf8')
  .split(/\r?\n/)
  .forEach((l, i) => {
    const w = [...l.replace(/^\uFEFF/, '').matchAll(/"([^"]*)"|(\S+)/g)].map(m => (m[1] !== undefined ? m[1] : m[2]));
    const cut = w.findIndex((q, k) => q === '#' || (k === 0 && q.startsWith('#')));
    if (cut >= 0) w.length = cut;
    if (!w.length) return;
    if (!(w[0] in NEED) || w.length - 1 < NEED[w[0]]) {
      console.error(`WRONG line ${i + 1}: ${l.trim()}`);
      process.exit(1);
    }
    steps.push({ line: i + 1, kind: w[0], w: w.slice(1) });
  });
if (!steps.length || steps[0].kind !== 'page') {
  console.error('WRONG the first step must be: page ADDRESS 1280x720');
  process.exit(1);
}
const [FW, FH] = opt('--size', '1920x1080').split('x').map(Number),
  fps = +opt('--fps', 30),
  most = Math.max(1, ...steps.filter(s => s.kind === 'near').map(s => +(s.w[1] || 1.8)));
let [where, size] = steps.shift().w;
const [W, H] = (size || '1280x720').split('x').map(Number);
if (Math.abs(W / H - FW / FH) > 0.01) {
  console.error(`WRONG the window ${W}x${H} and the film ${FW}x${FH} have different shapes`);
  process.exit(1);
}
const d = temp('screen_demo_' + process.pid),
  b = await launch('soft'),
  p = await b.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: Math.min(4, (FW / W) * most) });
if (!/^https?:/.test(where)) {
  const f = path.resolve(path.dirname(path.resolve(a[0])), where.replace(/\?.*/, ''));
  if (!existsSync(f)) {
    console.error('WRONG there is no page ' + f);
    process.exit(1);
  }
  where = await serve(f + (where.includes('?') ? where.slice(where.indexOf('?')) : ''));
}
await p.goto(where, { waitUntil: 'load' });
await p.evaluate(() => document.fonts.ready);
await p.waitForTimeout(400);
// the film: pictures of the page with their second, ways of the cursor, clicks, ways of the camera
const film = { W, H, FW, FH, shots: [], cursor: [], clicks: [], keys: [], camera: [] };
let t = 0,
  n = 0,
  at = [W * 0.62, H * 0.7],
  seed = 7;
const chance = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
const shoot = async (when, soft = 0) => {
  const f = String(n++).padStart(4, '0') + '.png';
  await p.screenshot({ path: path.join(d, f), caret: 'hide', animations: 'disabled' });
  film.shots.push({ t: when, f, soft });
};
const ease = u => u * u * (3 - 2 * u);
const scrollTo = async y => {
  const from = await p.evaluate(() => window.scrollY),
    room = await p.evaluate(() => document.documentElement.scrollHeight - window.innerHeight),
    to = Math.max(0, Math.min(room, y));
  if (Math.abs(to - from) < 2) return;
  const long = Math.min(1.6, 0.5 + Math.abs(to - from) / 1500),
    N = Math.round(long * fps);
  for (let i = 1; i <= N; i++) {
    await p.evaluate(q => window.scrollTo({ top: q, behavior: 'instant' }), from + (to - from) * ease(i / N));
    await shoot(t + i / fps);
  }
  t += long + 0.25;
};
const find = async (s, sel) => {
  const q = p.locator(sel).first();
  try {
    await q.waitFor({ state: 'visible', timeout: 5000 });
  } catch {
    console.error(`WRONG line ${s.line}: nothing to be seen for ${sel}`);
    await b.close();
    rmSync(d, { recursive: true, force: true });
    process.exit(1);
  }
  let r = await q.boundingBox();
  if (r.y < 0 || r.y + r.height > H) {
    await scrollTo((await p.evaluate(() => window.scrollY)) + r.y + r.height / 2 - H / 2);
    r = await q.boundingBox();
  }
  return r;
};
const glide = async r => {
  const to = [r.x + Math.min(r.width / 2, 260), r.y + r.height / 2],
    way = Math.hypot(to[0] - at[0], to[1] - at[1]);
  if (way > 3) {
    const long = 0.35 + 0.18 * Math.log2(1 + way / 60);          // far ways take longer, but not twice as long
    film.cursor.push({ t0: t, t1: t + long, from: at, to });
    t += long;
    at = to;
  }
  await p.mouse.move(...to);
  await p.waitForTimeout(60);
  await shoot(t, 0.08);
};
const press = async () => {
  t += 0.15;
  film.clicks.push({ t, x: at[0], y: at[1] });
  await p.mouse.down();
  await p.mouse.up();
  await p.waitForTimeout(350);
  await p.evaluate(() => document.fonts.ready);
  await shoot(t + 0.06, 0.1);
  t += 0.45;
};
await shoot(0);
for (const s of steps) {
  const [x, y] = s.w;
  if (s.kind === 'hold') t += +x;
  if (s.kind === 'click') {
    await glide(await find(s, x));
    await press();
  }
  if (s.kind === 'point') {
    await glide(await find(s, x));
    t += 0.3;
  }
  if (s.kind === 'type') {
    await glide(await find(s, x));
    await press();
    for (const c of y) {
      await p.keyboard.type(c);
      film.keys.push({ t, key: c });
      await shoot(t);
      t += 0.055 + 0.07 * chance() + (c === ' ' ? 0.05 : 0);
    }
    t += 0.35;
  }
  if (s.kind === 'key') {
    film.keys.push({ t, key: x });
    await p.keyboard.press(x);
    await p.waitForTimeout(350);
    await shoot(t + 0.05, 0.1);
    t += 0.5;
  }
  if (s.kind === 'scroll') {
    if (/^-?\d+$/.test(x)) await scrollTo((await p.evaluate(() => window.scrollY)) + +x);
    else {
      const r = await p.locator(x).first().boundingBox();
      if (!r) {
        console.error(`WRONG line ${s.line}: there is no ${x}`);
        process.exit(1);
      }
      await scrollTo((await p.evaluate(() => window.scrollY)) + r.y + r.height / 2 - H / 2);
    }
  }
  if (s.kind === 'wait') {
    await p.locator(x).first().waitFor({ state: 'visible', timeout: 120000 });
    await p.waitForTimeout(200);
    t += 0.5;
    await shoot(t, 0.15);
    t += 0.3;
  }
  if (s.kind === 'near' || s.kind === 'far') {
    const last = film.camera.length ? film.camera[film.camera.length - 1].to : [W / 2, H / 2, 1];
    let to = [W / 2, H / 2, 1];
    if (s.kind === 'near') {
      const r = await find(s, x),
        z = +(y || 1.8),
        room = (c, all) => Math.max(all / z / 2, Math.min(all - all / z / 2, c));
      to = [room(r.x + r.width / 2, W), room(r.y + r.height / 2, H), z];
      if (r.width * z > W * 1.02 || r.height * z > H * 1.02) console.log(`LOOK line ${s.line}: ${x} is larger than the picture at ${z}`);
    }
    film.camera.push({ t0: t, t1: t + 0.9, from: last, to });
    t += 1.05;
  }
}
await b.close();
film.seconds = t + 0.8;
console.log(`PLAN ${film.seconds.toFixed(1)} s, ${film.shots.length} pictures of the page`);
for (const c of film.clicks) console.log(`CLICK ${c.t.toFixed(2)} s at ${Math.round(c.x)}, ${Math.round(c.y)}`);
if (film.keys.length) console.log(`KEYS  ${film.keys.length}, from ${film.keys[0].t.toFixed(2)} s`);
let code = 0;
if (!a.includes('--only-plan')) {
  const here = path.dirname(fileURLToPath(import.meta.url)),
    tools = path.join(here, '../../browser/scripts');
  copyFileSync(path.join(tools, 'src/flat.js'), path.join(d, 'flat.js'));
  writeFileSync(
    path.join(d, 'index.html'),
    `<!doctype html><meta charset="utf-8"><body style="margin:0"><canvas></canvas><script type="module">
import { picture2d, ramp } from './flat.js';
const F = ${JSON.stringify(film)};
const I = {}, load = async f => { const i = new Image(); i.src = f; await i.decode(); return i; };
// only the pictures near this second are kept: a long demo has hundreds
const last = t => { let k = 0; while (k + 1 < F.shots.length && F.shots[k + 1].t <= t) k++; return k; };
window.fetchFor = async t => { const k = last(t); for (const j of Object.keys(I)) if (j < k - 2 || j > k + 2) delete I[j];
  for (let j = Math.max(0, k - 1); j <= Math.min(F.shots.length - 1, k + 1); j++) if (!I[j]) I[j] = await load(F.shots[j].f); };
function draw(c, t) {
  const { W, H } = F; let cam = [W / 2, H / 2, 1];
  for (const m of F.camera) if (t >= m.t0) { const u = ramp(m.t0, m.t1, t); cam = m.from.map((v, i) => i < 2 ? v + (m.to[i] - v) * u : v * (m.to[i] / v) ** u); }
  const [x, y, z] = cam, hx = Math.max(W / z / 2, Math.min(W - W / z / 2, x)), hy = Math.max(H / z / 2, Math.min(H - H / z / 2, y));
  c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-hx, -hy);
  c.imageSmoothingQuality = 'high';
  const k = last(t), s = F.shots[k];
  if (s.soft && k && t < s.t + s.soft) { c.drawImage(I[k - 1], 0, 0, W, H); c.globalAlpha = ramp(s.t, s.t + s.soft, t); }
  c.drawImage(I[k], 0, 0, W, H); c.globalAlpha = 1;
  for (const q of F.clicks) { const u = (t - q.t) / .45; if (u >= 0 && u < 1) { c.globalAlpha = .55 * (1 - u); c.lineWidth = 3 / z; c.strokeStyle = '#2f7fe0';
    c.beginPath(); c.arc(q.x, q.y, (6 + 22 * Math.sqrt(u)) / Math.sqrt(z), 0, 7); c.stroke(); c.globalAlpha = 1; } }
  let p = F.cursor.length ? F.cursor[0].from : [W * .62, H * .7];
  for (const m of F.cursor) if (t >= m.t0) { const u = ramp(m.t0, m.t1, t), dx = m.to[0] - m.from[0], dy = m.to[1] - m.from[1], bow = .06 * Math.sin(Math.PI * u);
    p = [m.from[0] + dx * u - dy * bow, m.from[1] + dy * u + dx * bow]; }
  const down = F.clicks.some(q => Math.abs(t - q.t) < .07) ? .88 : 1, g = 1.5 * down * (H / 720) / Math.sqrt(z);
  c.translate(...p); c.scale(g, g); c.shadowColor = 'rgba(0,0,0,.35)'; c.shadowBlur = 6; c.shadowOffsetY = 2;
  c.beginPath(); [[0, 0], [0, 16.5], [3.8, 13], [6.4, 19], [9, 17.9], [6.4, 12], [11.6, 12]].forEach((q, i) => i ? c.lineTo(...q) : c.moveTo(...q)); c.closePath();
  c.fillStyle = '#111'; c.fill(); c.shadowColor = 'transparent'; c.lineWidth = 1.3; c.lineJoin = 'round'; c.strokeStyle = '#fff'; c.stroke();
}
await window.fetchFor(0);
picture2d({ width: F.W, height: F.H, draw });
const P = window.PICTURE; window.PICTURE = async (f, fps, looks, shutter) => { await window.fetchFor((f - 1) / fps); return P(f, fps, looks, shutter); };
window.READY = true;
</script>`,
  );
  mkdirSync(path.dirname(path.resolve(a[1])), { recursive: true });
  const r = spawnSync(process.execPath, [path.join(tools, 'frames.mjs'), path.join(d, 'index.html'), a[1], '--size', `${FW}x${FH}`, '--fps', String(fps), '--from', '1', '--to', String(Math.round(film.seconds * fps)), '--looks', '6', '--shutter', '0.25'], { stdio: 'inherit' });
  code = r.status;
}
writeFileSync(a[1].replace(/\.[^.\\/]*$/, '') + '.json', JSON.stringify({ seconds: film.seconds, clicks: film.clicks.map(c => c.t), keys: film.keys.map(k => k.t) }));
rmSync(d, { recursive: true, force: true });
process.exit(code);
