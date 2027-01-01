// Does page_look.mjs bring back a picture and an answer, and are the shadows "along both planes" as good as the example says?
//
//   python kit.py test test_page_look          about 10 s, drawn by the processor; must end with ALL RIGHT
//
// Opens examples/shadow_two_planes.html, which compares seven kinds of shadow pictures with exactly traced sunlight.

// kit: runs=node needs=node-modules

import { execFileSync } from 'node:child_process';
import { readFileSync, rmSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { temp } from '../../../lib/moviekit.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)),
  d = temp('test_page_look'),
  out = path.join(d, 'shadows.png');
const said = execFileSync(
  process.execPath,
  [
    path.join(here, '../scripts/page_look.mjs'),
    path.join(here, '../examples/shadow_two_planes.html'),
    out,
    '--size',
    '1744x1030',
    '--js',
    'RESULT',
  ],
  { encoding: 'utf8' },
);
const R = JSON.parse((said.match(/answer (\[.*\])/) || [0, '[]'])[1]),
  worst = m => R.filter(r => r.method === m).reduce((w, r) => [Math.max(w[0], r.false_shadow), Math.max(w[1], r.light_leak)], [0, 0]);
let good = R.length === 42;
const check = (name, ok, what) => {
  good &&= ok;
  console.log(`TEST ${ok ? 'ok ' : 'BAD'} ${name}: ${what}`);
};
check('the page answers', R.length === 42, `${R.length} of 42 results`);
const head = readFileSync(out);
check('the picture has the size asked for', head.readUInt32BE(16) === 1744 && head.readUInt32BE(20) === 1030, `${head.length} bytes`);
for (const m of new Set(R.map(r => r.method))) {
  const [dark, lit] = worst(m);
  console.log(`      ${m}: worst scene ${dark} % falsely dark, ${lit} % falsely lit`);
}
const [dark, lit] = worst('both planes, tolerance from the raster');
check('shadows along both planes', dark < 0.1 && lit < 0.1, `${dark} % and ${lit} % wrong in the worst scene`);
check('a fixed bias fails somewhere', worst('bias .0005')[0] > 50 && worst('bias .01')[1] > 50, 'too small and too large');
if (good) rmSync(d, { recursive: true, force: true });
console.log(good ? 'ALL RIGHT' : 'WRONG: see ' + d);
process.exit(good ? 0 : 1);
