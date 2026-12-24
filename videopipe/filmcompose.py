"""Composer satu scene: validasi rencana, siapkan folder render, lalu render.

Gerbang validasi dijalankan SEBELUM render; kalau ada yang gagal, tidak ada bingkai
yang dibakar. Pemeriksaan jam baca teks memakai readcheck.mjs milik Lemo (yang juga
mengukur kotak teks di layar sungguhan), bukan perkiraan.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = Path(os.environ.get("LIB", str(Path.home() / "lemo-opuscar")))
FONT_SRC = ROOT / "pilot-circuit" / "fonts"

GLYPHS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 !#%()+,./:=?-")


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", t.lower())


def check(plan: dict, film_dir: Path) -> list[str]:
    """Gerbang 1–6. Kembalikan daftar masalah; kosong = lolos."""
    bad: list[str] = []
    dur = float(plan.get("dur") or 0)
    if dur <= 0:
        return ["dur tidak positif"]

    st = plan.get("stations") or []
    ids = [s.get("id") for s in st]
    if not (2 <= len(st) <= 6):
        bad.append(f"jumlah station {len(st)} di luar 2..6")
    if len(set(ids)) != len(ids):
        bad.append("id station ganda")
    for s in st:
        lab = s.get("label", "")
        if not lab:
            bad.append(f"{s.get('id')}: label kosong")
        if len(lab) > 18:
            bad.append(f"{s.get('id')}: label '{lab}' lebih dari 18 karakter")
        if any(ch not in GLYPHS for ch in lab):
            bad.append(f"{s.get('id')}: label '{lab}' memakai glyph yang tidak digambar font")

    edges = plan.get("edges") or []
    if len(edges) != len(st):
        bad.append("jumlah edge harus = jumlah station (rantai penuh)")
    seen = {"src"}
    for i, e in enumerate(edges):
        if e.get("from") not in seen:
            bad.append(f"edge {e.get('id')}: sumber '{e.get('from')}' belum tercapai")
        if e.get("to") != (ids[i] if i < len(ids) else None):
            bad.append(f"edge {e.get('id')}: tujuan tidak berurutan")
        seen.add(e.get("to"))

    for a in plan.get("actions") or []:
        if not (0 <= float(a.get("t0", a.get("t", -1))) <= dur + 0.01):
            bad.append(f"aksi {a.get('do')} di luar durasi")
    for c in plan.get("camera") or []:
        if not (0 <= c["t0"] < c["t1"] <= dur + 0.01):
            bad.append(f"kamera {c['t0']}-{c['t1']} di luar durasi")
        if c["z1"] <= 0 or c["z0"] <= 0:
            bad.append("zoom kamera tidak positif")
    cam = plan.get("camera") or []
    if cam:
        if abs(cam[0]["t0"]) > 0.01 or abs(cam[-1]["t1"] - dur) > 0.05:
            bad.append("kamera tidak menutup 0..dur")
        for a, b in zip(cam, cam[1:]):
            if abs(a["t1"] - b["t0"]) > 0.06:
                bad.append(f"kamera bocor antara {a['t1']} dan {b['t0']}")

    # cakupan caption vs naskah: setiap kata naskah harus muncul, urut
    caps = plan.get("captions") or []
    if not caps:
        bad.append("caption kosong")
    for a, b in zip(caps, caps[1:]):
        if b[0] < a[0] - 0.01:
            bad.append("caption tidak urut")
        if b[0] < a[1] - 0.35:
            bad.append(f"caption bertumpuk di {b[0]:.2f}")
    if caps:
        if caps[0][0] > 0.6:
            bad.append("caption pertama terlambat")
        if caps[-1][1] > dur + 0.01:
            bad.append("caption melewati durasi")
    heard = [w for c in caps for w in c[2].replace("\n", " ").split()]
    script = [w for w in (plan.get("source", {}).get("text") or "").split()]
    if [_norm(w) for w in heard if _norm(w)] != [_norm(w) for w in script if _norm(w)]:
        bad.append("caption tidak mencakup seluruh naskah (atau ada kata hilang/urutan berubah)")

    # jam baca label: panjang teks / 15 karakter per detik + 1,5 dtk jeda
    for a in plan.get("actions") or []:
        if a.get("do") != "label" or "t1" not in a:
            continue
        lab = _label_text(plan, a["slot"])
        need = len([ch for ch in lab if not ch.isspace()]) / 15.0 + 1.5
        hold = float(a["t1"]) - float(a["t0"])
        if hold < need:
            bad.append(f"label '{lab}' hanya {hold:.2f} dtk, perlu {need:.2f} dtk")

    wav = Path(plan.get("source", {}).get("wav") or "")
    if wav.exists():
        from .filmplan import wav_duration
        d = wav_duration(wav)
        if abs(d - dur) > 0.05:
            bad.append(f"dur rencana {dur} ≠ dur wav {d:.3f}")
    else:
        bad.append(f"wav tidak ditemukan: {wav}")

    for e in plan.get("audio") or []:
        if not (0 <= float(e.get("t", -1)) <= dur + 0.01):
            bad.append(f"event audio di luar durasi: {e}")

    return bad


def _label_text(plan: dict, slot: str) -> str:
    if slot == "title":
        return plan.get("title", "")
    for s in plan.get("stations") or []:
        if s.get("id") == slot:
            return s.get("label", "")
    return ""


INDEX = """<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  @font-face {{ font-family: "Noto Sans"; src: url("/@film/fonts/NotoSans-SemiBold.woff2") format("woff2"); font-weight: 600; font-style: normal; }}
  @font-face {{ font-family: "Noto Sans"; src: url("/@film/fonts/NotoSans-Regular.woff2") format("woff2"); font-weight: 400; font-style: normal; }}
  html, body {{ margin: 0; padding: 0; background: #05190F; overflow: hidden; }}
  #board {{ position: absolute; inset: 0; width: 100%; height: 100%; display: block; }}
  #sub {{
    position: absolute; left: 96px; max-width: 840px; bottom: 118px; display: inline-block; padding: 18px 26px;
    font-family: "Noto Sans", sans-serif; font-weight: 400; font-size: 31px; line-height: 1.32;
    color: #F2EEE1; background: rgba(3, 16, 10, 0.72); border-left: 3px solid rgba(217, 178, 91, 0.85);
    white-space: pre-line; text-wrap: balance; opacity: 0; transition: none;
  }}
