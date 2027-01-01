// Packs a page script and everything it imports (Three.js) into one file that runs without internet.
//
//   python kit.py run build PAGE.js               writes PAGE.bundle.js beside it
//   python kit.py run build PAGE.js OUT.js        writes OUT.js
//   python kit.py run build                       the viewer of walk.py (skill start): src/walk.js -> walk.bundle.js in the scratch folder
//
// In PAGE.js:  import * as THREE from 'three';                 also 'three/webgpu', 'three/tsl', 'three/addons/...'
//              import { picture } from 'studio/picture.js';    studio = skills/browser/scripts/src: picture.js, picture_gpu.js, wander.js
// In the page: <canvas></canvas><script src="PAGE.bundle.js"></script>        a whole example: examples/still_life.js and still_life.html
//
// The licence notes of the packages stay in the finished file. Takes half a second. A wrong import name stops it with file and line.

// kit: runs=node needs=node-modules card=no test=test_frames from=three,esbuild

import { existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { need, store, temp } from '../../../lib/moviekit.mjs';

const { build } = need('esbuild');
const here = path.dirname(fileURLToPath(import.meta.url)),
  [page, to] = process.argv.slice(2);
// a path like src/walk.js is looked for where the command was given, then beside this file
const src = !page ? path.join(here, 'src/walk.js') : existsSync(page) ? path.resolve(page) : path.join(here, page);
const out = to
  ? path.resolve(to)
  : page
    ? src.replace(/\.m?js$/, '') + '.bundle.js'
    : path.join(temp('browser'), 'walk.bundle.js');
if (!existsSync(src)) {
  console.error('BUILD there is no', page);
  process.exit(1);
}
try {
  await build({
    entryPoints: [src],
    bundle: true,
    minify: true,
    format: 'iife',
    outfile: out,
    legalComments: 'inline',
    logLevel: 'info',
    nodePaths: [store('node-modules') + '/node_modules'],
    alias: { studio: path.join(here, 'src') },
  });
} catch {
  process.exit(1); // esbuild has said what is wrong, with file and line
}
console.log('BUILD', out.replaceAll('\\', '/'));
