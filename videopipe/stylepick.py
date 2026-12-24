"""Memilih gaya Lemo-Opuscar untuk sebuah narasi.

Narasi dianalisa dulu oleh AI (subjek, struktur, entitas, kebutuhan bahan), lalu dicocokkan dengan
katalog gaya di `$LIB/styles/*/style.json`. Hasilnya satu gaya terpilih + dua cadangan, lengkap dengan
alasan dan risiko; gaya terpilih dipakai sebagai dasar scaffold proyek Lemo saat render.

    python -m videopipe.stylepick narasi.txt
    python -m videopipe.stylepick output/narasi_xxx.wav --json videos/<judul>/style.json

Katalog dibaca dari Lemo-Opuscar (`LIB` env, atau `~/lemo-opuscar`). Tanpa AI (`--no-ai`) pemilihan
jatuh ke pencocokan kata kunci dengan tag `uses` tiap gaya.
"""
import glob
import json
import os
import re
import sys

from . import ai

DEFAULT_LIB = os.path.expanduser("~/lemo-opuscar")
FALLBACK_STOP = {"yang", "dan", "di", "ke", "dari", "ini", "itu", "dengan", "untuk", "pada", "adalah",
                 "akan", "tidak", "juga", "karena", "dalam", "atau", "bisa", "lebih", "sudah", "saat",
                 "the", "and", "of", "to", "in", "a", "an", "for", "with", "is", "are", "on"}


class StyleError(RuntimeError):
    pass


def library(lib: str | None = None) -> str:
    """Folder Lemo-Opuscar: argumen, env LIB/LEMO_LIB, lalu ~/lemo-opuscar."""
    for cand in (lib, os.environ.get("LIB"), os.environ.get("LEMO_LIB"), DEFAULT_LIB):
        if cand and os.path.isdir(os.path.join(cand, "styles")):
            return cand
    raise StyleError("katalog gaya tidak ditemukan; set LIB ke folder Lemo-Opuscar")


def catalog(lib: str | None = None) -> list[dict]:
    """Semua gaya yang punya style.json, urut nomor katalog."""
    out = []
    for path in glob.glob(os.path.join(library(lib), "styles", "*", "style.json")):
        if os.path.basename(os.path.dirname(path)).startswith("_"):
            continue
        try:
            d = json.load(open(path))
        except (OSError, ValueError):
            continue
        if not d.get("slug"):
            continue
        out.append({"slug": d["slug"], "en": d.get("en", d["slug"]), "category": d.get("category_en", ""),
                    "uses": d.get("uses", []), "line": d.get("line", ""), "num": d.get("num", "")})
    if not out:
        raise StyleError(f"tidak ada style.json di {library(lib)}/styles")
    return sorted(out, key=lambda s: int(s["num"]) if str(s["num"]).isdigit() else 999)


SYSTEM = (
    "Kamu sutradara film pendek yang seluruh gambarnya digambar dengan kode (Lemo-Opuscar). Kamu menerima "
    "narasi Bahasa Indonesia dan katalog gaya, lalu memilih gaya yang paling cocok. Jawab hanya JSON."
)

