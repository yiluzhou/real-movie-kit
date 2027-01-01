// Thirteen seconds of an explaining film, drawn flat: why does ice float? A small complete page for frames.mjs and words_fit.mjs.
//
//   python kit.py run build skills/graphics/examples/ice_floats.js OUT/ice_floats.bundle.js          (copy ice_floats.html to OUT)
//   python kit.py run words_fit OUT/ice_floats.html --seconds 13 --size 1920x1080,1080x1920
//   python kit.py run frames OUT/ice_floats.html OUT/ice_floats.mp4 --to 312 --size 1280x720 --looks 8
//
// It shows the habits of the skill graphics: one thing at a time, the finding as the heading, a name directly at its thing, everything
// follows t, the same page wide and upright. True to nature: ice needs 9 % more room than the same water; in ice every molecule holds
// four others at a distance, in the water they lie closer. Drawn flat: one layer of rings of six.
import { picture2d, ramp } from 'studio/flat.js';

const [PW, PH] = window.SIZE || [1920, 1080],
  UP = PH > PW,                                       // upright: the same parts, one above the other
  W = UP ? 1080 : 1920,
  H = UP ? 1920 : 1080;
const INK = '#16324a',
  PAPER = '#eef3f2',
  WATER = '#2f7fb5',
  ICE = '#7fc4dd',
  WARM = '#d9572b';
const mix = (a, b, u) => a + (b - a) * u;
// a chance that is the same in every run
const chance = n => {
  const v = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return v - Math.floor(v);
};

// the places in the ice: rings of six; in the water: the same molecules, nearer, without order
const S = 54,
  M = [];
for (let j = -4; j <= 4; j++) {
  for (let i = -4; i <= 4; i++) {
    const x = i * Math.sqrt(3) * S + ((j & 1) * Math.sqrt(3) * S) / 2,
      y = j * 1.5 * S;
    M.push({ x, y: y - S / 2, turn: 90 }, { x, y: y + S / 2, turn: -90 });
  }
}
const ALL = 262,                                      // how far the ice reaches
  IN = M.filter(m => Math.hypot(m.x, m.y) < ALL - 14),
  TIGHT = Math.sqrt(1 / 1.09);                         // 9 % less room for the same number
IN.forEach((m, n) => {
  m.wx = m.x * TIGHT + 16 * (chance(n) - 0.5);
  m.wy = m.y * TIGHT + 16 * (chance(n + 99) - 0.5);
  m.n = n;
});

function molecule(c, x, y, turn, a) {
  c.save();
  c.translate(x, y);
  c.rotate((turn * Math.PI) / 180);
  c.scale(0.82, 0.82);
  c.globalAlpha *= a;
  for (const s of [-1, 1]) {
    c.fillStyle = '#fff';
    c.strokeStyle = INK;
    c.lineWidth = 2.5;
    c.beginPath();
    c.arc(17 * Math.cos(0.91), s * 17 * Math.sin(0.91), 9, 0, 7);
    c.fill();
    c.stroke();
  }
  c.fillStyle = WARM;
  c.beginPath();
  c.arc(0, 0, 16, 0, 7);
  c.fill();
  c.stroke();
  c.restore();
}

function say(c, text, x, y, size, a, { bold = true, side = 'center', colour = INK } = {}) {
  if (a <= 0) return;
  c.save();
  c.globalAlpha = a;
  c.fillStyle = colour;
  c.font = `${bold ? 700 : 400} ${size}px "Segoe UI", "Helvetica Neue", Arial, sans-serif`;
  c.textAlign = side;
  text.split('|').forEach((q, i) => c.fillText(q, x, y + i * size * 1.15));
  c.restore();
}

