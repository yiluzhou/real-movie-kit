// The earth for a flat film: land, borders, routes and places on a globe that can be seen whole or so near that it is a map.
//
//   import { Globe } from 'studio/globe.js';
//   const G = new Globe(geojson);                          or TopoJSON (world-atlas); every feature may have properties.name
//   const view = G.fly([{ t: 0, at: [10, 30], wide: 12000 }, { t: 4, place: 'Iceland', wide: 900 }], t);
//   G.draw(c, view, { x, y, r, ... });                      c: canvas, all in the units of the page
//   G.spot(view, [lon, lat])                                -> [x, y, in front?]
//
// at = degrees east and north; wide = kilometres across the picture (12,742 = the whole earth). One projection for everything, a look at
// the globe from far away: near the middle it is as true as any map, towards the rim things get narrow, as on a real globe.
// Every shape that goes over the rim is led along the rim. Checked against formulas in tests/test_map_film.mjs.

export const EARTH = 6371.0088;
const RAD = Math.PI / 180;
const ease = u => u * u * (3 - 2 * u);
const ball = ([lon, lat]) => [Math.cos(lat * RAD) * Math.cos(lon * RAD), Math.cos(lat * RAD) * Math.sin(lon * RAD), Math.sin(lat * RAD)];
const back = ([x, y, z]) => [Math.atan2(y, x) / RAD, Math.asin(Math.max(-1, Math.min(1, z))) / RAD];
const angle = (a, b) => 2 * Math.asin(Math.min(1, Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) / 2));

/** a point on the shortest way over the earth from a to b, u = 0 to 1 */
export function between(a, b, u) {
  const p = ball(a),
    q = ball(b),
    w = angle(p, q);
  if (w < 1e-9) return a;
  const s = Math.sin((1 - u) * w) / Math.sin(w),
    e = Math.sin(u * w) / Math.sin(w);
  return back(p.map((v, i) => v * s + q[i] * e));
}

/** kilometres from a to b */
export const far = (a, b) => EARTH * angle(ball(a), ball(b));

/** TopoJSON -> features */
function open(T) {
  const { scale: k = [1, 1], translate: m = [0, 0] } = T.transform || {},
    arcs = T.arcs.map(A => {
      let x = 0,
        y = 0;
      return A.map(p => (T.transform ? [(x += p[0]) * k[0] + m[0], (y += p[1]) * k[1] + m[1]] : p));
    }),
    ring = R => R.flatMap((i, n) => (i < 0 ? [...arcs[~i]].reverse() : arcs[i]).slice(n ? 1 : 0)),
    O = Object.values(T.objects),
    G = (O.find(o => (o.geometries || []).length > 1) || O[0]).geometries;
  return G.map(g => ({
    properties: { ...g.properties, id: g.id },
    geometry: { type: g.type, coordinates: g.type === 'Polygon' ? g.arcs.map(ring) : g.type === 'MultiPolygon' ? g.arcs.map(P => P.map(ring)) : [] },
  }));
}

