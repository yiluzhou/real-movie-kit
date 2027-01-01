// The page of test_frames.mjs: a white bar, 0.2 m wide, flies past at 1.2 m a second, 3 m in front of a 50 mm lens that is
// focused there; behind it, 6 m away, a bright dot of 8 mm that is out of focus.
import * as THREE from 'three';
import { picture } from 'studio/picture.js';

const renderer = new THREE.WebGLRenderer({ canvas: document.querySelector('canvas'), preserveDrawingBuffer: true }),
  scene = new THREE.Scene(),
  camera = new THREE.PerspectiveCamera(30, 16 / 9, 0.1, 100);
camera.filmGauge = 36;
camera.setFocalLength(50);
scene.background = new THREE.Color(0, 0, 0);
const bar = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.5), new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 1, 1) }));
scene.add(bar);
bar.position.set(0, 0.2, -3);
const dot = new THREE.Mesh(
  new THREE.CircleGeometry(0.004, 24),
  new THREE.MeshBasicMaterial({ color: new THREE.Color(60, 60, 60) }),
);
dot.position.set(0.55, -0.45, -6);
scene.add(dot);
picture({
  renderer,
  scene,
  camera,
  exposure: 1,
  tone: THREE.NoToneMapping,
  focus: 3,
  stop: 1.4,
  at: t => {
    bar.position.x = -1 + 1.2 * t;
  },
});
window.READY = true;
