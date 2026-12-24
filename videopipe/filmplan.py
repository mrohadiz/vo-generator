"""Rencana satu scene film narasi: dari naskah + rekaman suara menjadi JSON.

Yang dihasilkan hanya DATA (station, edge, aksi, kamera, caption, event audio).
Tidak ada kode gambar dan tidak ada koordinat di sini; adapter yang memetakan.
Deterministik: tanpa AI, semua pilihan jatuh ke aturan yang bisa diulang.
"""
from __future__ import annotations

import json
import re
import wave
from pathlib import Path

from . import align as align_mod
from . import beats as beats_mod

# Kata yang tidak pernah menjadi nama station.
STOP = set("""yang dan di ke dari untuk dengan itu ini aku saya kamu kita ia dia tidak tak tapi tetapi
saat ketika sudah akan selalu lagi ada adalah dalam pada oleh karena juga bisa hanya lebih sangat baru
jadi atau para sang si pun lah kah nya ku mu sebuah satu semua masih pernah harus ingin mau agar supaya
bila jika kalau walau meski sehingga namun tetapi lalu kemudian sekarang dulu nanti apakah apa siapa
bagaimana mengapa kenapa akuu telah belum bukan bukanlah menjadi membuat terasa terlihat hadir
seperti sebagai antara terhadap tanpa sampai sejak hingga per hal cara orang sesuatu""".split())

# Kata tema → label silkscreen (huruf besar, aman glyph).
THEME = {
    "bayangan": "BAYANGAN", "kenangan": "KENANGAN", "pesan": "PESAN", "perhatian": "PERHATIAN",
    "langit": "LANGIT", "cinta": "CINTA", "rasa": "RASA", "perasaan": "PERASAAN",
    "sunyi": "SUNYI", "harapan": "HARAPAN", "luka": "LUKA", "hubungan": "HUBUNGAN",
    "masa": "MASA LALU", "sendiri": "SENDIRI", "rindu": "RINDU", "hati": "HATI",
    "kehilangan": "KEHILANGAN", "diri": "DIRI", "ingatan": "INGATAN", "waktu": "WAKTU",
    "jarak": "JARAK", "diam": "DIAM", "pulang": "PULANG", "pergi": "PERGI",
}

LABEL_MAX = 18
CUE_MAX_CHARS = 86
CUE_MAX_SEC = 6.5
Z_MACRO = 3.0


def wav_duration(path: str | Path) -> float:
    with wave.open(str(path), "rb") as f:
        return f.getnframes() / float(f.getframerate())


def _words(text: str) -> list[str]:
    return [w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ]+", text)]


def _label(text: str, freq: dict[str, int], used: set[str]) -> str:
    """Nama station: kata tema kalau ada, kalau tidak kata isi yang paling sering."""
    cand: dict[str, float] = {}
    seen_here: set[str] = set()
    for k in _words(text):
        if len(k) < 4 or k in STOP or k in seen_here:
            continue
        seen_here.add(k)
        score = (6.0 if k in THEME else 0.0) + min(3.0, freq.get(k, 0) * 0.7) + min(1.5, len(k) * 0.1)
        cand[k] = score
    for k, _ in sorted(cand.items(), key=lambda kv: (-kv[1], kv[0])):
        lab = THEME.get(k, k.upper())[:LABEL_MAX]
        if lab not in used:
            used.add(lab)
            return lab
    n = 1
    while f"BAGIAN {n}" in used:
        n += 1
    used.add(f"BAGIAN {n}")
    return f"BAGIAN {n}"


def _cues(words: list[dict], sents: list[dict], dur: float) -> list[list]:
    """Caption = potongan kalimat, maksimal dua baris; waktu dari per kata."""
    out: list[list] = []
    for s in sents:
        chunk: list[dict] = []
        def flush():
            if not chunk:
                return
            txt = " ".join(w["text"] for w in chunk).strip()
            t0 = max(0.0, round(chunk[0]["start"] - 0.12, 2))
            t1 = min(dur, round(chunk[-1]["end"] + 0.45, 2))
            if txt and t1 > t0 + 0.4:
                out.append([t0, t1, _two_lines(txt)])
            chunk.clear()
        for w in words[s["first"]: s["last"] + 1]:
            if chunk:
                chars = sum(len(x["text"]) + 1 for x in chunk)
                if chars + len(w["text"]) > CUE_MAX_CHARS or w["end"] - chunk[0]["start"] > CUE_MAX_SEC:
                    flush()
            chunk.append(w)
        flush()
    # cue tidak boleh bertumpuk: potong ekor di awal cue berikutnya
    for i in range(len(out) - 1):
        if out[i][1] > out[i + 1][0]:
            out[i][1] = round(out[i + 1][0], 2)
    return [c for c in out if c[1] > c[0] + 0.3]


def _two_lines(txt: str) -> str:
    """Bagi rata jadi dua baris kalau kepanjangan; kalau tidak, satu baris."""
    if len(txt) <= 44:
        return txt
    words = txt.split()
    best, best_d = None, 1e9
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        d = abs(len(a) - len(b))
        if d < best_d and len(a) <= 50 and len(b) <= 50:
            best, best_d = (a, b), d
    return f"{best[0]}\n{best[1]}" if best else txt


