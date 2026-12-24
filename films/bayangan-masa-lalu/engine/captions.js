// Caption: teks asli pada waktu hasil alignment, bukan teks yang dikarang model.
export function attachCaptions(el, cues) {
  let last = null;
  return t => {
    const c = cues.find(c => t >= c[0] && t < c[1] - 1e-6);
    const txt = c ? c[2] : '';
    if (txt === last) return;
    last = txt;
    el.textContent = txt;
    el.style.opacity = txt ? '1' : '0';
  };
}
