// Kamera netral gaya: hanya menginterpolasi titik + zoom dari rencana.
// camFor (adapter) yang tahu arti sebuah titik di papan.
import { clamp, eio } from './util.js';

export function makeCam(plan, point, camFor, anchor) {
  const segs = (plan.camera || []).map(s => ({
    t0: s.t0, t1: s.t1, move: s.move || 'rise',
    a: point(s.from || s.at), b: point(s.at), z0: s.z0, z1: s.z1,
  }));
  return t => {
    let k = segs.findIndex(s => t < s.t1);
    if (k < 0) k = segs.length - 1;
    const s = segs[k];
    if (!s) return camFor([600, 1000], anchor, 1, 0);
    const u = clamp((t - s.t0) / Math.max(1e-6, s.t1 - s.t0));
    const e = s.move === 'creep' ? u : eio(u);
    const p = [s.a[0] + (s.b[0] - s.a[0]) * e, s.a[1] + (s.b[1] - s.a[1]) * e];
    const z = s.z0 * Math.pow(s.z1 / s.z0, e);
    return camFor(p, anchor, z, 0);
  };
}
