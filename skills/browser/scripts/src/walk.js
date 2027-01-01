// The page in which one walks through a Blender set and chooses camera positions. walk.py (skill start) writes the set into
// walk.html and puts this script, packed by build.mjs, behind it: one HTML file that runs without internet, also on a phone.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const D = window.SET; // {glb, sun, sunLux, skyLux, exposure, cam:{at,to,lens}, move:[[at,to]..], fps, floor, name}
const $ = id => document.getElementById(id);
const toThree = p => new THREE.Vector3(p[0], p[2], -p[1]),
  toBlender = v => [v.x, -v.z, v.y]; // Blender has Z up, Three.js Y
const LENSES = [16, 24, 35, 50, 85, 135];
const renderer = new THREE.WebGLRenderer({ canvas: $('c'), antialias: true, preserveDrawingBuffer: true });
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 1;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
const scene = new THREE.Scene(),
  cam = new THREE.PerspectiveCamera(40, 16 / 9, 0.03, 3000);
const K = Math.pow(2, D.exposure); // light in thousands of lux, already exposed like the film camera
scene.background = new THREE.Color(...D.sky).multiplyScalar(K);
const hemi = new THREE.HemisphereLight(new THREE.Color(...D.skyTint), new THREE.Color(...D.groundTint), D.shade * K);
scene.add(hemi);
const sun = new THREE.DirectionalLight(new THREE.Color(...D.sunTint), D.sunK * K);
if (D.sunK > 0) {
  const s = toThree(D.sun).normalize();
  sun.position.copy(toThree(D.center)).addScaledVector(s, D.radius * 3);
  sun.target.position.copy(toThree(D.center));
  sun.castShadow = true;
  sun.shadow.mapSize.set(4096, 4096);
  const c = sun.shadow.camera,
    r = D.radius;
  c.left = c.bottom = -r;
  c.right = c.top = r;
  c.near = 0.1;
  c.far = r * 6;
  sun.shadow.bias = -0.0001;
  sun.shadow.normalBias = r / 700;
  sun.shadow.radius = 2;
  scene.add(sun, sun.target);
}
for (const l of D.lamps) {
  const p = new THREE.PointLight(new THREE.Color(...l.rgb), l.cd * K, 0, 2);
  p.position.copy(toThree(l.at));
  scene.add(p);
}
let yaw = 0,
  pitch = 0,
  lens = D.cam.lens,
  person = null,
  playing = -1,
  dirty = true;
const views = [];
function aim(at, to) {
  cam.position.copy(toThree(at));
  const d = toThree(to).sub(cam.position).normalize();
  yaw = Math.atan2(-d.x, -d.z);
  pitch = Math.asin(THREE.MathUtils.clamp(d.y, -1, 1));
  dirty = true;
}
function setLens(l) {
  lens = l;
  dirty = true;
}
function look() {
  cam.quaternion.setFromEuler(new THREE.Euler(pitch, yaw, 0, 'YXZ'));
}
function size() {
  const w = innerWidth,
    h = innerHeight,
    k = Math.min(devicePixelRatio, 2);
  renderer.setPixelRatio(k);
  renderer.setSize(w, h, false);
  dirty = true;
}
function frame() {
  // the 16:9 picture of the film, as large as fits; what lies outside is darkened
  const w = innerWidth,
    h = innerHeight,
    m = 0.94,
    fw = Math.min(w * m, (h * m * 16) / 9),
    fh = (fw * 9) / 16,
    half = 36 / (2 * lens);
  cam.aspect = w / h;
  cam.fov = (2 * Math.atan(half * (h / fw)) * 180) / Math.PI;
  cam.updateProjectionMatrix();
  const f = $('f').style;
  f.width = fw + 'px';
  f.height = fh + 'px';
  f.left = (w - fw) / 2 + 'px';
  f.top = (h - fh) / 2 + 'px';
}
function dir() {
  return new THREE.Vector3(0, 0, -1).applyQuaternion(cam.quaternion);
}
const ray = new THREE.Raycaster();
function hit(from, d) {
  ray.set(from, d);
  ray.far = 500;
  const r = ray.intersectObject(scene, true).filter(x => x.object !== person && x.object.visible)[0];
  return r;
}
function view() {
  look();
  const h = hit(cam.position, dir()),
    g = hit(cam.position, new THREE.Vector3(0, -1, 0)),
    t = h ? h.point : cam.position.clone().addScaledVector(dir(), 3),
    r = p =>
      toBlender(p)
        .map(v => v.toFixed(2))
        .join(', ');
  return { at: r(cam.position), to: r(t), lens, height: g ? g.distance.toFixed(2) : '?', far: h ? h.distance.toFixed(2) : '?' };
}
const line = (v, i) =>
  `view ${i + 1}: camera at (${v.at}) looks to (${v.to}) lens ${v.lens} mm, ${v.height} m above the ground, subject ${v.far} m away${v.note ? ', note: ' + v.note : ''}`;
