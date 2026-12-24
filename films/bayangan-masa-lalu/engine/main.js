// Boot engine: satu halaman, satu scene. Adapter menyediakan papan; engine menyediakan waktu.
import { create } from '../adapter/index.js';
import { makeCam } from './camera.js';
import { makePlayer } from './player.js';
import { attachCaptions } from './captions.js';

const W = innerWidth, H = innerHeight;
const plan = window.PLAN;
const cv = document.getElementById('board');
const ad = create(cv, plan, W, H);

const ANCHOR = [W * 0.5, H * 0.54];
const cam = makeCam(plan, ad.point, ad.camFor, ANCHOR);
const scene = makePlayer(plan, { point: ad.point, trace: ad.trace });
const subtitle = attachCaptions(document.getElementById('sub'), plan.captions || []);

window.PLAN = plan;
window.DUR = plan.dur;
window.CUES = plan.captions || [];
window.EV = plan.audio || [];

window.render = t => {
  const c = cam(t), sc = scene(t);
  window.__cam = c; window.__sc = sc;
  ad.frame(c, sc);
  subtitle(t);
};
window.TEXTS = t => {
  window.render(t);
  return ad.texts(window.__cam, window.__sc);
};

window.render(0);
document.fonts.ready.then(() => { window.READY = true; });