PROMPT = """Narasi (Bahasa Indonesia) yang akan divisualkan:

\"\"\"
{text}
\"\"\"

Katalog gaya yang tersedia (slug — nama — tag topik — premis):
{catalog}

Konteks produksi: hanya ada narasi/voice-over. Tidak ada footage, foto, CAD, atau aset luar. Video
vertikal 9:16, tanpa tokoh yang menjelaskan ke kamera; isi gambar harus bisa digambar penuh dengan kode.
Gaya yang menuntut bahan nyata (rekaman arsip, foto asli, model CAD, citra satelit) hanya boleh dipilih
bila narasinya memang punya bahan itu.

Cara menilai (pakai urutan ini, jangan sekadar membaca kata "menjelaskan" di narasi):
1. Bahan = subjek. Gaya yang membuat subjek narasi menjadi bahannya sendiri paling tinggi: rantai pasok,
jaringan, aliran daya/air/data, jalur distribusi, sistem yang punya simpul dan sambungan -> papan sirkuit,
peta, diagram; bangunan/paten/mekanisme rakitan -> blueprint; angka dan tren yang benar-benar jadi
argumen -> dataviz; kegagalan alat -> teardown (hanya bila ada bahan CAD).
2. Hindari gaya pengajaran generik (whiteboard, chalkboard, papan tulis, swiss-motion, keynote) kecuali isi
narasi memang urutan konsep yang diajarkan tanpa objek fisik, atau pemerannya bicara ke kamera. Gaya itu
cocok untuk "begini cara kerja X", bukan untuk "industri ini bergantung pada satu titik".
3. Nilai lebih bila gaya bisa menjelaskan sebab-akibat lewat gerak (aliran, rambatan, putusnya jalur),
bukan lewat tulisan yang menumpuk.
4. Hormati kekhasan narasi: suasana dingin/industrial jangan dipakaikan gaya jenaka atau kekanak-kanakan;
sejarah/arsip jangan dipakaikan gaya futuristik.

Kerjakan dua tahap:
1. Analisa narasi: subjek inti, cara ia menjelaskan (kronologi, rantai sebab-akibat, daftar, mekanisme alat,
   angka), entitas konkret yang harus muncul, apakah ada data/angka, apakah butuh lompatan skala
   (dunia -> bagian kecil), suasana (dingin/netral/hangat), dan apakah narasi bergerak dari umum ke rinci.
2. Pilih satu gaya terbaik, plus dua cadangan yang tetap masuk akal. Nilai kecocokan 0-100.

Balas JSON dengan bentuk persis:
{{
 "topic": "satu kalimat",
 "structure": "kronologi|sebab-akibat|daftar|mekanisme|perbandingan|potret",
 "entities": ["entitas konkret yang wajib tampil"],
 "has_data": true/false,
 "scale_jumps": true/false,
 "tone": "dingin|netral|hangat",
 "analysis": "2-4 kalimat Bahasa Indonesia: kenapa narasi ini butuh gaya seperti apa",
 "recommended": [
   {{"slug": "slug-dari-katalog", "fit": 0-100, "why": "1-2 kalimat Bahasa Indonesia, kaitkan ke isi narasi", "risk": "satu kalimat kelemahan/risiko"}}
 ],
 "pick": "slug pilihan utama (harus sama dengan recommended[0].slug)",
 "fallbacks": ["slug cadangan 1", "slug cadangan 2"]
}}
Semua slug wajib ada di katalog di atas. Tulis `why`/`analysis` dalam Bahasa Indonesia yang lugas."""


def _validator(slugs: set[str]):
    def check(data: dict) -> None:
        pick = data.get("pick")
        if pick not in slugs:
            raise ValueError(f"slug tidak ada di katalog: {pick}")
        rec = data.get("recommended") or []
        if not rec or rec[0].get("slug") != pick:
            raise ValueError("recommended[0] harus sama dengan pick")
        for r in rec[1:]:
            if r.get("slug") not in slugs:
                raise ValueError(f"slug tidak ada di katalog: {r.get('slug')}")
        for fb in data.get("fallbacks") or []:
            if fb not in slugs:
                raise ValueError(f"slug cadangan tidak ada di katalog: {fb}")
    return check


def _catalog_block(styles: list[dict]) -> str:
    return "\n".join(f"- {s['slug']} — {s['en']} — {', '.join(s['uses'])} — {s['line']}" for s in styles)


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in FALLBACK_STOP}


def _without_ai(text: str, styles: list[dict], top: int) -> dict:
    """Cadangan tanpa AI: skor tumpang tindih kata narasi dengan tag `uses` dan premis gaya."""
    words = _tokens(text)
    scored = []
    for s in styles:
        uses = _tokens(" ".join(s["uses"]))
        line = _tokens(s["line"] + " " + s["en"])
        score = 3 * len(words & uses) + len(words & line)
        if score:
            scored.append((score, s))
    scored.sort(key=lambda x: -x[0])
    if not scored:
        raise StyleError("tidak ada gaya yang cocok tanpa AI; jalankan dengan AI")
    best = max(x[0] for x in scored)
    rec = [{"slug": s["slug"], "fit": round(100 * sc / best), "why": f"Topik narasi bersinggungan dengan {', '.join(s['uses'])}.",
            "risk": "Dipilih tanpa analisa AI; periksa kesesuaiannya secara manual."} for sc, s in scored[:top]]
    return {"topic": "", "structure": "", "entities": [], "has_data": False, "scale_jumps": False, "tone": "",
            "analysis": "Pemilihan tanpa AI: hanya mencocokkan kata kunci narasi dengan tag topik gaya.",
            "recommended": rec, "pick": rec[0]["slug"], "fallbacks": [r["slug"] for r in rec[1:]]}


