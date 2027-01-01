// Makes a map that moves: from the whole globe to one place, lands that take colour, ways that grow, names at their place.
//
//   python kit.py run map_film SCENE.json OUT.mp4                         1920x1080, 30 pictures a second
//   python kit.py run map_film SCENE.json OUT.mp4 --size 1080x1920        the same upright
//   python kit.py run map_film SCENE.json OUT.png --at 3.5                one picture
//   python kit.py run map_film --lands                                    the names of all lands
//
//   --detail 110|50|10      how fine the coasts are; without it: by how near the camera comes
//   --world WORLD.json      outlines of your own, GeoJSON or TopoJSON (districts, old borders)
//
// SCENE.json:
//
//   { "seconds": 8,
//     "camera": [{ "t": 0, "at": [-20, 30], "wide": 13500 }, { "t": 4, "place": "Iceland", "over": 3 }],
//     "lands":  [{ "name": "Iceland", "from": 3.5, "colour": "#d9572b" }],
//     "ways":   [{ "from": [-0.1, 51.5], "to": [-21.9, 64.1], "start": 1, "end": 4 }],
//     "places": [{ "at": [-21.9, 64.1], "name": "Reykjavik", "from": 4.2, "side": "right" }],
//     "words":  [{ "text": "Half-way to America", "from": 5, "to": 8 }],
//     "note":   "Borders: Natural Earth",
//     "look":   { "sea": "#b9d3dd", "land": "#f0ebdd", "line": "#8d9a92", "ink": "#16324a", "space": "#0d1b26" } }
//
//   at = degrees east, degrees north (west and south are negative: the usual mistake is to change them round)
//   wide = kilometres across the picture; a land without "wide" fills two thirds of it; over = seconds of the flight, before it the camera stands
//
// The lands come from world-atlas (Natural Earth, public domain; python kit.py get world-atlas, 8 MB). Borders are disputed in many places, and every source
// takes a side: say on the map whose borders they are, and look at them before a film about such a place.
//
// It names places that are not seen when their name appears, and lands it does not know. Measured: 1920x1080 .26 s a picture, processor only.
// Let a long way grow while the picture is still wide, and fly afterwards: the camera is quicker than the line.

// kit: runs=node needs=node-modules,world-atlas card=no test=test_map_film from=mapcast

// A map film out of one list, flights between lands, the note whose borders are shown: idea of mapcast by 21prnv (MIT). Own code.

import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { store, temp } from '../../../lib/moviekit.mjs';
import { Globe } from '../../browser/scripts/src/globe.js';

const a = process.argv.slice(2),
  opt = (n, d) => {
    const i = a.indexOf(n);
    return i < 0 ? d : a[i + 1];
  },
  stop = text => {
    console.error('WRONG ' + text);
    process.exit(1);
  };
if (a[0] === '--lands') {
  const T = JSON.parse(readFileSync(store('world-atlas', 'countries-50m.json'), 'utf8'));
  console.log(T.objects.countries.geometries.map(g => g.properties.name).sort().join(', '));
  process.exit(0);
}
if (a.length < 2 || a[0].startsWith('--') || a[1].startsWith('--')) {
  console.error('map_film SCENE.json OUT.mp4    (python kit.py show map_film)');
  process.exit(2);
}
for (const f of [a[0], opt('--world')]) if (f && !existsSync(f)) stop('there is no ' + f);
const S = JSON.parse(readFileSync(a[0], 'utf8')),
  near = Math.min(...(S.camera || []).map(c => c.wide || 1500)),
  fine = opt('--detail', near > 6000 ? '110' : near > 700 ? '50' : '10'),
  world = JSON.parse(readFileSync(opt('--world') || store('world-atlas', `countries-${fine}m.json`), 'utf8')),
  [W, H] = opt('--size', '1920x1080').split('x').map(Number),
  fps = +opt('--fps', 30),
  PW = W >= H ? 1920 : 1080,
  PH = Math.round((PW * H) / W),
  G = new Globe(world),
  box = { x: PW / 2, y: PH / 2, across: PW };
if (!(S.seconds > 0) || !S.camera || !S.camera.length) stop('the scene needs "seconds" and "camera"');
const right = (p, what) => {
  if (!Array.isArray(p) || Math.abs(p[0]) > 180 || Math.abs(p[1]) > 90) stop(`${what}: [east, north] in degrees, not ${JSON.stringify(p)}`);
};
S.camera.forEach(c => c.at && right(c.at, 'camera'));
(S.ways || []).forEach(w => (right(w.from, 'way'), right(w.to, 'way')));
try {
  (S.lands || []).forEach(l => G.land(l.name));
  G.fly(S.camera, 0);
} catch (e) {
  stop(e.message);
}
for (const p of S.places || []) {
  right(p.at, p.name);
  const t = (p.from || 0) + 0.5,
    [x, y, front] = G.spot(G.fly(S.camera, t), p.at, box);
  if (!front || x < 0 || x > PW || y < 0 || y > PH) console.log(`LOOK ${p.name} is not in the picture at ${t.toFixed(1)} s, when its name appears`);
}
const d = temp('map_film_' + process.pid),
  tools = path.join(path.dirname(fileURLToPath(import.meta.url)), '../../browser/scripts');
