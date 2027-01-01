// The page of test_picture_gpu.mjs: two white plates fly past at 1.2 m a second, 3 m in front of a 50 mm lens. The upper one is
// moved by at(), the lower one by the shader's own word `time`. window.FORCE = 'gpu' asks for real WebGPU, otherwise WebGL 2.
import * as THREE from 'three/webgpu';
import { positionLocal, time, vec3 } from 'three/tsl';
import { pictureGPU } from 'studio/picture_gpu.js';

const renderer = new THREE.WebGPURenderer({ canvas: document.querySelector('canvas'), forceWebGL: window.FORCE !== 'gpu' }),
  scene = new THREE.Scene(),
  camera = new THREE.PerspectiveCamera(30, 16 / 9, 0.1, 100);
camera.filmGauge = 36;
camera.setFocalLength(50);
scene.background = new THREE.Color(0, 0, 0);
const white = () => new THREE.MeshBasicNodeMaterial({ color: 0xffffff }),
  plate = (y, material) => {
    const o = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.3), material);
    o.position.set(0, y, -3);
    o.frustumCulled = false; // the shader moves it, Three.js does not know where it is
    scene.add(o);
    return o;
  };
const upper = plate(0.3, white()),
  own = white();
plate(-0.3, own);
own.positionNode = positionLocal.add(vec3(time.mul(1.2).sub(1), 0, 0));
(async () => {
  await pictureGPU({
    renderer,
    scene,
    camera,
    tone: THREE.NoToneMapping,
    at: t => {
      upper.position.x = -1 + 1.2 * t;
    },
  });
  window.BACKEND = renderer.backend.isWebGPUBackend ? 'WebGPU' : 'WebGL 2';
  window.READY = true;
})();
