// The page of test_wander.mjs. window.VIEW says what is looked at from straight above (or below, or from the side), window.LIGHT
// which of the three lights is on. Everything is white and matt, so a picture shows the light itself: 1 = white.
import * as THREE from 'three';
import { picture } from 'studio/picture.js';
import { wander } from 'studio/wander.js';

const V = window.VIEW,
  L = { sun: 0, sky: 0, ground: 0, disc: 0.53, half: 3, ...window.LIGHT },
  high = window.HIGH || 2;
const renderer = new THREE.WebGLRenderer({ canvas: document.querySelector('canvas') }),
  scene = new THREE.Scene(),
  camera = new THREE.OrthographicCamera(-1, 1, 0.05, -0.05, 0.01, 60);
renderer.shadowMap.enabled = true;
scene.background = new THREE.Color(0, 0, 0);
const white = () => new THREE.MeshLambertMaterial({ color: 0xffffff, shadowSide: THREE.FrontSide }),
  put = (shape, x, y, z, rx = 0, ry = 0) => {
    const o = new THREE.Mesh(shape, white());
    o.position.set(x, y, z);
    o.rotation.set(rx, ry, 0);
    o.castShadow = o.receiveShadow = true;
    scene.add(o);
    return o;
  };
put(new THREE.PlaneGeometry(200, 200), 0, 0, 0, -Math.PI / 2).castShadow = false;
const see = (from, to, up, width) => {
  camera.position.set(...from);
  camera.up.set(...up);
  camera.lookAt(...to);
  camera.left = -width / 2;
  camera.right = width / 2;
  camera.top = width / 20;
  camera.bottom = -width / 20;
  camera.updateProjectionMatrix();
};
let at = [0, 0, 0];
if (V === 'floor') see([0, 20, 0], [0, 0, 0], [0, 0, -1], 0.4);
if (V === 'under') {
  put(new THREE.PlaneGeometry(1, 1), 0, 1, 0, Math.PI / 2); // looks down: gets only the light of the ground
  see([0, 0.3, 0], [0, 1, 0], [0, 0, 1], 0.4);
}
if (V === 'upright') {
  put(new THREE.PlaneGeometry(1, 1), 0, 5, 0, 0, Math.PI / 2); // stands upright in the air: half sky, half ground
  at = [0, 5, 0];
  see([4, 5, 0], [0, 5, 0], [0, 1, 0], 0.4);
}
if (V === 'wall') {
  put(new THREE.BoxGeometry(0.05, 1, 60), -0.025, 0.5, 0); // a long wall, 1 m high; the picture shows the floor from 0 to 4 m beside it
  see([2, 30, 0], [2, 0, 0], [0, 0, -1], 4);
  at = [1, 0, 0];
}
if (V === 'edge') {
  put(new THREE.BoxGeometry(6, 0.02, 6), -3, high - 0.01, 0); // the edge of a slab, sun 45 degrees high: its shadow ends at x = high
  see([high, high / 2, 0], [high, 0, 0], [0, 0, -1], 0.1 * high);
  at = [high / 2, high / 2, 0];
}
const c = v => new THREE.Color(v, v, v),
  step = wander(scene, {
    sunDir: new THREE.Vector3(-1, 1, 0),
    sun: c(L.sun),
    sky: c(L.sky),
    ground: c(L.ground),
    disc: L.disc,
    half: L.half,
    at,
  });
picture({ renderer, scene, camera, tone: THREE.NoToneMapping, at: (t, look, looks) => step(look, looks) });
window.READY = true;
