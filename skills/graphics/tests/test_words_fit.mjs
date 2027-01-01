// Does words_fit find built-in faults, and is it silent on a page without one?
//
//   python kit.py test test_words_fit          about 15 s, processor only; must end with ALL RIGHT

// kit: runs=node needs=node-modules

import { spawnSync } from 'node:child_process';
import { rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { temp } from '../../../lib/moviekit.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)),
  d = temp('test_words_fit'),
  look = (page, ...more) => spawnSync(process.execPath, [path.join(here, '../scripts/words_fit.mjs'), path.join(d, page), ...more], { encoding: 'utf8' });
const page = (body, at) => `<!doctype html><style>body{margin:0;background:#123;color:#fff;font:60px sans-serif}div,canvas{position:absolute}</style>${body}
<script>const on = (id, a, b, t) => document.getElementById(id).style.opacity = t >= a && t < b ? 1 : 0;
window.at = t => { ${at} }; window.READY = true;</script>`;
writeFileSync(
  path.join(d, 'good.html'),
  page(
    '<div id="a" style="left:200px;top:200px">Ice is <b>lighter</b> than water</div><div id="b" style="left:200px;top:400px;font-size:40px">it floats</div><canvas id="c" width="960" height="540" style="left:0;top:0;width:1920px;height:1080px"></canvas>',
    `on("a", 1, 6, t); on("b", 2, 6, t); const c = document.getElementById("c").getContext("2d"); c.clearRect(0, 0, 960, 540);
     c.fillStyle = "#fff"; c.font = "30px sans-serif"; if (t > 3) { c.shadowBlur = 3; c.fillText("nine percent", 100, 400); c.fillText("nine percent", 101, 401); }`,
  ),
);
writeFileSync(
  path.join(d, 'bad.html'),
  page(
    `<div id="a" style="left:1700px;top:200px;white-space:nowrap">leaves the picture</div><div id="b" style="left:200px;top:400px">lies under</div><div id="c" style="left:220px;top:410px">lies over it</div>
     <div id="e" style="left:200px;top:700px;font-size:14px">tiny print</div><div id="f" style="left:200px;top:850px">seven words which nobody can read here</div><div id="h" style="left:900px;top:600px;opacity:.1">hardly seen</div>
     <canvas id="k" width="960" height="540" style="left:0;top:0;width:1920px;height:1080px"></canvas>`,
    `on("f", 3, 4, t); const c = document.getElementById("k").getContext("2d"); c.clearRect(0, 0, 960, 540); c.fillStyle = "#fff"; c.font = "30px sans-serif"; c.save(); c.translate(-60, 0); c.fillText("drawn too far left", 20, 300); c.restore();`,
  ),
);
writeFileSync(path.join(d, 'none.html'), page('<div style="left:0;top:0;width:200px;height:200px;background:red"></div>', ''));
writeFileSync(path.join(d, 'upright.html'), page('<div style="left:100px;top:900px">in the middle</div><div style="left:100px;top:1700px">under the buttons</div>', ''));
let wrong = 0;
const test = (name, right) => {
  if (!right) wrong++;
  console.log(`TEST ${right ? 'ok ' : 'BAD'} ${name}`);
};
const g = look('good.html', '--seconds', '7');
test('a right page (HTML, parted into spans, and canvas): no finding', g.status === 0 && g.stdout.includes('0 findings') && g.stdout.includes('3 different texts'));
const b = look('bad.html', '--seconds', '6').stdout,
  has = (kind, word) => b.split('\n').some(l => l.startsWith(kind) && l.includes(word));
test('CUT: HTML', has('CUT', 'leaves the picture'));
test('CUT: canvas with a moved ground', has('CUT', 'drawn too far left'));
test('OVER', has('OVER', 'lies under'));
test('SMALL', has('SMALL', 'tiny print'));
test('SHORT', has('SHORT', 'seven words'));
test('what is hardly seen is not judged', !b.includes('hardly seen'));
test('nothing else is named', b.split('\n').filter(l => /^(CUT|OVER|SMALL|SHORT|BUTTONS)/.test(l)).length === 5);
const n = look('none.html', '--seconds', '1');
test('a page without any text says so', n.status === 1 && n.stdout.includes('NOTHING'));
const u = look('upright.html', '--seconds', '1', '--size', '1080x1920').stdout;
test('BUTTONS in an upright film', u.includes('under the buttons') && !/BUTTONS.*in the middle/.test(u));
if (wrong) console.log(g.stdout + g.stderr + b + u);
else rmSync(d, { recursive: true, force: true });
console.log(wrong ? `WRONG: ${wrong} points` : 'ALL RIGHT');
process.exit(wrong ? 1 : 0);
