// The camera of frames.mjs for flat films: a canvas on which a page draws in 2D (explaining films, diagrams, maps, moving words).
//
//   import { picture2d, ramp } from 'studio/flat.js';
//   picture2d({ width: 1920, height: 1080, draw(c, t) { ...everything, drawn anew for the second t... } });
//   await document.fonts.ready; window.READY = true;
//
// The page draws in its own units (here 1920 x 1080), the film gets every pixel it asks for, letters and lines stay sharp.
// Every picture is the mean of the looks through the open shutter, in linear light: what moves fast smears like in a camera, what stands
// is sharp. Looks that are all alike are noticed and not added up, so a resting picture costs one look.
// ramp(a, b, t) goes softly from 0 to 1 between the seconds a and b. Checked against formulas in tests/test_flat.mjs.

/** 0 before a, 1 after b, soft in between */
export function ramp(a, b, t) {
  const u = Math.min(1, Math.max(0, (t - a) / (b - a)));
  return u * u * (3 - 2 * u);
}

const LIGHT = new Float32Array(256);
for (let i = 0; i < 256; i++) LIGHT[i] = i <= 10 ? i / 255 / 12.92 : ((i / 255 + 0.055) / 1.055) ** 2.4;
const SEEN = new Uint8Array(4097 * 4);                 // from light back to what the screen gets
for (let i = 0; i < SEEN.length; i++) {
  const v = Math.min(1, i / 16384);
  SEEN[i] = Math.round(255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055));
}

export function picture2d({ width = 1920, height = 1080, ground = '#000', draw }) {
  const [W, H] = window.SIZE || [width, height];
  const canvas = document.querySelector('canvas') || document.body.appendChild(document.createElement('canvas'));
  canvas.width = W;
  canvas.height = H;
  const c = canvas.getContext('2d', { willReadFrequently: true });
  const one = t => {
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.globalAlpha = 1;
    c.fillStyle = ground;
    c.fillRect(0, 0, W, H);
    c.setTransform(W / width, 0, 0, H / height, 0, 0);
    c.save();
    draw(c, t);
    c.restore();
  };
  window.FLAT = true;
  window.at = one;
  window.PICTURE = async (f, fps, looks, shutter) => {
    const t = i => Math.max(0, (f - 1 + (shutter * (i + 0.5)) / looks) / fps);
    one(t(0));
    if (looks > 1 && shutter > 0) {
      const first = c.getImageData(0, 0, W, H),
        a = new Uint32Array(first.data.buffer);
      one(t(looks - 1));
      let last = c.getImageData(0, 0, W, H),
        b = new Uint32Array(last.data.buffer);
      // only what differs between the first and the last look is added up; a thing that leaves and returns within one shutter is not seen
      let y0 = H,
        y1 = -1;
      for (let i = 0; i < a.length; i++) {
        if (a[i] !== b[i]) {
          const y = (i / W) | 0;
          if (y < y0) y0 = y;
          y1 = y;
        }
      }
      if (y1 >= 0) {
        // the strip that moves, with room for what only passes through it
        const room = Math.ceil(H * 0.02);
        y0 = Math.max(0, y0 - room);
        y1 = Math.min(H - 1, y1 + room);
        const sum = new Float32Array(W * (y1 - y0 + 1) * 4);
        for (let k = 0; k < looks; k++) {
          one(t(k));
          const d = c.getImageData(0, y0, W, y1 - y0 + 1).data;
          for (let i = 0; i < d.length; i += 4) {
            sum[i] += LIGHT[d[i]];
            sum[i + 1] += LIGHT[d[i + 1]];
            sum[i + 2] += LIGHT[d[i + 2]];
          }
        }
        const out = c.createImageData(W, y1 - y0 + 1),
          k = 16384 / looks;
        for (let i = 0; i < sum.length; i += 4) {
          out.data[i] = SEEN[(sum[i] * k + 0.5) | 0];
          out.data[i + 1] = SEEN[(sum[i + 1] * k + 0.5) | 0];
          out.data[i + 2] = SEEN[(sum[i + 2] * k + 0.5) | 0];
          out.data[i + 3] = 255;
        }
        c.putImageData(first, 0, 0);
        c.putImageData(out, 0, y0);
      }
    }
    return canvas.toDataURL('image/png');
  };
}