for (const f of ['flat.js', 'globe.js']) copyFileSync(path.join(tools, 'src', f), path.join(d, f));
writeFileSync(path.join(d, 'world.json'), JSON.stringify(world));
writeFileSync(
  path.join(d, 'index.html'),
  `<!doctype html><meta charset="utf-8"><body style="margin:0"><canvas></canvas><script type="module">
import { picture2d, ramp } from './flat.js';
import { Globe } from './globe.js';
const S = ${JSON.stringify(S).replace(/</g, '\\u003c')}, W = ${PW}, H = ${PH}, box = { x: W / 2, y: H / 2, across: W };
const G = new Globe(await (await fetch('world.json')).json());
const L = { sea: '#b9d3dd', land: '#f0ebdd', line: '#8d9a92', ink: '#16324a', accent: '#d9572b', space: '#0d1b26', ...S.look };
const mix = (a, b, u) => { const q = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), A = q(a), B = q(b); return 'rgb(' + A.map((v, i) => Math.round(v + (B[i] - v) * u)).join(',') + ')'; };
const letters = (c, text, x, y, size, a, side, ground) => { if (a <= 0) return; c.save(); c.globalAlpha = a; c.font = '700 ' + size + 'px "Segoe UI", "Helvetica Neue", Arial, sans-serif'; c.textAlign = side;
  c.lineJoin = 'round'; c.lineWidth = size * .22; c.strokeStyle = ground; c.strokeText(text, x, y); c.fillStyle = L.ink; c.fillText(text, x, y); c.restore(); };
function draw(c, t) {
  const v = G.fly(S.camera, t), fills = {}, small = Math.min(W, H);
  for (const l of S.lands || []) { const u = ramp(l.from || 0, (l.from || 0) + .6, t) * (l.to ? 1 - ramp(l.to - .4, l.to, t) : 1); if (u > 0) fills[l.name] = mix(L.land, l.colour || L.accent, u); }
  G.draw(c, v, box, { sea: L.sea, land: L.land, line: L.line, width: small * .0012, fills, space: L.space });
  for (const w of S.ways || []) { const e = G.route(c, v, box, w.from, w.to, ramp(w.start || 0, w.end || 1, t), { colour: w.colour || L.accent, width: small * .006, lift: w.lift || 0 });
    if (e && t < (w.end || 1) + .3) { c.fillStyle = w.colour || L.accent; c.beginPath(); c.arc(...e, small * .009, 0, 7); c.fill(); } }
  for (const p of S.places || []) { const u = ramp(p.from || 0, (p.from || 0) + .35, t) * (p.to ? 1 - ramp(p.to - .3, p.to, t) : 1), [x, y, front] = G.spot(v, p.at, box); if (!front || u <= 0) continue;
    c.globalAlpha = u; c.fillStyle = L.ink; c.strokeStyle = '#fff'; c.lineWidth = small * .003; c.beginPath(); c.arc(x, y, small * .008, 0, 7); c.fill(); c.stroke(); c.globalAlpha = 1;
    const side = p.side || 'right', gap = small * .018, size = small * .038; letters(c, p.name, side === 'left' ? x - gap : side === 'right' ? x + gap : x, side === 'above' ? y - gap : side === 'below' ? y + gap + size * .75 : y + size * .34, size, u, side === 'left' ? 'right' : side === 'right' ? 'left' : 'center', L.land); }
  for (const w of S.words || []) { const size = small * .062, y = H > W ? H * .2 : H * .12, u = ramp(w.from, w.from + .35, t) * (1 - ramp(w.to - .25, w.to, t)); w.text.split('|').forEach((q, i) => letters(c, q, W / 2, y + i * size * 1.15, size, u, 'center', L.land)); }
  if (S.note) { c.font = small * .02 + 'px "Segoe UI", Arial, sans-serif'; c.globalAlpha = .8; c.fillStyle = L.ink; c.textAlign = 'left'; c.lineWidth = 4; c.strokeStyle = L.land; const y = H > W ? H * .77 : H * .965; c.strokeText(S.note, W * .025, y); c.fillText(S.note, W * .025, y); c.globalAlpha = 1; }
}
picture2d({ width: W, height: H, draw });
window.READY = true;
</script>`,
);
const out = path.resolve(a[1]),
  one = /\.png$/i.test(out),
  f = Math.round(+opt('--at', 0) * fps) + 1;
mkdirSync(path.dirname(out), { recursive: true });
const r = spawnSync(process.execPath, [path.join(tools, 'frames.mjs'), path.join(d, 'index.html'), one ? path.join(d, 'one') : out, '--size', `${W}x${H}`, '--fps', String(fps), '--looks', '6', '--shutter', '0.25', '--from', String(one ? f : 1), '--to', String(one ? f : Math.round(S.seconds * fps))], { stdio: 'inherit' });
if (one && !r.status) {
  rmSync(out, { force: true });
  const from = path.join(d, 'one', readdirSync(path.join(d, 'one'))[0]);
  writeFileSync(out, readFileSync(from));
}
rmSync(d, { recursive: true, force: true });
process.exit(r.status);
