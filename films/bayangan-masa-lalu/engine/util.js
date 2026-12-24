// Fungsi kecil yang dipakai kamera dan pemutar aksi.
export const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
export const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export const seg = (t, a, b) => (t <= a ? 0 : t >= b ? 1 : sstep(a, b, t));
export const eio = u => (u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2);
