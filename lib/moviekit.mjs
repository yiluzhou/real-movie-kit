// The same as moviekit.py for the tools that run in Node: where the kit, the store, programs and packages are, and an invisible Chrome.
//
//   import { store, tool, python, temp, need, launch, serve } from '../../../lib/moviekit.mjs';
//   const { chromium } = need('playwright-core');            a package out of the store (python kit.py get node-modules)
//   const b = await launch('soft');                          soft = drawn by the processor, low = the small chip of the processor, card = the NVIDIA card

import { createRequire } from 'node:module';
import { createReadStream, existsSync, mkdirSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { homedir } from 'node:os';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const slash = p => p.replaceAll('\\', '/');
const json = p => {
  try {
    return JSON.parse(readFileSync(p, 'utf8'));
  } catch {
    return {};
  }
};

export const ROOT = slash(path.dirname(path.dirname(fileURLToPath(import.meta.url))));
const HOME = slash(homedir()),
  WIN = process.platform === 'win32',
  PLUGIN = ROOT.includes('/.claude/');
const own = process.env.MOVIEKIT_SETTINGS,
  here = ROOT + '/settings.local.json',
  there = HOME + '/.real-movie-kit/settings.json';
const SETTINGS = json(own || (existsSync(here) || (!existsSync(there) && !PLUGIN) ? here : there));
export const STORE = slash(path.resolve(process.env.MOVIEKIT_STORE || SETTINGS.store || (PLUGIN ? HOME + '/real-movie-store' : ROOT + '/store')));
const ITEMS = Object.fromEntries((json(ROOT + '/setup/downloads.json').items || []).map(d => [d.id, d]));

function missing(name) {
  const d = ITEMS[name] || {};
  return new Error(
    `${d.name || name} is not on this computer.\n  what it is: ${d.what || ''}\n  size: ${d.size || '?'}    licence: ${d.licence || '?'}\n  Ask the user, then run:  python "${ROOT}/kit.py" get ${name} --yes`,
  );
}

/** the folder or file of one download */
export function store(name, ...inside) {
  const p = [SETTINGS.items?.[name] || STORE + '/' + (ITEMS[name]?.folder || name), ...inside].join('/');
  if (!existsSync(p)) throw missing(name);
  return p;
}

/** a scratch folder on the drive of the store */
export function temp(...inside) {
  const p = [STORE, 'temp', ...inside].join('/');
  mkdirSync(p, { recursive: true });
  return p;
}

/** the interpreter of one Python environment of the kit */
export function python(env = 'base') {
  const p = SETTINGS.python?.[env] || `${STORE}/env/${env}/${WIN ? 'Scripts/python.exe' : 'bin/python'}`;
  if (!existsSync(p)) throw missing('env-' + env);
  return p;
}

/** the path of a program; ffmpeg also out of the basic Python environment */
export function tool(name) {
  const p = process.env['MOVIEKIT_' + name.toUpperCase()] || SETTINGS.programs?.[name];
  if (p && existsSync(p)) return p;
  if (name === 'ffmpeg') {
    const lib = `${STORE}/env/base/${WIN ? 'Lib' : 'lib'}`;
    for (const d of WIN ? [lib] : existsSync(lib) ? readdirSync(lib).map(q => lib + '/' + q) : []) {
      const b = d + '/site-packages/imageio_ffmpeg/binaries';
      const f = existsSync(b) && readdirSync(b).find(q => q.startsWith('ffmpeg'));
      if (f) return b + '/' + f;
    }
  }
  return name;
}

/** a Node package out of the store */
export function need(name) {
  return createRequire(store('node-modules') + '/node_modules/x.js')(name);
}

/** Chrome, Edge or Chromium of this computer */
export function chrome() {
  const list = [
    process.env.MOVIEKIT_CHROME,
    SETTINGS.programs?.chrome,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ];
  const p = list.find(q => q && existsSync(q));
  if (!p) throw new Error('no Chrome, Edge or Chromium found. Install one, or: python kit.py use chrome PATH');
  return p;
}

export const FLAGS = {
  soft: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-gpu-compositing'],
  low: ['--force_low_power_gpu', ...(WIN ? ['--use-angle=d3d11'] : [])],
  card: ['--force_high_performance_gpu', ...(WIN ? ['--use-angle=d3d11'] : [])],
};

/** an invisible browser; gpu: soft, low or card */
export function launch(gpu = 'soft', more = []) {
  return need('playwright-core').chromium.launch({ executablePath: chrome(), headless: true, args: [...FLAGS[gpu], ...more] });
}

/** a page that loads other files needs a small server: only for this computer, ends with the program; root: the folder that "/" means.
 *  PAGE.html?word=1 hands "?word=1" on to the page */
export function serve(file, root) {
  let ask = '';
  if (!existsSync(file) && file.includes('?')) [file, ask] = [file.slice(0, file.indexOf('?')), file.slice(file.indexOf('?'))];
  const dir = path.resolve(root || path.dirname(path.resolve(file))),
    inside = path.relative(dir, path.resolve(file));
  if (inside.startsWith('..') || path.isAbsolute(inside)) throw new Error(`${file} does not lie inside ${dir}`);
  const kind = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm', '.css': 'text/css', '.svg': 'image/svg+xml' };
  return new Promise(done => {
    const s = http.createServer((q, r) => {
      const f = path.join(dir, decodeURIComponent(new URL(q.url, 'http://x').pathname));
      if (q.url === '/favicon.ico') {
        r.writeHead(204);                              // browsers ask for it by themselves: no fault of the page
        r.end();
        return;
      }
      if (!(f + path.sep).startsWith(dir.endsWith(path.sep) ? dir : dir + path.sep) || !existsSync(f) || statSync(f).isDirectory()) {
        r.writeHead(404);
        r.end();
        return;
      }
      r.writeHead(200, { 'content-type': kind[path.extname(f)] || 'application/octet-stream' });
      createReadStream(f).pipe(r);
    });
    s.listen(0, '127.0.0.1', () => {
      s.unref();
      done('http://127.0.0.1:' + s.address().port + '/' + slash(inside).split('/').map(encodeURIComponent).join('/') + ask);
    });
  });
}

/** puts a page to one second of its film, whichever of the usual ways it offers: PICTURE, at, seekTo, film.frame. Runs inside the page */
export const SEEK = async t => {
  const f = window.at || window.seekTo || (window.film && window.film.frame && window.film.frame.bind(window.film));
  if (f) await f(t);
  else if (window.PICTURE) await window.PICTURE(t * 24 + 1, 24, 1, 0);
  for (const a of document.getAnimations()) {
    a.pause();
    a.currentTime = 1000 * t;
  }
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
};

/** waits until a page can be filmed: READY = true, or the promise film.ready; then its fonts. Runs inside the page */
export const WAIT = async limit => {
  const end = Date.now() + limit;
  const able = () => window.READY === true || (window.film && window.film.frame);
  while (!able() && Date.now() < end) await new Promise(r => setTimeout(r, 50));
  if (!able()) throw new Error('the page never said window.READY = true');
  if (window.film && window.film.ready) await window.film.ready;
  await document.fonts.ready;
  return window.PICTURE ? 'picture' : window.at || window.seekTo || window.film ? 'page' : 'css';
};
