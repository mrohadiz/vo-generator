// Adapter circuit-board: mengubah rencana scene (stations, edges) menjadi papan nyata.
// Semua koordinat dihitung di sini; planner tidak pernah menulis koordinat.
import { measure } from './geo.js';
import { box, capBank } from './parts.js';
import { mulberry } from '/core/lib.js';

const X = 600;                 // sumbu trunk, di tengah papan
const BOT = 1620;              // station pertama (paling bawah)
const TOP = 470;               // station terakhir (paling atas)
const SRC = { x: X, y: 1880 }; // pad sumber: satu-satunya pintu masuk arus
const BOX_W = 300;

export function buildWorld(plan) {
  const st = plan.stations || [];
  const n = st.length;
  const pitch = n > 1 ? (BOT - TOP) / (n - 1) : 0;
  // papan yang padat (banyak station) memakai paket yang lebih pendek, supaya tetap ada celah
  const padOff = n > 1 ? Math.min(124, pitch / 2 - 24) : 124;
  const boxH = Math.max(110, Math.min(190, 2 * (padOff - 26)));

  const BOARD = { x0: 0, y0: 0, x1: 1200, y1: 2000, r: 26, inset: 8 };
  const TRACES = [], PADS = [], SILK = [], KEEP = [], VIAS = [], DESIG = [], LABELS = [], TPADS = [], FIDS = [];

  const tr = (id, pts, w) => ({ id, pts, w, m: measure(pts) });

  // ---- station: satu paket dalam jalur trunk -------------------------------------------------
  const at = {};
  st.forEach((s, i) => {
    const y = BOT - i * pitch;
    const x = X;
    at[s.id] = [x, y];
    s._y = y; s._x = x; s._h = boxH;

    const kind = s.kind || 'module';
    const bh = boxH;
    const bw = kind === 'chip' ? BOX_W * 0.66 : BOX_W;

    PADS.push({ x, y: y + padOff, r: 30, shape: 'round', hole: 12, id: s.id + 'b' });
    PADS.push({ x, y: y - padOff, r: 30, shape: 'round', hole: 12, id: s.id + 't' });
    SILK.push({ pts: box(x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2), w: 2.8 });
    SILK.push({ pts: [[x - bw / 2, y - bh / 2 + 22], [x - bw / 2 + 22, y - bh / 2]], w: 2.2 });   // chamfer pin-1
    KEEP.push({ rect: [x - bw / 2 + 6, y - bh / 2 + 6, x + bw / 2 - 6, y + bh / 2 - 6] });
    DESIG.push({ text: (kind === 'array' ? 'TP' + (i + 1) : 'U' + (i + 1)),
                 x: x - bw / 2 + (kind === 'array' ? 16 : 46), y: y - bh / 2 + 24, cap: kind === 'array' ? 13 : 15, sw: 2.2 });
    if (kind !== 'array') DESIG.push({ text: (plan.scene_no || '01') + '-A', x: x + bw / 2 - 64, y: y - bh / 2 + 21, cap: 9, sw: 1.6 });

    if (kind === 'array') {
      // deretan test pad: kenangan yang tersimpan, dengan pita label di bawahnya
      const cols = 4, rows = 3;
      const x0 = x - bw / 2 + 78, x1 = x + bw / 2 - 40;
      const y0 = y - bh / 2 + 54, y1 = y + bh / 2 - 64;
      for (let c = 0; c < cols; c++) for (let r = 0; r < rows; r++) {
        const px = x0 + c * ((x1 - x0) / (cols - 1)), py = y0 + r * ((y1 - y0) / (rows - 1));
        TPADS.push({ x: px, y: py, w: 20, h: 20, lit: (c + r) % 3 === 0 });
        SILK.push({ circle: [px, py, 15], w: 1.5 });
      }
      LABELS.push({ id: s.id, text: s.label, x, y: y + bh / 2 - 26, cap: 14, sw: 2.4, align: 'center' });
    } else {
      // die + pin: paket yang benar-benar berisi sesuatu
      const dw = bw * 0.42, dh = bh * 0.3;
      SILK.push({ pts: box(x - dw / 2, y - dh / 2 - 6, x + dw / 2, y + dh / 2 - 6), w: 1.6 });
      for (const [px, py] of [[x - dw / 2, y - dh / 2 - 6], [x + dw / 2, y - dh / 2 - 6],
                              [x - dw / 2, y + dh / 2 - 6], [x + dw / 2, y + dh / 2 - 6]])
        SILK.push({ pts: [[px, py], [px + (px < x ? -1 : 1) * 12, py + (py < y ? -12 : 12)]], w: 1.4 });
      const pinN = 7, ph = 11, pw = 22;
      for (let k = 0; k < pinN; k++) {
        const py = y - bh / 2 + 34 + k * ((bh - 62) / (pinN - 1));
        for (const side of [-1, 1]) PADS.push({ x: x + side * (bw / 2 - 15), y: py, w: pw, h: ph, shape: 'rect', r: 3 });
      }
      SILK.push({ circle: [x - bw / 2 + 20, y + bh / 2 - 18, 5], w: 2 });
      LABELS.push({ id: s.id, text: s.label, x, y: y + bh * 0.2, cap: 14, sw: 2.4, align: 'center' });
    }
  });

  // ---- edges: jalur arus antar station -------------------------------------------------------
  const edges = plan.edges || [];
  edges.forEach((e, i) => {
    let pts;
    if (e.from === 'src') pts = [[SRC.x, SRC.y - 40], [X, at[e.to][1] + padOff]];
    else {
      const ya = at[e.from][1] - padOff;                  // keluar dari pad atas station bawah
      const yb = at[e.to][1] + padOff;                    // masuk ke pad bawah station atas
      const gap = Math.abs(st.findIndex(s => s.id === e.to) - st.findIndex(s => s.id === e.from));
      const lane = gap > 1 ? (i % 2 ? 1 : -1) : 0;        // edge bercabang memakai lane
      pts = lane ? [[X, ya], [X, ya - 40], [X + lane * 54, ya - 70], [X + lane * 54, yb + 60], [X, yb + 30], [X, yb]]
                 : [[X, ya], [X, yb]];
    }
    TRACES.push(tr(e.id, pts, e.w || 14));
  });

  // ---- bus memori di antara dua paket: benar-benar menghubungkan kedua station ---------------
  for (let i = 0; i < n - 1; i++) {
    const y0 = at[st[i].id][1] - padOff, y1 = at[st[i + 1].id][1] + padOff;
    for (const [k, x] of [330, 392, 808, 870].entries()) {
      const bx = x < X ? x - 26 : x + 26;
      TRACES.push(tr(`mem${i}_${k}`, [[bx, y1 + 8], [x, y1 + 34], [x, y0 - 34], [bx, y0 - 8]], 4.5));
      PADS.push({ x: bx, y: y1 + 8, r: 6, shape: 'round', hole: 2.4 });
      PADS.push({ x: bx, y: y0 - 8, r: 6, shape: 'round', hole: 2.4 });
    }
  }

  // ---- bus samping + bank kapasitor: tiap station punya beban di sisinya ---------------------
  const r2 = mulberry(31);
  for (const s of st) {
    for (const side of [-1, 1]) {
      const cx = s._x + side * 250;
      const cb = capBank(cx - 30, s._y + 26, 3, 30, 18, 1.6, -1);
      PADS.push(...cb.pads); SILK.push(...cb.silk);
      for (const pts of cb.traces) TRACES.push(tr('cb' + Math.round(cx) + '_' + Math.round(pts[0][1]) + '_' + Math.round(pts[1][1]), pts, 3.6));
      // stub dari rail kapasitor ke tepi paket: beban ini benar-benar milik station itu
      TRACES.push(tr('cbLink' + Math.round(cx) + '_' + Math.round(s._y),
        [[cx - 30, s._y + 26 - 18 * 1.7], [s._x + side * (BOX_W / 2 + 8), s._y + 26 - 18 * 1.7]], 4));
    }
  }
  for (const s of [-1, 1]) {
    const x = s < 0 ? 150 : 1050;
    const pts = [[x, 420], [x, 1750], [x + s * 46, 1796]];
    TRACES.push(tr('bus' + s, pts, 5));
    PADS.push({ x: pts[0][0], y: pts[0][1], r: 9, shape: 'round', hole: 3.4 });
    PADS.push({ x: pts[2][0], y: pts[2][1], r: 9, shape: 'round', hole: 3.4 });
    TRACES.push(tr('bus2' + s, [[s < 0 ? 232 : 968, 520], [s < 0 ? 232 : 968, 1660], [s < 0 ? 300 : 900, 1600]], 3.6));
  }

  // fiducial: tiga tanda pasang di sudut papan
  FIDS.push([104, 320], [1096, 320], [104, 1860]);

  // sheet block + judul besar (digambar pada pull-out)
  SILK.push({ pts: box(60, 60, 660, 140), w: 2 });
  LABELS.push({ id: 'sheet', text: (plan.scene_no || '01') + ' / REV A', x: 78, y: 100, cap: 13, sw: 2.2 });
  LABELS.push({ id: 'title', text: plan.title || '', x: X, y: 250, cap: 26, sw: 3.2, align: 'center' });

  // pad sumber
  PADS.push({ x: SRC.x, y: SRC.y, w: 104, h: 78, r: 12, shape: 'rect', hole: 0, id: 'src' });
  SILK.push({ pts: box(SRC.x - 96, SRC.y - 74, SRC.x + 96, SRC.y + 62), w: 2.8 });
  DESIG.push({ text: 'J1', x: SRC.x - 92, y: SRC.y - 96, cap: 18, sw: 2.8 });

  // via jahitan di seluruh pour
  const rnd = mulberry(7);
  const inside = (x, y) => st.some(s => Math.abs(x - s._x) < BOX_W / 2 + 26 && Math.abs(y - s._y) < boxH / 2 + 26);
  function stitch() {
    const out = [];
    for (let x = 54; x < 1160; x += 40) for (let y = 70; y < 1970; y += 40) {
      if (Math.abs(x - X) < 92) continue;
      if (inside(x, y)) continue;
      if (rnd() < 0.34) out.push([x + (rnd() - 0.5) * 10, y + (rnd() - 0.5) * 10]);
    }
    return out;
  }
  function fence() {
    const out = [];
    for (const t of TRACES) if (t.id.startsWith('e')) {
      const y0 = Math.min(t.pts[0][1], t.pts[t.pts.length - 1][1]);
      const y1 = Math.max(t.pts[0][1], t.pts[t.pts.length - 1][1]);
      for (let y = y0 + 8; y < y1 - 6; y += 30) for (const a of [-1, 1]) out.push([t.pts[0][0] + a * (t.w / 2 + 9), y]);
    }
    return out;
  }

  return {
    BOARD, CLR: 6, VIA_R: 4.2, FENCE_R: 3.2,
    SRC, STATIONS: st, PAD_OFF: padOff, BOX_H: boxH,
    TRACES, PADS, SILK, KEEP, VIAS, DESIG, LABELS, TPADS, FIDS,
    stitch, fence,
    order: st.map(s => s.id),
    top: n ? st[n - 1]._y : TOP, bottom: n ? st[0]._y : BOT,
  };
}
