// Do the screens move as their formulas say, and do the pictures come out right?
//
//   python kit.py test test_screen_film        10 s, no graphics card; must end with ALL RIGHT
//
// Checks: the spring against a solution computed step by step; a hand that types is as fast as it was told and never loses a
// letter; a message is not there before its time and there afterwards; pictures have the size of the screen; the same
// second gives the same picture; nothing moves while nothing happens.

// kit: runs=node needs=node-modules

import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, readdirSync, rmSync } from 'node:fs';
import { ROOT, chrome, need, serve, temp } from '../../../lib/moviekit.mjs';

const bad = [];
const say = (what, ok, more = '') => {
  console.log(`TEST ${ok ? 'ok ' : 'BAD'} ${what}  ${more}`);
  if (!ok) bad.push(what);
};
const S = ROOT + '/skills/things/examples/screens/';
const b = await need('playwright-core').chromium.launch({ executablePath: chrome(), headless: true, args: ['--disable-gpu'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 } });
await p.goto(await serve(ROOT + '/skills/things/scripts/screens.html'));

// m x" = k (1 - x) - c x', from rest at 0, in steps of 0.1 ms
const truth = (t, k, c) => {
  let x = 0,
    v = 0;
  const h = 1e-4,
    f = (x, v) => k * (1 - x) - c * v;
  for (let i = 0; i < Math.round(t / h); i++) {
    const a = f(x, v),
      b1 = f(x + (h / 2) * v, v + (h / 2) * a),
      vm = v + (h / 2) * a;
    x += h * vm;
    v += h * b1;
  }
  return x;
};
let worst = 0;
for (const [k, c] of [
  [420, 40],
  [520, 30],
  [300, 60],
])
  for (const t of [0.03, 0.1, 0.2, 0.5]) worst = Math.max(worst, Math.abs((await p.evaluate(q => window.spring(...q), [t, k, c])) - truth(t, k, c)));
say('the springs', worst < 1e-3, 'largest difference ' + worst.toExponential(1));

const text = 'The water in the kettle has been boiling for a while now',
  n = await p.evaluate(s => Array.from({ length: 400 }, (_, i) => window.typed(s, i * 0.05, 7).length), text);
const end = n.findIndex(q => q === text.length) * 0.05;
say('a hand that types', n.every((q, i) => !i || q >= n[i - 1]) && n[0] === 0 && Math.abs(text.length / end / 7 - 1) < 0.2, `${(text.length / end).toFixed(1)} letters a second, asked for 7`);

const J = JSON.parse(readFileSync(S + 'messages.json', 'utf8'));
await p.evaluate(j => set(j), J);
const seen = t =>
  p.evaluate(t => {
    at(t);
    return [...document.querySelectorAll('#list .m')].filter(e => e.style.display !== 'none' && !e.classList.contains('dots')).length;
  }, t);
const late = J.list.filter(m => m.t > 0),
  early = J.list.length - late.length,
  counts = [await seen(0), await seen(late[0].t - 0.02), await seen(late[0].t + 0.02), await seen(late[1].t + 0.02)];
say('messages come at their time', counts.join() === [early, early, early + 1, early + 2].join(), counts.join(' '));
const d = mkdtempSync(temp() + '/screen_film_'),
  film = (out, ...more) => spawnSync(process.execPath, [ROOT + '/skills/things/scripts/screen_film.mjs', S + 'messages.json', `${d}/${out}`, ...more], { encoding: 'utf8' });
const r = film('a', '--from', '50', '--to', '61');
film('b', '--from', '50', '--to', '61');
const A = readdirSync(d + '/a').map(f => readFileSync(`${d}/a/${f}`)),
  B = readdirSync(d + '/b').map(f => readFileSync(`${d}/b/${f}`)),
  size = A[0] ? [A[0].readUInt32BE(16), A[0].readUInt32BE(20)] : [0, 0];
say('pictures as large as the screen', A.length === 12 && size.join() === '1170,2532', `${A.length} of ${size.join(' x ')}   ${r.stderr.slice(0, 200)}`);
// largest difference of two pictures, 0 to 255: the browser itself rounds the last step differently now and then
const apart = (x, y) =>
  p.evaluate(
    async L => {
      const [a, b] = await Promise.all(
        L.map(async s => {
          const i = new Image();
          i.src = 'data:image/png;base64,' + s;
          await i.decode();
          const c = new OffscreenCanvas(i.width, i.height),
            g = c.getContext('2d');
          g.drawImage(i, 0, 0);
          return g.getImageData(0, 0, i.width, i.height).data;
        }),
      );
      let m = 0;
      for (let i = 0; i < a.length; i++) m = Math.max(m, Math.abs(a[i] - b[i]));
      return m;
    },
    [x.toString('base64'), y.toString('base64')],
  );
let most = 0;
for (let i = 0; i < Math.min(A.length, B.length); i++) if (!A[i].equals(B[i])) most = Math.max(most, await apart(A[i], B[i]));
say('the same second, the same picture', A.length === B.length && most <= 2, `largest difference ${most} of 255`);
const moved = A.length > 11 ? await apart(A[0], A[11]) : 0;
say('a new message changes the picture', moved > 60, `by ${moved} of 255`);
const s = spawnSync(process.execPath, [ROOT + '/skills/things/scripts/screen_film.mjs', S + 'sign.json', d + '/s', '--to', '6'], { encoding: 'utf8' });
say('a sign that stands is drawn once', / 1 of them drawn/.test(s.stdout), s.stdout.trim().slice(0, 90));
await b.close();
rmSync(d, { recursive: true, force: true });
console.log(bad.length ? 'WRONG: ' + bad.join('; ') : 'ALL RIGHT');
process.exit(bad.length ? 1 : 0);
