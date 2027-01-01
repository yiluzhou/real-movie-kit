// The original Ravine (MIT, Diffusion Studio Inc.) with a clock of its own: every film picture is the mean of `looks` views through the open shutter,
// added up in linear light. window.PICTURE(number) -> PNG. Needs pkg/ built by ravine_build.py, which allows to put the camera anywhere.
import init, { Ravine } from './pkg/ravine.js';
const P = window.SHOT,
  [W, H] = P.size,
  live = document.querySelector('#live'),
  out = document.querySelector('#out');
live.width = W;
live.height = H;
out.width = W;
out.height = H;
const gl = out.getContext('webgl2', { preserveDrawingBuffer: true, alpha: false, antialias: false });
gl.getExtension('EXT_color_buffer_float');
gl.getExtension('OES_texture_float_linear');
const VS = '#version 300 es\nin vec2 p;out vec2 u;void main(){u=p*.5+.5;gl_Position=vec4(p,0.,1.);}',
  prog = fs => {
    const o = gl.createProgram();
    for (const [t, s] of [
      [gl.VERTEX_SHADER, VS],
      [
        gl.FRAGMENT_SHADER,
        '#version 300 es\nprecision highp float;in vec2 u;out vec4 c;uniform sampler2D a,b;uniform float k;' + fs,
      ],
    ]) {
      const h = gl.createShader(t);
      gl.shaderSource(h, s);
      gl.compileShader(h);
      if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(h));
      gl.attachShader(o, h);
    }
    gl.bindAttribLocation(o, 0, 'p');
    gl.linkProgram(o);
    return o;
  };
const add = prog(
    'vec3 l(vec3 x){return mix(x/12.92,pow((x+.055)/1.055,vec3(2.4)),step(.04045,x));}void main(){c=vec4(texture(a,u).rgb+l(texture(b,vec2(u.x,1.-u.y)).rgb)*k,1.);}',
  ),
  end = prog(
    'void main(){vec3 x=texture(a,u).rgb;c=vec4(mix(x*12.92,1.055*pow(max(x,1e-6),vec3(1./2.4))-.055,step(.0031308,x)),1.);}',
  );
const buf = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, buf);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
gl.enableVertexAttribArray(0);
gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
const tex = f => {
  const t = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, t);
  for (const q of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, q, gl.NEAREST);
  for (const q of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, q, gl.CLAMP_TO_EDGE);
  if (f) gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA32F, W, H);
  return t;
};
const sum = [tex(1), tex(1)],
  view = tex(0),
  fb = sum.map(t => {
    const f = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    return f;
  });
const run = (p, target, a, b, k) => {
  gl.bindFramebuffer(gl.FRAMEBUFFER, target);
  gl.viewport(0, 0, W, H);
  gl.useProgram(p);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, a);
  gl.uniform1i(gl.getUniformLocation(p, 'a'), 0);
  if (b) {
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, b);
    gl.uniform1i(gl.getUniformLocation(p, 'b'), 1);
  }
  gl.uniform1f(gl.getUniformLocation(p, 'k'), k || 0);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
};
const pause = () =>
  new Promise(r => {
    const c = new MessageChannel();
    c.port1.onmessage = r;
    c.port2.postMessage(0);
  });

// the way of the camera: points [second, x, y, z, yaw, pitch] in Ravine's own axes (y up, looks along -z at yaw 0); between them a smooth curve
function at(t) {
  const q = P.way;
  let i = 0;
  while (i < q.length - 2 && t > q[i + 1][0]) i++;
  const a = q[Math.max(i - 1, 0)],
    b = q[i],
    c = q[i + 1] || q[i],
    d = q[Math.min(i + 2, q.length - 1)],
    s = c[0] > b[0] ? Math.min(Math.max((t - b[0]) / (c[0] - b[0]), 0), 1) : 0;
  return [1, 2, 3, 4, 5].map(k => {
    const m0 = c[0] > a[0] ? ((c[k] - a[k]) / (c[0] - a[0])) * (c[0] - b[0]) : 0,
      m1 = d[0] > b[0] ? ((d[k] - b[k]) / (d[0] - b[0])) * (c[0] - b[0]) : 0,
      s2 = s * s,
      s3 = s2 * s;
    return b[k] * (2 * s3 - 3 * s2 + 1) + m0 * (s3 - 2 * s2 + s) + c[k] * (3 * s2 - 2 * s3) + m1 * (s3 - s2);
  });
}
const world = await (async () => {
  await init();
  return Ravine.create(live, (p, s) => {
    window.STAGE = p + ' % ' + s;
    return pause();
  });
})();
world.resize(W, H, 1);
world.pose(new Float32Array([...at(0), P.start])); // a cut: clock, exposure and the memory of the edge smoothing start anew
// place() moves the camera without a cut
async function step(dt, t) {
  world.place(new Float32Array(at(t)));
  for (let n = 0; !world.frame(dt, 0, 0, 0, 0, 0); n++) {
    if (n > 4000) throw Error('the card does not answer');
    await pause();
  }
}
const idle = async () => {
  while (world.frame_pending()) await pause();
};
let done = -1;
// water, spray and foam have a memory: they are run in for some seconds before the first picture, and always go on in the same small steps
window.PICTURE = async n => {
  const looks = P.looks,
    gap = 1 / P.fps,
    open = P.shutter * gap;
  let t0 = (n - 1) * gap;
  if (done < 0)
    for (let t = -P.warm; t < t0; t += 1 / 30) {
      await step(1 / 30, Math.max(t, 0));
      await idle();
    }
  let k = 0;
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb[0]);
  gl.clearColor(0, 0, 0, 1);
  gl.clear(gl.COLOR_BUFFER_BIT);
  for (let i = 0; i < looks; i++) {
    const t = t0 + (open * (i + 0.5)) / looks;
    await step(i ? open / looks : gap - open + open / looks, t);
    gl.bindTexture(gl.TEXTURE_2D, view);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, live); // in the same breath as the drawing, later the picture is gone
    run(add, fb[1 - k], sum[k], view, 1 / looks);
    k = 1 - k;
    await idle();
  }
  run(end, null, sum[k]);
  done = n;
  return new Promise(r =>
    out.toBlob(b => {
      const f = new FileReader();
      f.onload = () => r(f.result);
      f.readAsDataURL(b);
    }, 'image/png'),
  );
};
window.READY = true;