function save() {
  const v = view();
  draw();
  const c = document.createElement('canvas');
  c.width = 320;
  c.height = 180;
  const b = $('f').getBoundingClientRect(),
    k = renderer.domElement.width / innerWidth;
  c.getContext('2d').drawImage(renderer.domElement, b.left * k, b.top * k, b.width * k, b.height * k, 0, 0, 320, 180);
  v.pic = c.toDataURL('image/jpeg', 0.8);
  views.push(v);
  list();
}
function list() {
  $('views').innerHTML = '';
  views.forEach((v, i) => {
    const d = document.createElement('div');
    d.innerHTML = `<img src="${v.pic}"><b>${i + 1}</b> ${v.lens} mm, ${v.height} m high <input placeholder="your note"> <a>go</a> <a>x</a>`;
    d.querySelector('input').value = v.note || '';
    d.querySelector('input').oninput = e => {
      v.note = e.target.value;
    };
    const [go, x] = d.querySelectorAll('a');
    go.onclick = () => {
      const p = s => s.split(',').map(Number);
      lens = v.lens;
      aim(p(v.at), p(v.to));
    };
    x.onclick = () => {
      views.splice(i, 1);
      list();
    };
    $('views').append(d);
  });
  $('copy').style.display = views.length ? '' : 'none';
}
const text = () => `Views chosen in "${D.name}":\n` + views.map(line).join('\n');
$('copy').onclick = async () => {
  const t = text();
  try {
    await navigator.clipboard.writeText(t);
  } catch (e) {
    const a = document.createElement('textarea');
    a.value = t;
    document.body.append(a);
    a.select();
    document.execCommand('copy');
    a.remove();
  }
  $('copy').textContent = 'Copied. Paste it into the chat';
  setTimeout(() => ($('copy').textContent = 'Copy all views'), 2500);
};
$('save').onclick = save;
$('film').onclick = () => {
  playing = playing < 0 ? 0 : -1;
  $('film').textContent = playing < 0 ? 'Play the planned shot' : 'Stop';
  if (playing < 0) back();
};
function back() {
  lens = D.cam.lens;
  aim(D.cam.at, D.cam.to);
}
$('home').onclick = back;
$('who').onclick = () => {
  if (person) person.visible = !person.visible;
  dirty = true;
};
LENSES.forEach((l, i) => {
  const b = document.createElement('button');
  b.textContent = l;
  b.onclick = () => setLens(l);
  b.dataset.l = l;
  $('lens').append(b);
});
const key = {};
addEventListener('keydown', e => {
  if (e.target.tagName === 'INPUT') return;
  key[e.code] = 1;
  const n = '123456'.indexOf(e.key);
  if (n >= 0) setLens(LENSES[n]);
  if (e.code === 'KeyV') save();
  if (e.code === 'KeyP') $('who').onclick();
  if (e.code === 'Space') {
    $('film').onclick();
    e.preventDefault();
  }
});
addEventListener('keyup', e => {
  key[e.code] = 0;
});
addEventListener('blur', () => {
  for (const k in key) key[k] = 0;
});
addEventListener('resize', size);
const el = renderer.domElement,
  touch = new Map();