</style>
</head>
<body>
  <canvas id="board"></canvas>
  <div id="sub"></div>
  <script src="./plan.js"></script>
  <script type="module" src="./src/engine/main.js"></script>
</body>
</html>
"""


def materialize(plan: dict, film_dir: Path) -> Path:
    """Tulis folder render: font + engine + adapter + rencana + halaman."""
    out = film_dir / "build" / plan["scene"]
    if out.exists():
        shutil.rmtree(out)
    (out / "fonts").mkdir(parents=True)
    (out / "src" / "engine").mkdir(parents=True)
    (out / "src" / "adapter").mkdir(parents=True)

    for f in ("NotoSans-Regular.woff2", "NotoSans-SemiBold.woff2"):
        shutil.copy2(FONT_SRC / f, out / "fonts" / f)
    for f in (film_dir / "engine").glob("*.js"):
        shutil.copy2(f, out / "src" / "engine" / f.name)
    for f in (film_dir / "adapter" / "circuit-board").glob("*.js"):
        shutil.copy2(f, out / "src" / "adapter" / f.name)

    (out / "plan.js").write_text("window.PLAN = " + json.dumps(plan, ensure_ascii=False) + ";\n", encoding="utf-8")
    (out / "index.html").write_text(INDEX.format(title=plan.get("title", "")), encoding="utf-8")
    return out


def _run(cmd: list[str], cwd: Path | None = None, env: dict | None = None) -> int:
    print("$", " ".join(cmd), flush=True)
    e = dict(os.environ, **(env or {}))
    return subprocess.run(cmd, cwd=str(cwd or ROOT), env=e).returncode


def readcheck(demo: Path) -> int:
    return _run(["node", "core/render/readcheck.mjs", str(demo), "--size", "1080x1920"], cwd=LIB)


def stills(demo: Path, times: list[str]) -> int:
    return _run(["node", "core/render/still.mjs", str(demo), *times, "--size", "1080x1920",
                 "--out", str(demo / "stills")], cwd=LIB)


def render(plan: dict, film_dir: Path) -> int:
    from . import filmaudio
    out = film_dir / "out"
    out.mkdir(parents=True, exist_ok=True)
    demo = film_dir / "build" / plan["scene"]
    mix = out / f"{plan['scene']}.wav"
    filmaudio.mix(plan, mix)
    vid = out / f"{plan['scene']}.mp4"
    if _run(["node", "core/render/video.mjs", str(demo), "--fps", "30", "--workers", "4",
             "--size", "1080x1920", "--out", str(vid)], cwd=LIB) != 0:
        return 1
    final = film_dir / "out" / f"{plan['scene']}-film.mp4"
    return _run(["sh", "core/render/mux.sh", str(vid), str(mix), str(final), "30", "0"], cwd=LIB)


def main(argv: list[str] | None = None) -> int:
    from . import filmplan
    ap = argparse.ArgumentParser(prog="python -m videopipe.filmcompose")
    ap.add_argument("cmd", choices=["plan", "check", "build", "stills", "render", "all"])
    ap.add_argument("--film", default=str(ROOT / "films" / "bayangan-masa-lalu"))
    ap.add_argument("--scene", default="01")
    ap.add_argument("--times", default="3,12,30,55,78")
    a = ap.parse_args(argv)
    film = Path(a.film).resolve()
    scene_file = film / "scenes" / f"scene_{a.scene}.json"

    if a.cmd == "plan" or not scene_file.exists():
        plan = filmplan.make_plan(ROOT / "output" / "bayangan-masa-lalu" / "info.json",
                                  ROOT / "output" / "bayangan-masa-lalu" / f"scene_{a.scene}.wav",
                                  scene_no=a.scene, cache_dir=film / "align")
        filmplan.write_plan(plan, film / "scenes")
        print("rencana:", scene_file)

    plan = json.loads(scene_file.read_text(encoding="utf-8"))
    bad = check(plan, film)
    if bad:
        print("GERBANG GAGAL:", *bad, sep="\n  - ")
        return 1
    print("gerbang 1–6 lolos")

    if a.cmd == "check":
        return 0 if readcheck(materialize(plan, film)) == 0 else 1

    demo = materialize(plan, film)
    print("folder render:", demo)
    if a.cmd in ("build", "all"):
        if readcheck(demo) != 0:
            print("readcheck gagal: ada teks yang tidak cukup lama terbaca / terpotong")
            return 1
        print("readcheck lolos")
    if a.cmd in ("stills", "all"):
        stills(demo, a.times.split(","))
    if a.cmd in ("render", "all"):
        return render(plan, film)
    return 0


if __name__ == "__main__":
    sys.exit(main())
