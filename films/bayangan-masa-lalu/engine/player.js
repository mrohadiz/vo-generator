// Pemutar aksi netral gaya: rencana berisi aksi, bukan koordinat gambar.
// Keluaran sc dibaca adapter (arus, kilat, glow, label).
import { clamp, seg } from './util.js';

export function makePlayer(plan, api) {
  const actions = plan.actions || [];
  return t => {
    const sc = { t, labels: {}, ac: [], dc: [], glow: [], flashes: [], lit: 0 };
    for (const a of actions) {
      if (t < a.t0) continue;
      switch (a.do) {
        case 'flow': {
          const tr = api.trace(a.trace); if (!tr) break;
          const t1 = a.t1 ?? 1e9;
          const k = t <= t1 ? clamp((t - a.t0) / 0.45) : clamp(1 - (t - t1) / 2.5) * (a.keep ?? 0.3);
          if (k <= 0.02) break;
          sc.dc.push({ trace: tr, head: tr.m.len, s0: 0, a: (a.a ?? 0.85) * k, decay: 1e9, floor: 0.42, v: a.speed ?? 55 });
          break;
        }
        case 'pulse': {
          const tr = api.trace(a.trace); if (!tr) break;
          const u = seg(t, a.t0, a.t0 + (a.len ?? 1.6));
          if (u <= 0) break;
          sc.dc.push({ trace: tr, head: tr.m.len * u, s0: 0, a: 1, decay: 1e9, floor: 0.6, v: 120, maxPx: 120 });
          break;
        }
        case 'arrive': {
          if (t < a.t) break;
          const f = Math.exp(-(t - a.t) * 2.2);
          if (f > 0.02) sc.flashes.push({ p: api.point(a.station), r: a.r ?? 58, a: Math.min(1, 0.9 * f + 0.12), c: { h: [255, 236, 180], g: [255, 190, 84] }, maxPx: 300 });
          break;
        }
        case 'glow': {
          const tr = api.trace(a.trace); if (!tr) break;
          const k = seg(t, a.t0, a.t0 + 0.8) * (t > (a.t1 ?? 1e9) ? clamp(1 - (t - a.t1) / 1.5) : 1);
          if (k <= 0.02) break;
          sc.glow.push({ pts: tr.pts, w: tr.w * 1.4, a: 0.4 * k * (a.a ?? 0.6) });
          break;
        }
        case 'fault': {
          const tr = api.trace(a.trace); if (!tr) break;
          const k = seg(t, a.t0, a.t1 ?? a.t0 + 3);
          if (k <= 0) break;
          sc.ac.push({ trace: tr, a: 0.6 * k, fade: a.fade ?? 110, s0: 0, s1: tr.m.len });
          break;
        }
        case 'label': sc.labels[a.slot] = seg(t, a.t0, a.t0 + (a.plot ?? 0.9)); break;
        case 'lit': sc.lit = Math.max(sc.lit, seg(t, a.t0, a.t0 + 0.8) * (a.a ?? 0.9)); break;
      }
    }
    return sc;
  };
}
