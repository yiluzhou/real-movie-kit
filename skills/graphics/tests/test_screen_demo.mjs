// Does the demo film show what the page really did, at the right moment and place?
//
//   python kit.py test test_screen_demo          about 30 s, processor only; must end with ALL RIGHT

// kit: runs=node needs=node-modules

import { execFileSync, spawnSync } from 'node:child_process';
import { readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { python, temp } from '../../../lib/moviekit.mjs';

const here = path.dirname(fileURLToPath(import.meta.url)),
  d = temp('test_screen_demo'),
  run = (...a) => spawnSync(process.execPath, [path.join(here, '../scripts/screen_demo.mjs'), ...a], { encoding: 'utf8' });
writeFileSync(
  path.join(d, 'page.html'),
  `<!doctype html><style>body{margin:0;background:#fff;height:1800px}div,input,button{position:absolute;border:0;padding:0}</style>
<button id="go" style="left:100px;top:100px;width:120px;height:60px;background:#c00" onclick="document.getElementById('box').style.background='#0a0'"></button>
<div id="box" style="left:400px;top:100px;width:100px;height:100px;background:#888"></div>
<input id="name" style="left:100px;top:300px;width:300px;height:40px;background:#eef" oninput="document.getElementById('bar').style.width=this.value.length*20+'px'">
<div id="bar" style="left:100px;top:230px;width:0;height:30px;background:#00c"></div>
<div id="deep" style="left:200px;top:1400px;width:80px;height:80px;background:#f80"></div>`,
);
writeFileSync(path.join(d, 'steps.txt'), 'page page.html 640x360   # the window\nhold 0.5\nclick "#go"\ntype "#name" "hello"\nnear "#bar" 2\nhold 0.5\nfar\nscroll "#deep"\nhold 0.4\n');
let wrong = 0;
const test = (name, good, more = '') => {
  if (!good) wrong++;
  console.log(`TEST ${good ? 'ok ' : 'BAD'} ${name}  ${more}`);
};
const r = run(path.join(d, 'steps.txt'), path.join(d, 'out.mp4'), '--size', '1280x720');
test('it runs', r.status === 0, (r.stderr || '').slice(-300));
const J = JSON.parse(readFileSync(path.join(d, 'out.json'), 'utf8'));
test('two clicks and five keys are written down', J.clicks.length === 2 && J.keys.length === 5);
writeFileSync(
  path.join(d, 'm.py'),
  `
import cv2, json, sys, numpy as np
d = sys.argv[1]
J = json.load(open(d + '/out.json'))
c, F = cv2.VideoCapture(d + '/out.mp4'), []
while True:
    g, a = c.read()
    if not g: break
    F.append(a.astype(int))
def ok(n, good, more=''):
    print('TEST %s %s  %s' % ('ok ' if good else 'BAD', n, more))
at = lambda t: F[min(len(F) - 1, int(round(t * 30)))]
green = lambda a: a[250, 850, 1] > 140 and a[250, 850, 2] < 60
ok('length', abs(len(F) / 30 - J['seconds']) < .05, '%.2f' % (len(F) / 30))
t = J['clicks'][0]
ok('grey before the click, green after it', not green(at(t - .1)) and green(at(t + .3)))
a = at(t - .05)[200:320, 200:440]                 # the button in the film
dark = np.nonzero((a.max(-1) < 50))
ok('the cursor stands on the button when it clicks', len(dark[0]) > 60 and abs(dark[1].min() + 200 - 320) < 10 and abs(dark[0].min() + 200 - 260) < 10, '%d, %d' % (dark[1].min() + 200, dark[0].min() + 200))
blue = lambda a: int(((a[:, :, 0] > 150) & (a[:, :, 2] < 60) & (a[:, :, 1] < 60)).sum())
w = [blue(at(k + .03)) for k in J['keys']]
ok('the page grows letter by letter', all(abs(v - (i + 1) * 40 * 60) < 300 for i, v in enumerate(w)), w)
k = J['keys'][-1] + 1.75
z = at(k)
m = (z[:, :, 0] > 150) & (z[:, :, 2] < 60) & (z[:, :, 1] < 60)
ok('near: twice as large', m.any() and abs(np.ptp(np.nonzero(m)[1]) + 1 - 400) < 8, int(np.ptp(np.nonzero(m)[1]) + 1) if m.any() else 'not seen')
o = (F[-1][:, :, 2] > 200) & (abs(F[-1][:, :, 1] - 136) < 25) & (F[-1][:, :, 0] < 60)
y, x = np.nonzero(o)
ok('scrolled: the place is in the middle', len(y) > 1000 and abs(y.mean() - 360) < 6, '%.0f' % y.mean() if len(y) else 'not seen')
`,
);
const py = execFileSync(python('base'), [path.join(d, 'm.py'), d], { encoding: 'utf8' }).trim();
console.log(py);
wrong += (py.match(/BAD/g) || []).length;
writeFileSync(path.join(d, 'bad.txt'), 'page page.html 640x360\nclick "#nothing"\n');
const q = run(path.join(d, 'bad.txt'), path.join(d, 'x.mp4'), '--only-plan');
test('a thing that is not there is named with its line', q.status === 1 && q.stderr.includes('line 2'));
writeFileSync(path.join(d, 'bad.txt'), 'page page.html 640x360\njump 3\n');
test('an unknown step too', run(path.join(d, 'bad.txt'), path.join(d, 'x.mp4'), '--only-plan').stderr.includes('line 2'));
if (!wrong) rmSync(d, { recursive: true, force: true });
console.log(wrong ? `WRONG: ${wrong}, see ${d}` : 'ALL RIGHT');
process.exit(wrong ? 1 : 0);
