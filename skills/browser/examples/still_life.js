// A stool, two balls and a cup in front of a wall in the sun, with soft, true shadows: a small complete page for frames.mjs.
//
//   python kit.py run build skills/browser/examples/still_life.js OUT/still_life.bundle.js          (copy still_life.html to OUT)
//   python kit.py run frames OUT/still_life.html OUT/still_life.mp4 --from 1 --to 48 --size 1280x720 --looks 64
//
// Measured: 1280x720 with 128 looks 10 s a picture on the processor. The red ball rolls, so one sees the motion blur too.
import * as THREE from 'three';
import { picture } from 'studio/picture.js';
import { wander } from 'studio/wander.js';

const renderer = new THREE.WebGLRenderer({ canvas: document.querySelector('canvas') }),
  scene = new THREE.Scene(),
  camera = new THREE.PerspectiveCamera(32, 16 / 9, 0.1, 200);
renderer.shadowMap.enabled = true;
scene.background = new THREE.Color(0.55, 0.68, 0.9);
camera.filmGauge = 36;
camera.setFocalLength(35);
camera.position.set(0.25, 0.72, 2.3);
camera.lookAt(0.1, 0.3, 0);

// shadowSide: without it a bright ring is left where a ball touches the floor
const matt = (colour, roughness = 0.8) =>
  new THREE.MeshStandardMaterial({ color: colour, roughness, shadowSide: THREE.FrontSide });
const put = (shape, material, x, y, z, turn = 0) => {
  const o = new THREE.Mesh(shape, material);
  o.position.set(x, y, z);
  o.rotation.y = turn;
  o.castShadow = o.receiveShadow = true;
  scene.add(o);
  return o;
};
put(new THREE.BoxGeometry(60, 0.1, 60), matt(0xb9a88f), 0, -0.05, 0).castShadow = false; // the ground never throws a shadow
put(new THREE.BoxGeometry(8, 2.6, 0.2), matt(0xd9d3c7), 0, 1.3, -1.6);
const wood = matt(0x8a5a33, 0.6);
put(new THREE.BoxGeometry(0.5, 0.04, 0.36), wood, -0.3, 0.46, 0, 0.3);
for (const [x, z] of [
  [-0.2, -0.13],
  [0.2, -0.13],
  [-0.2, 0.13],
  [0.2, 0.13],
]) {
  const c = Math.cos(0.3),
    s = Math.sin(0.3);
  put(new THREE.BoxGeometry(0.04, 0.44, 0.04), wood, -0.3 + x * c + z * s, 0.22, z * c - x * s, 0.3);
}
put(new THREE.SphereGeometry(0.13, 48, 32), matt(0xe8e4da, 0.5), 0.62, 0.13, -0.25);
put(new THREE.CylinderGeometry(0.05, 0.04, 0.1, 32), matt(0x3f6f8f, 0.3), -0.28, 0.53, 0.02);
const ball = put(new THREE.SphereGeometry(0.09, 48, 32), matt(0xc23b22, 0.35), 0.32, 0.09, 0.22);

// light with the exposure already in it: sun on a surface that faces it, sky and ground as brightness of their own
const EXPOSURE = 1.05,
  sunDir = new THREE.Vector3(-1.1, 1.15, 0.75),
  colour = (hex, strength) => new THREE.Color(hex).multiplyScalar(strength * EXPOSURE),
  up = sunDir.y / sunDir.length();
const step = wander(scene, {
  sunDir,
  sun: colour(0xfff1dc, 3.6),
  sky: colour(0xcfe0ff, 0.28),
  ground: colour(0xb9a88f, (3.6 * up + Math.PI * 0.28) / Math.PI), // the sunlit ground shines back
});
picture({
  renderer,
  scene,
  camera,
  tone: THREE.AgXToneMapping,
  at: (t, look, looks) => {
    step(look, looks);
    ball.position.x = 0.32 + 0.25 * t; // from the time alone: the same second is always the same picture
    ball.rotation.z = (-0.25 * t) / 0.09;
  },
});
window.READY = true;