def make_plan(info_path: str | Path, wav_path: str | Path, scene_no: str = "01",
              title: str | None = None, use_ai: bool = False, cache_dir: str | Path | None = None,
              model_size: str = "small") -> dict:
    info = json.loads(Path(info_path).read_text(encoding="utf-8"))
    lines = info["lines"][scene_no]
    script = info["scenes"][scene_no]
    scene_title = (title or info.get("title") or "").strip()

    cache = Path(cache_dir) / f"scene_{scene_no}.json" if cache_dir else None
    if cache and cache.exists():
        al = json.loads(cache.read_text(encoding="utf-8"))
    else:
        al = align_mod.align(str(wav_path), lines, model_size=model_size)
        if cache:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(al, ensure_ascii=False), encoding="utf-8")

    dur = round(float(al["duration"]), 3)
    words = al["words"]
    bt = beats_mod.make_beats(words, dur, script, use_ai=use_ai)
    bl = bt["beats"]
    sents = bt["sentences"]

    freq: dict[str, int] = {}
    for w in _words(script):
        freq[w] = freq.get(w, 0) + 1

    # ---- station: satu per denyut, dari bawah ke atas -------------------------------------
    used: set[str] = set()
    stations, edges, actions, audio = [], [], [], []
    for i, b in enumerate(bl):
        sid = f"s{i}"
        kind = "array" if i == len(bl) - 1 and len(bl) > 2 else "module"
        stations.append({"id": sid, "label": _label(b["text"], freq, used), "kind": kind})
        edges.append({"id": f"e{i}", "from": "src" if i == 0 else f"s{i - 1}", "to": sid,
                      "w": 15 if i == 0 else 13})
        audio.append({"t": round(b["start"] + 1.5, 2), "type": "relay"})

    # ---- aksi: arus mengalir di sepanjang denyut, tiba, lalu label tercetak ----------------
    deco = ["busL-1", "busM1", "busL1", "busM-1"]
    for i, b in enumerate(bl):
        sid = f"s{i}"
        t0, t1 = float(b["start"]), float(b["end"])
        actions.append({"do": "flow", "trace": f"e{i}", "t0": round(t0, 2), "t1": round(t1, 2), "a": 0.82})
        actions.append({"do": "pulse", "trace": f"e{i}", "t0": round(t0 + 0.2, 2), "len": 1.5})
        actions.append({"do": "arrive", "station": sid, "t": round(t0 + 1.7, 2), "r": 62})
        actions.append({"do": "label", "slot": sid, "t0": round(t0 + 2.1, 2), "plot": 0.9,
                        "t1": round(t1, 2)})
        actions.append({"do": "glow", "trace": deco[i % len(deco)], "t0": round(t0 + 0.6, 2),
                        "t1": round(t1, 2), "a": 0.55})
    # retak: arus yang tidak sampai, tepat sebelum tarikan akhir
    actions.append({"do": "fault", "trace": f"e{max(0, len(bl) - 1)}", "t0": round(dur - 7.4, 2),
                    "t1": round(dur - 4.6, 2), "fade": 120})
    actions.append({"do": "label", "slot": "sheet", "t0": 0.6, "plot": 1.4})
    actions.append({"do": "lit", "t0": round(dur - 6.4, 2), "a": 0.9})
    actions.append({"do": "label", "slot": "title", "t0": round(dur - 4.3, 2), "plot": 1.3})
    audio += [{"t": round(dur - 4.6, 2), "type": "sweep"}, {"t": round(dur - 4.2, 2), "type": "ding"},
              {"t": 0.8, "type": "relay"}]

    # ---- kamera: turun di sumber, naik station demi station, lalu tarik keluar --------------
    settle = 2.4
    camera = [{"t0": 0.0, "t1": settle, "move": "ride", "from": "src", "at": "s0",
               "z0": 5.4, "z1": Z_MACRO + 0.1}]
    for i, b in enumerate(bl):
        sid = f"s{i}"
        h0 = settle if i == 0 else round(float(b["start"]) + 0.7, 2)
        if i + 1 < len(bl):
            h1 = round(max(h0 + 1.0, float(bl[i + 1]["start"]) - 0.5), 2)
        else:
            h1 = round(dur - 4.8, 2)
        camera.append({"t0": h0, "t1": h1, "move": "creep", "at": sid, "z0": Z_MACRO, "z1": Z_MACRO - 0.12})
        if i + 1 < len(bl):
            camera.append({"t0": h1, "t1": round(h1 + 1.2, 2), "move": "rise",
                           "from": sid, "at": f"s{i + 1}", "z0": Z_MACRO - 0.12, "z1": Z_MACRO + 0.2})
    camera.append({"t0": round(dur - 4.8, 2), "t1": round(dur - 1.4, 2), "move": "pull_out",
                   "from": f"s{len(bl) - 1}", "at": "whole", "z0": Z_MACRO, "z1": 0.82})
    camera.append({"t0": round(dur - 1.4, 2), "t1": dur, "move": "creep", "at": "whole", "z0": 0.82, "z1": 0.82})

    plan = {
        "title": scene_title.upper(),
        "scene": f"scene_{scene_no}",
        "scene_no": scene_no,
        "dur": dur,
        "source": {"text": script, "wav": str(wav_path)},
        "stations": stations,
        "edges": edges,
        "actions": actions,
        "camera": camera,
        "captions": _cues(words, sents, dur),
        "audio": sorted(audio, key=lambda a: a["t"]),
    }
    return plan


def write_plan(plan: dict, out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    scene_file = out / f"{plan['scene']}.json"
    scene_file.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    film_file = out.parent / "film.json"
    film = {
        "title": plan["title"], "fps": 30, "size": [1080, 1920],
        "scenes": [{"id": plan["scene"], "plan": f"scenes/{scene_file.name}",
                    "wav": plan["source"]["wav"], "dur": plan["dur"]}],
    }
    film_file.write_text(json.dumps(film, ensure_ascii=False, indent=1), encoding="utf-8")
    return scene_file, film_file
