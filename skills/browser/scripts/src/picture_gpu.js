// The camera of frames.mjs for a page with WebGPURenderer and node materials: the same mean of many looks as picture.js.
//
//   import { pictureGPU } from 'studio/picture_gpu.js';
//   await pictureGPU({ renderer, scene, camera, at, tone: THREE.AgXToneMapping });  window.READY = true;
//
// The word `time` in every shader is exactly the time of the film, not the clock of the computer (through renderer._nodes,
// which is private in Three.js r188 and may move in a later version). No lens opening yet: everything is sharp.
// Checked in tests/test_picture_gpu.mjs on WebGL 2 (forceWebGL: true), the way that also runs without a graphics card.
import * as THREE from 'three/webgpu';
import { texture, uniform, vec4 } from 'three/tsl';
export async function pictureGPU({ renderer, scene, camera, at, tone = THREE.AgXToneMapping }) {
  await renderer.init();
  const [W, H] = window.SIZE || [1920, 1080];
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  renderer.frameAutoUpdate = false;
  const T = (type, depthBuffer) => new THREE.RenderTarget(W, H, { type, depthBuffer }),
    one = T(THREE.HalfFloatType, true),
    sum = [T(THREE.FloatType, false), T(THREE.FloatType, false)];
  const a = texture(sum[0].texture),
    b = texture(one.texture),
    k = uniform(1),
    add = new THREE.NodeMaterial(),
    end = new THREE.NodeMaterial(),
    quad = new THREE.QuadMesh(add);
  add.fragmentNode = vec4(a.rgb.add(b.rgb.min(64).mul(k)), 1);
  end.fragmentNode = vec4(a.rgb, 1);
  add.depthTest = end.depthTest = false;
  const halton = (i, q) => {
      let f = 1,
        r = 0;
      for (; i > 0; i = Math.floor(i / q)) {
        f /= q;
        r += f * (i % q);
      }
      return r;
    },
    clock = renderer._nodes.nodeFrame;
  window.PICTURE = async (f, fps, looks, shutter) => {
    let n = 0;
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.setClearColor(0, 1);
    renderer.setRenderTarget(sum[0]);
    renderer.clear();
    k.value = 1 / looks;
    for (let i = 0; i < looks; i++) {
      const t = (f - 1 + (shutter * (i + 0.5)) / looks) / fps;
      clock.time = 0;
      renderer.updateFrame(t);
      at(t, i, looks); // `time` in every shader is now exactly t
      camera.setViewOffset(W, H, halton(i + 1, 2) - 0.5, halton(i + 1, 3) - 0.5, W, H);
      renderer.setRenderTarget(one);
      renderer.render(scene, camera);
      a.value = sum[n].texture;
      quad.material = add;
      renderer.setRenderTarget(sum[1 - n]);
      quad.render(renderer);
      n = 1 - n;
    }
    camera.clearViewOffset();
    a.value = sum[n].texture;
    quad.material = end;
    renderer.toneMapping = tone;
    renderer.setRenderTarget(null);
    quad.render(renderer);
    return renderer.domElement.toDataURL('image/png');
  };
}
