// Do places on the map lie where the formulas say, do lands take colour, do ways grow over the shortest line?
//
//   python kit.py test test_map_film          about 10 s, processor only; must end with ALL RIGHT

// kit: runs=node needs=node-modules

import { execFileSync, spawnSync } from 'node:child_process';
import { rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { python, temp } from '../../../lib/moviekit.mjs';
import { between, far, Globe } from '../../browser/scripts/src/globe.js';

const here = path.dirname(fileURLToPath(import.meta.url)),
  d = temp('test_map_film');
let wrong = 0;
const test = (name, good, more = '') => {
  if (!good) wrong++;
  console.log(`TEST ${good ? 'ok ' : 'BAD'} ${name}  ${more}`);
};
const box = (w, s, e, n) => [[[w, s], [e, s], [e, n], [w, n], [w, s]]];
const world = {
  type: 'FeatureCollection',
  features: [
    { properties: { name: 'Squareland' }, geometry: { type: 'Polygon', coordinates: box(-10, 40, 10, 50) } },
    { properties: { name: 'Far Side' }, geometry: { type: 'Polygon', coordinates: box(170, -10, 179, 10) } },
    { properties: { name: 'Southland' }, geometry: { type: 'MultiPolygon', coordinates: [box(-10, -50, 10, -40), box(20, -45, 24, -40)] } },
  ],
};
const G = new Globe(world);
test('a quarter of the earth is 10,008 km', Math.abs(far([0, 0], [90, 0]) - 10007.6) < 1, far([0, 0], [90, 0]).toFixed(1));
const m = between([-60, 45], [60, 45], 0.5);
test('the shortest way bows towards the pole', Math.abs(m[0]) < 1e-9 && Math.abs(m[1] - Math.atan(1 / Math.cos(Math.PI / 3)) * (180 / Math.PI)) < 1e-6, m[1].toFixed(2));
const c = G.middle('squareland');
test('the middle of a land', Math.abs(c.at[0]) < 0.01 && Math.abs(c.at[1] - 45) < 1.2 && c.wide > 1700 && c.wide < 2100, JSON.stringify(c));
let said = '';
try {
  G.land('Squarelund');
} catch (e) {
  said = e.message;
}
test('an unknown land is named, with one like it', said.includes('squareland'));
const date = new Globe({ features: [{ properties: { name: 'D' }, geometry: { type: 'Polygon', coordinates: [[[170, 60], [-170, 60], [-170, 70], [170, 70], [170, 60]]] } }] });
test('a land over the line of the date is not led round the earth', Math.abs(Math.abs(date.middle('D').at[0]) - 180) < 0.01 && date.lands[0].parts[0][0].every(p => p[0] < 0), JSON.stringify(date.middle('D')));
const S = [{ t: 0, at: [0, 0], wide: 2000 }, { t: 4, at: [90, 0], wide: 1000, over: 3 }],
  W = Array.from({ length: 41 }, (_, i) => G.fly(S, i / 10));
test('the camera stands, goes up, comes down', W[9].at[0] < 1e-6 && Math.max(...W.map(w => w.wide)) > 8000 && Math.abs(W[40].wide - 1000) < 1e-6 && Math.abs(W[40].at[0] - 90) < 1e-6);
const topo = {
  type: 'Topology',
  transform: { scale: [0.1, 0.1], translate: [-10, 40] },
  arcs: [[[0, 0], [200, 0], [0, 100]], [[200, 100], [-200, 0], [0, -100]]],
  objects: { lands: { geometries: [{ type: 'Polygon', arcs: [[0, 1]], id: '7', properties: { name: 'T' } }, { type: 'Polygon', arcs: [[-2, -1]], id: '8', properties: {} }] } },
};
const t = new Globe(topo).middle('T');
test('TopoJSON gives the same land', Math.abs(t.at[0] - c.at[0]) < 0.01 && Math.abs(t.wide - c.wide) < 1);
// one real picture: the earth of 2 x 6371 km, across the whole width 16,000 km
const scene = {
  seconds: 4,
  camera: [{ t: 0, at: [0, 20], wide: 16000 }],
  lands: [{ name: 'Squareland', from: 0, colour: '#ff0000' }],
  ways: [{ from: [0, 20], to: [60, 20], start: 0, end: 2, colour: '#0000ff' }],
  look: { sea: '#004000', land: '#ffffff', line: '#808080', space: '#000000' },
  places: [{ at: [179, 0], name: 'Behind', from: 1 }],
};
writeFileSync(path.join(d, 'world.json'), JSON.stringify(world));
writeFileSync(path.join(d, 'scene.json'), JSON.stringify(scene));
const run = (...a) => spawnSync(process.execPath, [path.join(here, '../scripts/map_film.mjs'), ...a, '--world', path.join(d, 'world.json')], { encoding: 'utf8' });
const r = run(path.join(d, 'scene.json'), path.join(d, 'one.png'), '--at', '3');
test('it draws', r.status === 0, (r.stderr || '').slice(-200));
test('a name for a place that is not seen is named', r.stdout.includes('LOOK Behind'));
writeFileSync(
  path.join(d, 'm.py'),
  `
import cv2, numpy as np, sys, json
a = cv2.imread(sys.argv[1]).astype(int)
k = 6371.0088 * 1920 / 16000
b, g, r = a[..., 0], a[..., 1], a[..., 2]
def spot(lon, lat, la0=20.):
    lo, la, p = np.radians([lon, lat, la0])
    return 960 + k * np.cos(la) * np.sin(lo), 540 - k * (np.cos(p) * np.sin(la) - np.sin(p) * np.cos(la) * np.cos(lo))
def say(n, got, want, off):
    print('TEST %s %s: %.1f, should be %.1f' % ('ok ' if abs(got - want) <= off else 'BAD', n, got, want))
red = (r > 200) & (g < 60) & (b < 60)
y, x = np.nonzero(red)
say('red land, left corner', x.min(), spot(-10, 40)[0], 2)
say('red land, upper side in the middle', y[abs(x - 960) < 2].min(), spot(0, 50)[1], 2)
say('red land, lower side in the middle', y[abs(x - 960) < 2].max(), spot(0, 40)[1], 2)
blue = (b > 200) & (r < 60) & (g < 60)
Y, X = np.nonzero(blue)
say('the way ends at its place', X.max(), spot(60, 20)[0], 5)
x0, y0 = spot(30, np.degrees(np.arctan(np.tan(np.radians(20)) / np.cos(np.radians(30)))))
say('and runs over the shortest line', Y[abs(X - round(x0)) < 2].mean(), y0, 2)
say('rim of the earth', np.nonzero(g[540] > 20)[0].min(), 960 - k, 2)
`,
);
const py = execFileSync(python('base'), [path.join(d, 'm.py'), path.join(d, 'one.png')], { encoding: 'utf8' }).trim();
console.log(py);
wrong += (py.match(/BAD/g) || []).length;
writeFileSync(path.join(d, 'scene.json'), JSON.stringify({ ...scene, ways: [{ from: [20, 120], to: [0, 0] }] }));
test('east and north changed round is refused', run(path.join(d, 'scene.json'), path.join(d, 'x.png')).status === 1);
if (!wrong) rmSync(d, { recursive: true, force: true });
console.log(wrong ? `WRONG: ${wrong}, see ${d}` : 'ALL RIGHT');
process.exit(wrong ? 1 : 0);
