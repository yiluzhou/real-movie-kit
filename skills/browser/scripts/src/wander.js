// Sun, sky and ground as real sources of light with soft, true shadows for picture.js.
//
// Three.js gives every shadow the same soft edge and lets the sky throw none at all. Here two lamps stand somewhere else in
// every look; the mean of all looks is a sun with a true disc and a sky that also reaches under the table.
//
//   import { wander } from 'studio/wander.js';
//   const step = wander(scene, { sunDir, sun, sky, ground, at: [0, 0, 0], half: 3 });
//   picture({ renderer, scene, camera, at: (t, i, looks) => { step(i, looks); ...what moves, from t alone... } });
//
//   sunDir        THREE.Vector3 towards the sun
//   sun           THREE.Color: light on a surface that faces the sun
//   sky, ground   THREE.Color: brightness of sky and ground themselves                 all three already times the exposure
//   at, half      the place that gets shadows, and how many metres round it
//   disc          width of the sun in degrees: 0.53 is the real one, 2.6 looked right behind a thin cloud
//
// The ground must not throw a shadow (castShadow = false), everything else must (and shadowSide: THREE.FrontSide in its
// material, otherwise a bright ring is left where a ball touches the floor). No AmbientLight and no scene.environment for
// matt things beside it: that light would come twice. 64 looks for a test, 128 or more for a film.
// Checked against formulas in tests/test_wander.mjs. Limits: with few looks things that shine show the single lamps as beads;
// light goes from the ground to the things, not from thing to thing.
import * as THREE from 'three';
export function wander(scene, { sunDir, sun, sky, ground, at = [0, 0, 0], half = 3, far = 40, disc = 0.53, map = 2048 }) {
  const lamp = (c, k) => {
    const l = new THREE.DirectionalLight(c, k);
    l.castShadow = true;
    l.target.position.set(...at);
    l.shadow.mapSize.set(map, map);
    l.shadow.normalBias = (half / map) * 3;
    Object.assign(l.shadow.camera, { left: -half, right: half, top: half, bottom: -half, near: 1, far: 2 * far });
    scene.add(l, l.target);
    return l;
  };
  const a = lamp(sun, 1),
    b = lamp(0xffffff, 4 * Math.PI),
    d = sunDir.clone().normalize(),
    u = new THREE.Vector3(0, 1, 0.001).cross(d).normalize(),
    v = d.clone().cross(u),
    o = new THREE.Vector3(...at),
    gcd = (x, y) => (y ? gcd(y, x % y) : x);
  return (i, looks) => {
    let p = Math.max(1, Math.round(looks * 0.618));
    while (gcd(p, looks) > 1) p++;
    const j = (i * p) % looks,
      k = (j + 0.5) / looks,
      g = 2 * Math.PI * ((j * 0.6180339887) % 1); // every place once, in mixed order, so that light and movement do not hang together
    const r = far * Math.tan(((disc / 2) * Math.PI) / 180) * Math.sqrt(k);
    a.position
      .copy(o)
      .addScaledVector(d, far)
      .addScaledVector(u, r * Math.cos(g))
      .addScaledVector(v, r * Math.sin(g));
    const y = 2 * k - 1,
      q = Math.sqrt(1 - y * y);
    b.color.copy(y > 0 ? sky : ground);
    b.position.set(o.x + far * q * Math.cos(g), o.y + far * y, o.z + far * q * Math.sin(g));
  };
}
