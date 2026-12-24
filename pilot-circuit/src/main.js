// Pilot: "ONE SOURCE" — 20.6 s of the AI-industry narration as a printed circuit board.
// 1080×1920, 30 fps. Camera: macro on the source pad → whip up the modules → hold on the valuation
// array → pull out until the whole board (and the single trunk under it) is in frame.
import { Board, setSize, camFor } from './render.js';
import { makePost } from './post.js';
import { seg, ss, eio } from '/core/lib.js';
import * as WD from './world.js';

const W = innerWidth, H = innerHeight;
setSize(W, H);

export const DUR = 20.6;
const cv = document.getElementById('board');
cv.width = W; cv.height = H;
const ctx = cv.getContext('2d');
const board = new Board(cv, WD, { unit: 9 });
const post = makePost(W, H);

const ANCHOR = [W * 0.5, H * 0.54];          // where the camera looks, in screen pixels
const pad = document.getElementById('sub');

// ---- camera --------------------------------------------------------------------------------------------------
// Every segment is a continuous move; the whips are what separate one station from the next.
const SEGS = [
  [0.0, 5.4, [600, 1878, 4.7], [600, 1728, 3.1]],        // macro on the one pad at the board edge, rising
  [5.4, 6.4, [600, 1728, 3.1], [600, 1560, 3.0]],        // rise while following, into module 1
  [6.4, 7.3, [600, 1560, 3.15], [600, 1240, 3.15]],      // whip to module 2
  [7.3, 8.2, [600, 1240, 3.15], [600, 920, 3.15]],       // whip to module 3
  [8.2, 9.2, [600, 920, 3.15], [600, 640, 2.6]],         // up to the array
  [9.2, 14.0, [600, 640, 2.45], [600, 585, 2.2]],        // locked hold, slow creep
  [14.0, 19.2, [600, 585, 2.2], [600, 1400, 0.86]],      // the pull-out
  [19.2, DUR, [600, 1400, 0.86], [600, 1400, 0.86]],
];
function cam(t) {
  let k = SEGS.findIndex(s => t < s[1]);
  if (k < 0) k = SEGS.length - 1;
  const [t0, t1, a, b] = SEGS[k];
  const u = ss(Math.max(0, Math.min(1, (t - t0) / Math.max(1e-6, t1 - t0))));
  const e = eio(u);
  const p = [a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e];
  const z = a[2] * Math.pow(b[2] / a[2], e);
  return camFor(p, ANCHOR, z, 0);
}

// ---- the board's state at t ----------------------------------------------------------------------------------
const SRC_Y = 1840, TRUNK_TOP = 640;
const headY = t => 1840 - (1840 - TRUNK_TOP) * ss(seg(t, 0.4, 9.4));
const mods = { u1: 1560, u2: 1240, u3: 920 };
const arrival = { u1: 5.7, u2: 6.7, u3: 8.0 };

function scene(t) {
  const sc = { t, labels: {}, ac: [], dc: [], glow: [], flashes: [], lit: 0 };
  const y = headY(t);
  const head = 1800 - y;                       // the trunk's measure runs from y=1800 upward
  sc.dc.push({ trace: WD.TRACES[0], head, s0: 0, a: t < 9.6 ? 1 : 0.62, decay: 260, floor: 0.3, v: 90 });
  // arriving at a module: a flash on its left pad and current in its rail
  for (const [id, at] of Object.entries(arrival)) {
    const m = WD.MODULES.find(x => x.id === id);
    if (t > at) {
      const f = Math.exp(-(t - at) * 2.2);
      if (f > 0.02) sc.flashes.push({ p: [m.x - 106, m.y], r: 46, a: Math.min(1, 0.9 * f + 0.15), c: { h: [255, 236, 180], g: [255, 190, 84] }, maxPx: 260 });
      const rail = WD.TRACES.find(r => r.id === 'rail' + id.slice(1));
      if (rail) sc.dc.push({ trace: rail, head: rail.m.len, s0: 0, a: 0.75, decay: 120, floor: 0.28, v: 40, headGlow: false });
      sc.flashes.push({ p: [m.x + 106, m.y], r: 26, a: 0.22, maxPx: 120 });
    }
  }
  // the source pad answers the opening question with one bloom
  if (t < 1.6) sc.flashes.push({ p: [SRC_Y - 0, 1834], r: 60, a: 0.5 * Math.exp(-t * 2.2) + 0.06, maxPx: 200 });
  // arrival at the valuation array
  if (t > 8.9) sc.flashes.push({ p: [600, 620], r: 90, a: Math.min(0.8, 0.25 + 0.55 * Math.exp(-(t - 8.9) * 1.4)), maxPx: 320 });
  if (t > 9.4) sc.lit = 0.9;
  // silkscreen prints: module names, then the array, then the verdict
  for (const [i, id] of ['u1', 'u2', 'u3'].entries()) sc.labels['cap' + id] = seg(t, 5.9 + i * 1.0, 7.1 + i * 1.0);
  sc.labels.bga = seg(t, 9.4, 10.6);
  sc.labels.big = seg(t, 10.2, 12.2);
  sc.labels.one = seg(t, 15.2, 17.4);
  sc.labels.sheet = seg(t, 0.4, 2.0);
  return sc;
}

// ---- subtitles -----------------------------------------------------------------------------------------------
const CUES = [
  [0.0, 4.72, 'Industri AI sebenarnya sedang dalam bahaya besar.'],
  [5.6, 13.34, 'Dunia melihat Nvidia, OpenAI, dan Google saling bersaing mencetak valuasi ribuan triliun.'],
  [13.82, DUR, 'Tapi di lapisan fisik, seluruh sistem komputasi modern hanya ditopang oleh satu tiang tunggal.'],
];
window.CUES = CUES;
function subtitle(t) {
  const c = CUES.find(c => t >= c[0] && t < c[1] + 0.001);
  pad.textContent = c ? c[2] : '';
  pad.style.opacity = c ? 1 : 0;
}

// ---- page contract -------------------------------------------------------------------------------------------
window.DUR = DUR;
window.render = t => {
  const c = cam(t), sc = scene(t);
  window.__sc = sc;
  board.frame(c, sc);
  post(ctx, { t, dof: c.z > 6 ? 0.9 : c.z > 2.5 ? 0.35 : 0.12, motes: c.z > 2.5 ? 0.9 : 0.4, px: 0, py: 0 });
  subtitle(t);
  window.__cam = c;
};
window.TEXTS = t => {
  window.render(t);
  return board.texts(cam(t), window.__sc);
};
window.EV = [
  { t: 0.9, type: 'relay' }, { t: 5.7, type: 'relay' }, { t: 6.7, type: 'relay' }, { t: 8.0, type: 'relay' },
  { t: 8.9, type: 'ding' }, { t: 10.2, type: 'scratch' }, { t: 15.2, type: 'scratch' }, { t: 19.0, type: 'relay' },
];
window.render(0);
document.fonts.ready.then(() => { window.READY = true; });