let pinch = 0;
el.addEventListener('pointerdown', e => {
  el.setPointerCapture(e.pointerId);
  touch.set(e.pointerId, [e.clientX, e.clientY]);
  pinch = 0;
});
el.addEventListener('pointerup', e => touch.delete(e.pointerId));
el.addEventListener('pointercancel', e => touch.delete(e.pointerId));
el.addEventListener('pointermove', e => {
  if (!touch.has(e.pointerId)) return;
  const [x, y] = touch.get(e.pointerId),
    dx = e.clientX - x,
    dy = e.clientY - y;
  touch.set(e.pointerId, [e.clientX, e.clientY]);
  dirty = true;
  const s = (cam.fov / 60) * 0.0032;
  if (touch.size === 1) {
    yaw += dx * s;
    pitch = THREE.MathUtils.clamp(pitch + dy * s, -1.5, 1.5);
  } else {
    const w = walk();
    cam.position.addScaledVector(w.f, dy * 0.006).addScaledVector(w.r, -dx * 0.006);
  } // two fingers walk
});
el.addEventListener(
  'wheel',
  e => {
    cam.position.y -= Math.sign(e.deltaY) * 0.05;
    dirty = true;
    e.preventDefault();
  },
  { passive: false },
);
const walk = () => ({
  f: new THREE.Vector3(-Math.sin(yaw), 0, -Math.cos(yaw)),
  r: new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw)),
});
function draw() {
  frame();
  look();
  renderer.render(scene, cam);
}
let last = performance.now(),
  count = 0,
  since = last;
function loop(now) {
  const dt = Math.min((now - last) / 1000, 0.1);
  last = now;
  const v = (key.ShiftLeft || key.ShiftRight ? 4.5 : 1.4) * dt,
    w = walk();
  const go = (a, b, d) => {
    const s = (key[a] ? 1 : 0) - (key[b] ? 1 : 0);
    if (s) {
      cam.position.addScaledVector(d, s * v);
      dirty = true;
    }
  };
  go('KeyW', 'KeyS', w.f);
  go('ArrowUp', 'ArrowDown', w.f);
  go('KeyD', 'KeyA', w.r);
  go('ArrowRight', 'ArrowLeft', w.r);
  go('KeyE', 'KeyQ', new THREE.Vector3(0, 1, 0));
  if (playing >= 0) {
    const i = Math.floor((playing * D.fps) / D.step);
    if (i >= D.move.length) {
      playing = -1;
      $('film').textContent = 'Play the planned shot';
      back();
    } else {
      lens = D.move[i][2];
      aim(D.move[i][0], D.move[i][1]);
      playing += dt;
    }
  }
  if (dirty) {
    dirty = false;
    draw();
    count++;
    const g = D.floor,
      h = cam.position.y - g;
    $('info').textContent = `${lens} mm lens, camera ${h.toFixed(2)} m high`;
    document.querySelectorAll('#lens button').forEach(b => (b.className = +b.dataset.l === lens ? 'on' : ''));
  }
  requestAnimationFrame(loop);
}
const bin = Uint8Array.from(atob(D.glb), c => c.charCodeAt(0));
D.glb = '';
new GLTFLoader().parse(
  bin.buffer,
  '',
  g => {
    g.scene.traverse(o => {
      if (o.isMesh) {
        const m = o.material,
          clear = m.transmission > 0.3 || (m.transparent && m.opacity < 0.6);
        if (o.name.startsWith('RULER')) {
          person = o;
          o.visible = false;
        }
        o.castShadow = !clear;
        o.receiveShadow = true;
        if (m.metalness > 0.25) {
          m.metalness = 0.25;
          m.roughness = Math.max(m.roughness, 0.45);
        }
        if (clear) {
          o.material = new THREE.MeshStandardMaterial({
            color: 0xffffff,
            transparent: true,
            opacity: 0.16,
            roughness: 0.05,
            metalness: 0,
            depthWrite: false,
          });
        }
        if (m.map) m.map.anisotropy = 8;
      }
    });
    scene.add(g.scene);
    size();
    back();
    $('wait').remove();
    window.READY = true;
    requestAnimationFrame(loop);
  },
  e => {
    $('wait').textContent = 'The set could not be read: ' + e;
  },
);
Object.assign(window, { WALK: { aim, setLens, draw, view, save, text, renderer, scene, cam, views } });
