// Finds words in a graphics page that are cut off, lie over each other, are too small for a phone or stand too short to be read.
//
//   python kit.py run words_fit PAGE.html --seconds 20                             wide, 1920x1080
//   python kit.py run words_fit PAGE.html --seconds 20 --size 1920x1080,1080x1920  wide and upright
//   python kit.py run words_fit PAGE.html --seconds 20 --json OUT.json             every box of every moment
//
//   --size W x H         the size the page is laid out for; several with commas
//   --step 0.25          seconds between two looks
//   --small 3            least height of the letters (size of the font) in percent of the shorter side of the picture
//   --root FOLDER        the folder that "/" means for the page; PAGE.html?word=1 hands the words after ? on to it
//
// It goes through the film second by second and asks for every piece of text: where does it lie, how large, how visible? It sees text in
// HTML and SVG and everything written with fillText on a 2D canvas; letters inside pictures and inside Three.js it cannot see.
// What it says:
//   CUT       a word leaves the picture, or comes nearer to the edge than 2 %
//   BUTTONS   upright only: a word lies where the apps have their buttons (top 15 %, bottom 22 %, right 15 %)
//   OVER      two texts cover each other by more than a fifth of the smaller one
//   SMALL     letters below --small
//   SHORT     a text is gone before one can read it (.5 s + .3 s a word)
// A text that is less than half visible is not judged. Text that only passes by on purpose (rain of numbers) is named too: look, then decide.
// Exit code 1 when something was found. Ten seconds of film: about 5 s.

// kit: runs=node needs=node-modules card=no test=test_words_fit from=explainer-video

// The thought of testing the boxes of all words in both shapes before a render: explainer-video by doorlessai (MIT). Own code.

import { writeFileSync } from 'node:fs';
import { launch, SEEK, serve, WAIT } from '../../../lib/moviekit.mjs';

const a = process.argv.slice(2),
  opt = (n, d) => {
    const i = a.indexOf(n);
    return i < 0 ? d : a[i + 1];
  };
if (!a.length || a[0].startsWith('--') || !(+opt('--seconds') > 0)) {
  console.error('words_fit PAGE.html --seconds 20 [--size 1920x1080,1080x1920] ...    (python kit.py show words_fit)');
  process.exit(2);
}
const seconds = +opt('--seconds'),
  step = +opt('--step', 0.25),
  small = +opt('--small', 3) / 100;

// written on a canvas: every call is noted with its box in pixels of the canvas
function listen() {
  window.WRITTEN = [];
  const C = CanvasRenderingContext2D.prototype,
    wipe = C.fillRect;
  const note = kind => {
    const old = C[kind];
    C[kind] = function (text, x, y, most) {
      const m = this.measureText(text),
        q = this.getTransform(),
        w = most && m.width > most ? most / m.width : 1;
      const P = [
        [x - m.actualBoundingBoxLeft * w, y - m.actualBoundingBoxAscent],
        [x + m.actualBoundingBoxRight * w, y - m.actualBoundingBoxAscent],
        [x + m.actualBoundingBoxRight * w, y + m.actualBoundingBoxDescent],
        [x - m.actualBoundingBoxLeft * w, y + m.actualBoundingBoxDescent],
      ].map(([u, v]) => [q.a * u + q.c * v + q.e, q.b * u + q.d * v + q.f]);
      const px = +(/([\d.]+)px/.exec(this.font) || [0, 10])[1] * Math.hypot(q.c, q.d);
      const clear = typeof this.fillStyle === 'string' && /^rgba\(.*, *([\d.]+)\)$/.exec(this.fillStyle);
      if (String(text).trim()) {
        window.WRITTEN.push({ canvas: this.canvas, text: String(text), P, px, seen: this.globalAlpha * (clear ? +clear[1] : 1) });
      }
      return old.apply(this, arguments);
    };
  };
  note('fillText');
  C.fillRect = function (x, y, w, h) {
    // a ground drawn over the whole canvas wipes out what was written before
    const q = this.getTransform();
    if (this.globalAlpha === 1 && Math.abs(w * q.a) >= this.canvas.width * 0.99 && Math.abs(h * q.d) >= this.canvas.height * 0.99) {
      window.WRITTEN = window.WRITTEN.filter(e => e.canvas !== this.canvas);
    }
    return wipe.apply(this, arguments);
  };
}

