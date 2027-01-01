// Films the screen of a phone with messages, a laboratory computer, a terminal or a lit sign out of a text file.
//
//   python kit.py run screen_film CONTENT.json OUT_FOLDER [--from 1] [--to 145] [--fps 24] [--size 390x844] [--scale 3]
//
// OUT_FOLDER/0001.png ... : picture 1 = second 0. The same second always gives the same picture: every movement is a
// formula of the time. Pictures in which nothing has changed are copied, not drawn. No graphics card; 6 s of film in 5
// to 14 s. CONTENT.json: what it says for each kind (messages, viewer, terminal, sign) is in references/screens.md; four
// samples to copy from lie in examples/screens/. Then in Blender: screens.py puts the pictures on a phone, a monitor or
// a sign.
//
// Look and springs learned from cult-ui (MIT); own code, no real brand.

// kit: runs=node needs=node-modules card=no test=test_screen_film from=cult-ui

import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { ROOT, chrome, need, serve } from '../../../lib/moviekit.mjs';

if (process.argv.length < 4) {
  console.log('python kit.py run screen_film CONTENT.json OUT_FOLDER ... (see the head of this file)');
  process.exit(1);
}
const a = process.argv.slice(2),
  opt = (n, d) => {
    const i = a.indexOf(n);
    return i < 0 ? d : a[i + 1];
  },
  J = JSON.parse(readFileSync(a[0], 'utf8')),
  t0 = Date.now();
const first = { messages: '390x844', viewer: '1600x900', terminal: '900x560', sign: '1440x140' }[J.kind],
  [w, h] = opt('--size', J.size || first)
    .split('x')
    .map(Number),
  scale = +opt('--scale', J.dpr || (J.kind === 'messages' ? 3 : 2)),
  f0 = +opt('--from', 1),
  f1 = +opt('--to', 24),
  fps = +opt('--fps', 24),
  out = path.resolve(a[1]);
mkdirSync(out, { recursive: true });
if (J.picture && !/^(data|https?):/.test(J.picture))
  J.picture =
    'data:image/' +
    (/png$/i.test(J.picture) ? 'png' : 'jpeg') +
    ';base64,' +
    readFileSync(path.resolve(path.dirname(path.resolve(a[0])), J.picture)).toString('base64');
const b = await need('playwright-core').chromium.launch({
    executablePath: chrome(),
    headless: true,
    args: ['--disable-gpu', '--force-color-profile=srgb', '--font-render-hinting=none'],
  }),
  p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: scale });
let bad = 0;
p.on('pageerror', e => {
  bad++;
  console.log('SCREEN ERROR', e.message);
});
await p.goto(await serve(ROOT + '/skills/things/scripts/screens.html'));
await p.evaluate(j => set(j), J);
await p.evaluate(() => document.fonts.ready);
if (J.picture) await p.waitForFunction(() => [...document.images].every(i => i.complete));
let last = null,
  png = null,
  n = 0;
for (let f = f0; f <= f1; f++) {
  const sign = await p.evaluate(
    ([t, k]) => {
      at(t);
      const e = document.getElementById(k);
      return k === 'sign' ? document.getElementById('led').toDataURL() : e.innerHTML + e.style.cssText;
    },
    [(f - 1) / fps, J.kind],
  );
  if (sign !== last) {
    png = await p.screenshot({ type: 'png' });
    last = sign;
    n++;
  }
  writeFileSync(path.join(out, String(f).padStart(4, '0') + '.png'), png);
}
await b.close();
console.log(
  'SCREEN ' +
    J.kind +
    ': ' +
    (f1 - f0 + 1) +
    ' pictures of ' +
    w * scale +
    ' x ' +
    h * scale +
    ', ' +
    n +
    ' of them drawn, ' +
    ((Date.now() - t0) / 1000).toFixed(1) +
    ' s: ' +
    out +
    (bad ? '   ' + bad + ' ERRORS' : ''),
);
process.exit(bad ? 1 : 0);