export class Globe {
  constructor(data) {
    const F = data.type === 'Topology' ? open(data) : data.features;
    this.lands = F.filter(f => f.geometry && /Polygon/.test(f.geometry.type)).map(f => {
      const P = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates,
        q = f.properties || {};
      // long straight sides are bent over the globe: a point at least every 2 degrees
      const fine = R => R.flatMap((a, i) => {
        if (!i) return [ball(a)];
        const [x, y] = R[i - 1],
          // over the line of the date (from 180 to -180) the short way, not once round the earth
          dx = ((((a[0] - x + 180) % 360) + 360) % 360) - 180,
          dy = a[1] - y,
          n = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)) / 2));
        return Array.from({ length: n }, (_, k) => ball([x + (dx * (k + 1)) / n, y + (dy * (k + 1)) / n]));
      });
      return { names: [q.name, q.NAME, q.name_long, q.ADMIN, q.iso_a2, q.ISO_A2, q.iso_a3, q.ISO_A3, q.id, f.id].filter(Boolean).map(s => String(s).toLowerCase()), parts: P.map(rings => rings.map(fine)) };
    });
  }

  /** the land with this name, or an error with names that are like it */
  land(name) {
    const w = String(name).toLowerCase(),
      hit = this.lands.find(l => l.names.includes(w));
    if (hit) return hit;
    const near = this.lands.filter(l => l.names.some(n => n.includes(w.slice(0, 4)))).map(l => l.names[0]);
    throw new Error(`no land is called ${name}${near.length ? '; near: ' + near.slice(0, 6).join(', ') : ''}`);
  }

  /** middle and width in km of the largest part of a land */
  middle(name) {
    const part = this.land(name).parts.map(r => r[0]).sort((a, b) => b.length - a.length);
    let best = null;
    for (const R of part.slice(0, 40)) {
      // every piece of the outline counts by its length, so a coast with many points does not pull the middle over
      const s = R.reduce((m, p, n) => (n ? m.map((v, i) => v + (p[i] + R[n - 1][i]) * angle(p, R[n - 1])) : m), [0, 0, 0]),
        l = Math.hypot(...s) || 1,
        c = s.map(v => v / l),
        wide = 2 * EARTH * Math.max(...R.map(p => angle(p, c)));
      if (!best || wide > best.wide) best = { at: back(c), wide };
    }
    return best;
  }

  /** the camera at second t. A long flight goes up first and comes down again */
  fly(stops, t) {
    const S = stops.map(s => {
      const m = s.place ? this.middle(s.place) : {};
      return { t: s.t, at: s.at || m.at, wide: s.wide || 1.6 * m.wide };
    });
    let i = 0;
    while (i + 1 < S.length && S[i + 1].t <= t) i++;
    const a = S[i],
      b = S[i + 1];
    if (!b || t <= a.t) return { at: a.at, wide: a.wide };
    const go = Math.max(a.t, b.t - (stops[i + 1].over || b.t - a.t)),
      u = ease(Math.max(0, Math.min(1, (t - go) / (b.t - go)))),
      up = Math.max(0, Math.log((1.3 * far(a.at, b.at)) / Math.max(a.wide, b.wide)));
    const wide = Math.min(2.2 * 2 * EARTH, Math.exp(Math.log(a.wide) * (1 - u) + Math.log(b.wide) * u + up * 4 * u * (1 - u)));
    // when it is near the ground it travels little, when it is high much
    const v = Math.max(a.wide, b.wide) * 3 < far(a.at, b.at) ? ease(u) : u;
    return { at: between(a.at, b.at, v), wide };
  }

  /** the turned axes of a view: east, north, towards us */
  axes({ at: [lon, lat] }) {
    const z = ball([lon, lat]),
      e = [-Math.sin(lon * RAD), Math.cos(lon * RAD), 0];
    return [e, [z[1] * e[2] - z[2] * e[1], z[2] * e[0] - z[0] * e[2], z[0] * e[1] - z[1] * e[0]], z];
  }

  /** where a place is drawn: page units, and whether it is on our side */
  spot(view, place, { x, y, across }) {
    const [e, n, z] = this.axes(view),
      p = ball(place),
      k = (EARTH * across) / view.wide,
      dot = q => p[0] * q[0] + p[1] * q[1] + p[2] * q[2];
    return [x + k * dot(e), y - k * dot(n), dot(z) > 0];
  }

  /** draws sea, lands, borders. box: { x, y: middle, across: width of the picture }; fills: { name: colour } */
  draw(c, view, box, { sea = '#b9d3dd', land = '#f0ebdd', line = '#8d9a92', width = 1.2, fills = {}, space = null } = {}) {
    const [e, n, z] = this.axes(view),
      { x, y, across } = box,
      k = (EARTH * across) / view.wide;
    const paint = new Map(Object.entries(fills).map(([name, colour]) => [this.land(name), colour]));
    if (space) {
      c.fillStyle = space;
      c.fillRect(x - across, y - across, 2 * across, 2 * across);
    }
    c.fillStyle = sea;
    c.beginPath();
    c.arc(x, y, k, 0, 7);
    c.fill();
    c.lineWidth = width;
    c.lineJoin = 'round';
    c.strokeStyle = line;
    for (const l of this.lands) {
      for (const rings of l.parts) {
        const R = rings[0];
        let seen = false;
        const way = new Path2D();
        for (const ring of rings) {
          let first = true;
          for (const p of ring) {
            let u = p[0] * e[0] + p[1] * e[1] + p[2] * e[2],
              v = p[0] * n[0] + p[1] * n[1] + p[2] * n[2];
            if (p[0] * z[0] + p[1] * z[1] + p[2] * z[2] < 0) {
              const r = Math.hypot(u, v) || 1; // behind the rim: led along it
              u /= r;
              v /= r;
            } else seen = true;
            if (first) way.moveTo(x + k * u, y - k * v);
            else way.lineTo(x + k * u, y - k * v);
            first = false;
          }
          way.closePath();
        }
        if (!seen || !R) continue;
        c.fillStyle = paint.get(l) || land;
        c.fill(way, 'evenodd');
        c.stroke(way);
      }
    }
  }

  /** a way over the earth, drawn from its beginning up to u. lift: how far it bows off the ground, in shares of its length */
  route(c, view, box, a, b, u, { colour = '#d9572b', width = 5, lift = 0 } = {}) {
    if (u <= 0) return;
    const N = Math.max(2, Math.ceil(far(a, b) / 60)),
      k = (EARTH * box.across) / view.wide;
    c.strokeStyle = colour;
    c.lineWidth = width;
    c.lineCap = c.lineJoin = 'round';
    c.beginPath();
    let on = false,
      end = null;
    for (let i = 0; i <= N; i++) {
      const q = Math.min(u, i / N),
        [X, Y, front] = this.spot(view, between(a, b, q), box),
        up = lift * 4 * q * (1 - q) * (far(a, b) / EARTH) * k;
      if (front) {
        const y = Y - up;
        if (on) c.lineTo(X, y);
        else c.moveTo(X, y);
        end = [X, y];
      }
      on = front;
      if (q >= u) break;
    }
    c.stroke();
    return end;
  }
}