function boxes() {
  const out = [];
  const seenOf = e => {
    let v = 1;
    for (let q = e; q && q.nodeType === 1; q = q.parentElement) {
      const s = getComputedStyle(q);
      if (s.display === 'none' || s.visibility === 'hidden') return 0;
      v *= +s.opacity;
    }
    const s = getComputedStyle(e),
      c = /rgba\(.*, *([\d.]+)\)/.exec(e instanceof SVGElement ? s.fill : s.color);
    return v * (c ? +c[1] : 1);
  };
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const blocks = new Map();
  while (walk.nextNode()) {
    const n = walk.currentNode,
      e = n.parentElement;
    if (!n.textContent.trim() || /^(SCRIPT|STYLE|NOSCRIPT|TITLE|TEMPLATE)$/i.test(e.tagName)) continue;
    const seen = seenOf(e),
      r = document.createRange();
    r.selectNodeContents(n);
    // the words of one sentence may be parted into spans: they belong to the block around them
    let b = e;
    while (b.parentElement && /^inline/.test(getComputedStyle(b).display)) b = b.parentElement;
    if (e instanceof SVGElement) b = e.closest('text') || e;
    const own = e.getBoundingClientRect(),
      grow = e.offsetHeight ? own.height / e.offsetHeight : e.getScreenCTM ? Math.hypot(e.getScreenCTM().c, e.getScreenCTM().d) : 1;
    const px = parseFloat(getComputedStyle(e).fontSize) * (grow || 1);
    for (const q of r.getClientRects()) {
      if (!q.width) continue;
      const pad = e instanceof SVGElement ? 0 : Math.max(0, (q.height - px) / 2);
      const part = { text: n.textContent.trim(), seen, px, box: [q.left, q.top + pad, q.right, q.bottom - pad] };
      if (!blocks.has(b)) blocks.set(b, []);
      blocks.get(b).push(part);
    }
  }
  for (const parts of blocks.values()) {
    const text = [...new Set(parts.map(p => p.text))].join(' ').replace(/\s+/g, ' ');
    const show = parts.filter(p => p.seen > 0.02);
    if (!show.length) continue;
    out.push({
      text,
      seen: Math.max(...show.map(p => p.seen)),
      px: Math.min(...show.map(p => p.px)),
      box: [Math.min(...show.map(p => p.box[0])), Math.min(...show.map(p => p.box[1])), Math.max(...show.map(p => p.box[2])), Math.max(...show.map(p => p.box[3]))],
      parts: show.map(p => p.box),
    });
  }
  for (const w of window.WRITTEN) {
    if (!w.canvas.isConnected) continue;
    const r = w.canvas.getBoundingClientRect(),
      kx = r.width / w.canvas.width,
      ky = r.height / w.canvas.height,
      X = w.P.map(p => r.left + p[0] * kx),
      Y = w.P.map(p => r.top + p[1] * ky),
      box = [Math.min(...X), Math.min(...Y), Math.max(...X), Math.max(...Y)];
    const seen = w.seen * seenOf(w.canvas);
    if (seen > 0.02) out.push({ text: w.text, seen, px: w.px * ky, box, parts: [box] });
  }
  return out;
}

const over = (p, q) => {
  // share of the smaller text that is covered
  let both = 0;
  const area = L => L.reduce((s, b) => s + (b[2] - b[0]) * (b[3] - b[1]), 0);
  for (const a of p) {
    for (const b of q) both += Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  }
  return both / Math.max(1, Math.min(area(p), area(q)));
};

const b = await launch('soft'),
  address = await serve(a[0], opt('--root')),
  all = {};