def recommend(text: str, lib: str | None = None, top: int = 3, use_ai: bool = True) -> dict:
    """Analisa narasi lalu kembalikan {pick, recommended, analysis, ...} plus metadata katalog."""
    text = (text or "").strip()
    if len(text) < 40:
        raise StyleError("narasi terlalu pendek untuk dianalisa")
    styles = catalog(lib)
    slugs = {s["slug"] for s in styles}
    if use_ai:
        prompt = PROMPT.format(text=text[:12000], catalog=_catalog_block(styles))
        data, model = ai.ask_json(SYSTEM, prompt, max_tokens=2500, validate=_validator(slugs))
    else:
        data, model = _without_ai(text, styles, top), "tanpa-ai"
    by_slug = {s["slug"]: s for s in styles}
    data["recommended"] = data["recommended"][:top]
    data["model"] = model
    data["catalog"] = {"lib": library(lib), "count": len(styles)}
    for r in data["recommended"]:
        r["name"] = by_slug[r["slug"]]["en"]
        r["category"] = by_slug[r["slug"]]["category"]
    data["pick_name"] = by_slug[data["pick"]]["en"]
    return data


def save(path: str, data: dict) -> str:
    """Tulis analisa ke JSON (indent=1, lewat .part lalu os.replace)."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    tmp = path + ".part"
    with open(tmp, "w") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)
    return path


def _text_from(path: str) -> str:
    """Baca narasi dari .txt/.md atau transkrip dari .wav (Whisper lokal lewat align)."""
    if path.lower().endswith((".txt", ".md")):
        return open(path).read()
    from . import align
    heard = align.transcribe(path)
    return " ".join(w["text"] for w in heard["words"])


def report(data: dict) -> str:
    lines = [f"Gaya terpilih: {data['pick']} ({data['pick_name']})",
             f"Analisa: {data.get('analysis', '-')}"]
    if data.get("structure"):
        lines.append(f"Struktur: {data['structure']} · nada: {data.get('tone', '-')} · data: "
                     f"{'ya' if data.get('has_data') else 'tidak'} · lompatan skala: "
                     f"{'ya' if data.get('scale_jumps') else 'tidak'}")
    for i, r in enumerate(data["recommended"], 1):
        lines.append(f"{i}. {r['slug']} ({r['name']}, {r['fit']}) — {r['why']} Risiko: {r['risk']}")
    if data.get("fallbacks"):
        lines.append("Cadangan: " + ", ".join(data["fallbacks"]))
    lines.append(f"Model: {data.get('model', '-')} · katalog: {data['catalog']['count']} gaya")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Rekomendasi gaya Lemo-Opuscar dari sebuah narasi.")
    ap.add_argument("narasi", help="berkas .txt/.md, atau .wav untuk ditranskrip")
    ap.add_argument("--json", dest="out", help="simpan analisa ke berkas JSON")
    ap.add_argument("--top", type=int, default=3, help="jumlah gaya yang direkomendasikan (1-5)")
    ap.add_argument("--no-ai", action="store_true", help="pilih dengan kata kunci saja")
    ap.add_argument("--lib", help="folder Lemo-Opuscar (default: env LIB atau ~/lemo-opuscar)")
    a = ap.parse_args(argv)
    try:
        data = recommend(_text_from(a.narasi), lib=a.lib, top=max(1, min(5, a.top)), use_ai=not a.no_ai)
    except (StyleError, ai.AIError) as e:
        print(f"gagal: {e}", file=sys.stderr)
        return 1
    print(report(data))
    if a.out:
        print(f"disimpan: {save(a.out, data)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
