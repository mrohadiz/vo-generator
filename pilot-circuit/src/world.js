// Board: "AI compute" as a printed circuit board seen from above.
// The whole chain sits on a single vertical trunk fed by one pad at the bottom.
import { measure } from './geo.js';
import { chip, box } from './parts.js';
import { mulberry } from '/core/lib.js';

export const BOARD = { x0: 0, y0: 0, x1: 1200, y1: 2000, r: 26, inset: 8 };
export const CLR = 6, VIA_R = 4.2, FENCE_R = 3.2;

const SRC = { x: 600, y: 1840 };            // the one source pad
export const MODULES = [
  { id: 'u1', x: 600, y: 1560, cap: 'AI ACCEL' },
  { id: 'u2', x: 600, y: 1240, cap: 'MODEL LAB' },
  { id: 'u3', x: 600, y: 920, cap: 'CLOUD' },
];
const BGA = { x0: 420, y0: 300, x1: 780, y1: 620 };   // pad array: the valuations

const tr = (id, pts, w) => ({ id, pts, w, m: measure(pts) });

export const TRACES = [
  tr('trunk', [[SRC.x, SRC.y - 40], [SRC.x, BGA.y1 + 20]], 15),
  // memory buses that really run beside the trunk, from the array down to the modules
  tr('mem1', [[360, 660], [360, 1120], [300, 1180], [300, 1480], [360, 1540]], 6),
  tr('mem2', [[400, 660], [400, 1100], [460, 1160], [460, 1460], [400, 1520]], 6),
  tr('mem3', [[840, 660], [840, 1100], [780, 1160], [780, 1460], [840, 1520]], 6),
  tr('mem4', [[880, 660], [880, 1120], [940, 1180], [940, 1480], [880, 1540]], 6),
  // idle buses: other routes that really exist in the subject (memory, power)
  ...[-1, 1].map(s => tr('bus' + s, [[160, s < 0 ? 760 : 700], [160, s < 0 ? 1760 : 1700]], 5)),
  ...[-1, 1].map(s => tr('bus2' + s, [[1040, s < 0 ? 760 : 700], [1040, s < 0 ? 1760 : 1700]], 4)),
  ...[-1, 1].map(s => tr('bus3' + s, [[230, s < 0 ? 860 : 800], [230, s < 0 ? 1690 : 1630], [300, s < 0 ? 1620 : 1560]], 4)),
  ...[-1, 1].map(s => tr('bus4' + s, [[970, s < 0 ? 860 : 800], [970, s < 0 ? 1690 : 1630], [900, s < 0 ? 1620 : 1560]], 4)),
];

export const PADS = [{ x: SRC.x, y: SRC.y, w: 104, h: 78, r: 12, shape: 'rect', hole: 0, id: 'src' }];
export const SILK = [], KEEP = [], VIAS = [], DESIG = [], LABELS = [], TPADS = [];

for (const m of MODULES) {
  // a package in series with the trunk: the trunk enters its bottom pad and leaves its top pad
  PADS.push({ x: m.x, y: m.y - 124, r: 30, shape: 'round', hole: 12, id: m.id + 't' });
  PADS.push({ x: m.x, y: m.y + 124, r: 30, shape: 'round', hole: 12, id: m.id + 'b' });
  SILK.push({ pts: box(m.x - 128, m.y - 92, m.x + 128, m.y + 92), w: 2.8 });
  SILK.push({ pts: [[m.x - 128, m.y - 62], [m.x - 98, m.y - 92]], w: 2.2 });        // pin-1 chamfer
  SILK.push({ circle: [m.x - 106, m.y + 62, 7], w: 2.2 });
  KEEP.push({ rect: [m.x - 122, m.y - 86, m.x + 122, m.y + 86] });
  DESIG.push({ text: 'U' + (MODULES.indexOf(m) + 1), x: m.x - 134, y: m.y - 102, cap: 16, sw: 2.4 });
  DESIG.push({ text: 'AI-2026', x: m.x - 74, y: m.y - 34, cap: 10, sw: 1.8 });
  DESIG.push({ text: 'WK12', x: m.x - 74, y: m.y - 8, cap: 10, sw: 1.8 });
  LABELS.push({ id: 'cap' + m.id, text: m.cap, x: m.x + 140, y: m.y + 6, cap: 15, sw: 2.4 });
}

// decoupling parts along the trunk: 0603 chips, real footprints, seeded positions
{
  const r2 = mulberry(31);
  for (const y of [1450, 1320, 1130, 1000, 830]) for (const x of [430, 770]) {
    const c = chip([x + (r2() - 0.5) * 16, y + (r2() - 0.5) * 24], 13, 20, 12, { sw: 1.5 });
    PADS.push(...c.pads); SILK.push(...c.silk); KEEP.push(...c.keep);
  }
}

// the pad array at the top: 5 x 4 test pads, each one a company's valuation
for (let i = 0; i < 5; i++) for (let j = 0; j < 4; j++) {
  const x = BGA.x0 + 12 + i * ((BGA.x1 - BGA.x0 - 24) / 4), y = BGA.y0 + 12 + j * ((BGA.y1 - BGA.y0 - 24) / 3);
  TPADS.push({ x, y, w: 34, h: 34, lit: j === 0 });
  SILK.push({ circle: [x, y, 26], w: 2 });
}
SILK.push({ pts: box(BGA.x0, BGA.y0, BGA.x1, BGA.y1), w: 2.6 });
LABELS.push({ id: 'bga', text: 'VALUATION', x: BGA.x0, y: BGA.y0 - 46, cap: 16, sw: 2.4 });
LABELS.push({ id: 'big', text: '3.4T', x: BGA.x0 - 10, y: BGA.y1 + 104, cap: 46, sw: 5 });

// the one source: heavy copper bar around the pad, a designator and the verdict label (printed late)
SILK.push({ pts: box(SRC.x - 96, SRC.y - 74, SRC.x + 96, SRC.y + 62), w: 2.8 });
DESIG.push({ text: 'J1', x: SRC.x - 92, y: SRC.y - 92, cap: 18, sw: 2.8 });
LABELS.push({ id: 'one', text: 'ONE SOURCE', x: SRC.x - 96, y: SRC.y + 96, cap: 22, sw: 3 });
LABELS.push({ id: 'sheet', text: 'AI COMPUTE / SHEET 1/1 / REV A', x: 74, y: 96, cap: 13, sw: 2.2 });

// title block in the top-left corner, like a real drawing
SILK.push({ pts: box(60, 60, 620, 128), w: 2 });

// texture: stitching vias on the pour, seeded so the board is the same every frame
const rnd = mulberry(7);
export function stitch() {
  const out = [];
  for (let x = 54; x < 1160; x += 40) for (let y = 70; y < 1970; y += 40) {
    if (Math.abs(x - 600) < 105 && y > 180) continue;
    if (Math.abs(x - 600) < 160 && y > 780 && y < 1660) continue;
    if (rnd() < 0.34) out.push([x + (rnd() - 0.5) * 10, y + (rnd() - 0.5) * 10]);
  }
  return out;
}
export function fence() {
  const out = [];
  for (let y = 700; y < 1780; y += 36) for (const a of [-1, 1]) out.push([600 + a * 32, y]);
  for (const t of TRACES) for (const [x, y] of t.pts) for (const a of [-1, 1]) out.push([x + a * (t.w / 2 + 9), y]);
  return out;
}