let found = 0;
for (const size of opt('--size', '1920x1080').split(',')) {
  const [W, H] = size.split('x').map(Number),
    upright = H > W,
    p = await b.newPage({ viewport: { width: W, height: H } }),
    seen = new Map(),
    life = new Map(),
    moments = [];
  let broken = 0;
  p.on('pageerror', e => {
    broken++;
    console.log('ERROR', e.message);
  });
  await p.addInitScript(
    ([w, h]) => {
      window.SIZE = [w, h];
    },
    [W, H],
  );
  await p.addInitScript(listen);
  await p.goto(address);
  await p.evaluate(WAIT, 30000);
  const say = (kind, t, key, text) => {
    const k = kind + '|' + key.replace(/\d+/g, '#');              // a clock or a number that counts is one text
    if (!seen.has(k)) seen.set(k, { kind, from: t, text });
    seen.get(k).to = t;
  };
  let texts = 0;
  for (let t = 0; t <= seconds - step / 2 + 1e-9; t += step) {
    await p.evaluate(() => {
      window.WRITTEN = [];
    });
    await p.evaluate(SEEK, t);
    const L = (await p.evaluate(boxes)).filter(e => e.seen >= 0.5);
    moments.push({ t, texts: L });
    texts += L.length;
    for (const e of L) {
      const name = `"${e.text.slice(0, 50)}"`,
        [x0, y0, x1, y1] = e.box,
        edge = 0.02;
      life.set(e.text, [...(life.get(e.text) || []), t]);
      if (x0 < edge * W || x1 > (1 - edge) * W || y0 < edge * H || y1 > (1 - edge) * H) {
        const out = x0 < 0 || x1 > W || y0 < 0 || y1 > H;
        say('CUT', t, e.text, `${name} ${out ? 'leaves the picture' : 'is nearer than 2 % to the edge'}: ${e.box.map(Math.round).join(', ')}`);
      } else if (upright && (y0 < 0.15 * H || y1 > 0.78 * H || x1 > 0.85 * W)) {
        const where = [y0 < 0.15 * H && 'top', y1 > 0.78 * H && 'bottom', x1 > 0.85 * W && 'right'].filter(Boolean).join(' and ');
        say('BUTTONS', t, e.text, `${name} lies under the buttons of the apps (${where})`);
      }
      if (e.px < small * Math.min(W, H) * 0.995) {
        say('SMALL', t, e.text, `${name}: ${((100 * e.px) / Math.min(W, H)).toFixed(1)} % of the shorter side`);
      }
    }
    for (let i = 0; i < L.length; i++) {
      for (let j = i + 1; j < L.length; j++) {
        // a shadow or a rim written as the same word in nearly the same place is no fault
        if (L[i].text === L[j].text && Math.hypot(L[i].box[0] - L[j].box[0], L[i].box[1] - L[j].box[1]) < 0.3 * L[i].px) continue;
        const k = over(L[i].parts, L[j].parts);
        if (k > 0.2) say('OVER', t, L[i].text + '|' + L[j].text, `"${L[i].text.slice(0, 30)}" and "${L[j].text.slice(0, 30)}" cover each other (${Math.round(100 * k)} %)`);
      }
    }
  }
  // one life of a text: looks without a hole; numbers that count are one text
  for (const [text, T] of life) {
    if (/^[\d\s.,:/%+$€£-]+$/.test(text)) continue;
    const words = text.split(/\s+/).length,
      need = 0.5 + 0.3 * words;
    let from = T[0];
    for (let i = 1; i <= T.length; i++) {
      if (i < T.length && T[i] - T[i - 1] < 1.5 * step) continue;
      const long = T[i - 1] - from + step;
      const whole = from > 0 && T[i - 1] < seconds - 1.5 * step;
      if (whole && long + step / 2 < need) say('SHORT', from, text, `"${text.slice(0, 50)}" stands ${long.toFixed(1)} s, ${words} words need ${need.toFixed(1)} s`);
      from = T[i];
    }
  }
  const F = [...seen.values()].sort((x, y) => x.from - y.from);
  found += F.length + broken;
  for (const f of F) console.log(`${f.kind.padEnd(8)}${f.from.toFixed(2)}${f.to > f.from ? '-' + f.to.toFixed(2) : ''} s  ${f.text}`);
  if (!texts) {
    console.log('NOTHING  no text seen at all: is it inside pictures or Three.js, or does the page not obey the seconds?');
    found++;
  }
  console.log(`WORDS    ${size}: ${moments.length} looks, ${life.size} different texts, ${F.length} findings`);
  all[size] = { findings: F, moments };
  await p.close();
}
await b.close();
if (opt('--json')) writeFileSync(opt('--json'), JSON.stringify(all));
process.exit(found ? 1 : 0);