function draw(c, t) {
  c.fillStyle = PAPER;
  c.fillRect(0, 0, W, H);
  // 1. the glass with the floating ice (0 to 4.3 s), then it steps aside
  const far = ramp(4.1, 5.9, t),
    gx = UP ? W / 2 : mix(W / 2, 480, far),
    gy = UP ? mix(1000, 680, far) : mix(600, 590, far),
    g = UP ? mix(1, 0.55, far) : mix(1, 0.86, far);
  c.save();
  c.translate(gx, gy);
  c.scale(g, g);
  const rock = 0.035 * Math.sin(1.9 * t) * Math.exp(-0.18 * t),
    level = -130;
  c.fillStyle = WATER;
  c.globalAlpha = 0.85;
  c.beginPath();
  c.moveTo(-252, level);
  c.lineTo(252, level);
  c.lineTo(222, 300);
  c.lineTo(-222, 300);
  c.fill();
  c.globalAlpha = 1;
  // nine tenths of the ice lie under the water: 220 high, 22 above
  c.save();
  c.translate(0, level + 88 + 5 * Math.sin(1.9 * t + 1) * Math.exp(-0.18 * t));
  c.rotate(rock);
  c.fillStyle = ICE;
  c.strokeStyle = '#fff';
  c.lineWidth = 7;
  c.beginPath();
  c.roundRect(-120, -110, 240, 220, 26);
  c.fill();
  c.stroke();
  c.restore();
  c.strokeStyle = INK;
  c.lineWidth = 10;
  c.lineJoin = c.lineCap = 'round';
  c.beginPath();
  c.moveTo(-272, -300);
  c.lineTo(-226, 305);
  c.lineTo(226, 305);
  c.lineTo(272, -300);
  c.stroke();
  c.restore();
  const top = UP ? 350 : 130;
  say(c, UP ? 'Why does|ice float?' : 'Why does ice float?', W / 2, top, 84, ramp(0.4, 0.8, t) * (1 - ramp(3.9, 4.2, t)));

  // 2. a look into it: first water, then the same molecules take their places in the ice
  const lens = ramp(5, 5.8, t);
  if (lens > 0) {
    const x = UP ? W / 2 : 1290,
      y = UP ? 1130 : 590,
      R = UP ? 265 : 345,
      cold = ramp(7.6, 9.4, t);
    c.save();
    c.globalAlpha = lens;
    c.beginPath();
    c.arc(x, y, R * mix(0.6, 1, lens), 0, 7);
    c.fillStyle = cold > 0.5 ? '#dff1f6' : '#cfe3ef';
    c.fill();
    c.lineWidth = 8;
    c.strokeStyle = INK;
    c.stroke();
    c.clip();
    c.translate(x, y);
    const k = (0.96 * R) / ALL;
    c.scale(k, k);
    for (const m of IN) {
      const free = 1 - cold,
        mx = mix(m.wx, m.x, cold) + free * 7 * Math.sin(3.1 * t + m.n),
        my = mix(m.wy, m.y, cold) + free * 7 * Math.sin(2.7 * t + 2.3 * m.n);
      molecule(c, mx, my, mix(m.turn + 360 * chance(m.n + 7) - 180, m.turn, cold) + free * 14 * Math.sin(2.3 * t + m.n * 1.7), 1);
    }
    // the room the water took: the line stays where it is when the ice grows over it
    c.globalAlpha = ramp(5.8, 6.3, t);
    c.setLineDash([16, 12]);
    c.lineWidth = 5;
    c.beginPath();
    c.arc(0, 0, ALL * TIGHT, 0, 7);
    c.stroke();
    c.restore();
    const under = UP ? 1465 : 1010;
    say(c, 'water: close together', x, under, 44, ramp(5.9, 6.2, t) * (1 - ramp(7.5, 7.7, t)), { bold: false });
    say(c, 'ice: in rings, with gaps', x, under, 44, ramp(9.1, 9.4, t), { bold: false });
  }
  say(c, UP ? 'Frozen water takes|9 % more room' : 'Frozen water takes 9 % more room', W / 2, top, 76, ramp(9.5, 9.9, t));
}

picture2d({ width: W, height: H, draw });
document.fonts.ready.then(() => {
  window.READY = true;
});
