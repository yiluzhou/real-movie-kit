// The camera of frames.mjs for a page with WebGLRenderer: every picture is the mean of many looks through the open shutter
// and the open lens, added up in linear light; then exposure, tone curve and PNG.
//
//   import { picture } from 'studio/picture.js';
//   picture({ renderer, scene, camera, at(time, look, looks) { ...everything that moves... },
//             exposure: 1, tone: THREE.AgXToneMapping, focus: 3, stop: 2.8 });          focus in metres, 0 = sharp from front to back
//   window.READY = true;
//
// The camera needs its real film width, so that the lens counts: camera.filmGauge = 36; camera.setFocalLength(50).
// A single look is cut at 64 times white, before the exposure: put the exposure into the lights when they are in lux
// (page threejs-r188.md, section 2). Checked against formulas in tests/test_frames.mjs: motion blur and the disc of a point
// behind the focus, right to the pixel.
import * as THREE from 'three';
export function picture({ renderer, scene, camera, at, exposure = 1, tone = THREE.AgXToneMapping, focus = 0, stop = 8 }) {
  const [W, H] = window.SIZE || [1920, 1080],
    T = t => new THREE.WebGLRenderTarget(W, H, { type: t, depthBuffer: true, samples: 0 }),
    one = T(THREE.HalfFloatType),
    sum = [T(THREE.FloatType), T(THREE.FloatType)];
  renderer.setPixelRatio(1);
  renderer.setSize(W, H, false);
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)),
    flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1),
    page = new THREE.Scene();
  page.add(quad);
  quad.frustumCulled = false;
  const add = new THREE.ShaderMaterial({
    depthTest: false,
    uniforms: { a: { value: null }, b: { value: null }, k: { value: 1 } },
    vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}',
    fragmentShader:
      'varying vec2 u;uniform sampler2D a,b;uniform float k;void main(){gl_FragColor=vec4(texture2D(a,u).rgb+min(texture2D(b,u).rgb,vec3(64.))*k,1.);}',
  });
  const end = new THREE.ShaderMaterial({
    depthTest: false,
    uniforms: { a: { value: null } },
    vertexShader: add.vertexShader,
    fragmentShader:
      'varying vec2 u;uniform sampler2D a;void main(){gl_FragColor=vec4(texture2D(a,u).rgb,1.);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}',
  });
  const halton = (i, b) => {
    let f = 1,
      r = 0;
    while (i > 0) {
      f /= b;
      r += f * (i % b);
      i = Math.floor(i / b);
    }
    return r;
  };
  window.PICTURE = async (f, fps, looks, shutter) => {
    let k = 0;
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.setRenderTarget(sum[0]);
    renderer.setClearColor(0, 1);
    renderer.clear();
    for (let i = 0; i < looks; i++) {
      at((f - 1 + (shutter * (i + 0.5)) / looks) / fps, i, looks);
      camera.updateMatrixWorld();
      camera.setViewOffset(W, H, halton(i + 1, 2) - 0.5, halton(i + 1, 3) - 0.5, W, H);
      if (focus > 0) {
        // the opening of the lens: the eye wanders over it, the plane in focus stands still
        const r = (camera.getFocalLength() / 1000 / stop / 2) * Math.sqrt(halton(i + 1, 5)),
          q = 2 * Math.PI * halton(i + 1, 7),
          x = r * Math.cos(q),
          y = r * Math.sin(q),
          p = camera.projectionMatrix,
          n = 1 / focus;
        const m = camera.matrixWorld,
          right = new THREE.Vector3().setFromMatrixColumn(m, 0),
          up = new THREE.Vector3().setFromMatrixColumn(m, 1);
        m.elements[12] += right.x * x + up.x * y;
        m.elements[13] += right.y * x + up.y * y;
        m.elements[14] += right.z * x + up.z * y;
        camera.matrixWorldInverse.copy(m).invert();
        camera.matrixWorldAutoUpdate = false;
        p.elements[8] -= x * n * p.elements[0];
        p.elements[9] -= y * n * p.elements[5];
        camera.projectionMatrixInverse.copy(p).invert();
      }
      renderer.setRenderTarget(one);
      renderer.render(scene, camera);
      camera.matrixWorldAutoUpdate = true;
      quad.material = add;
      add.uniforms.a.value = sum[k].texture;
      add.uniforms.b.value = one.texture;
      add.uniforms.k.value = 1 / looks;
      renderer.setRenderTarget(sum[1 - k]);
      renderer.render(page, flat);
      k = 1 - k;
    }
    camera.clearViewOffset();
    renderer.setRenderTarget(null);
    renderer.toneMapping = tone;
    renderer.toneMappingExposure = exposure;
    quad.material = end;
    end.uniforms.a.value = sum[k].texture;
    renderer.render(page, flat);
    return renderer.domElement.toDataURL('image/png');
  };
}
