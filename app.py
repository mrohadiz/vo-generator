#!/usr/bin/env python3
"""
app.py - Multi-Engine Studio Narasi TTS Indonesia.
Mendukung 3 engine:
1. Supertonic (Super cepat, 44.1kHz, preset M1..M5 & F1..F5)
2. Pocket-TTS (Kloning karakter suara dari suara-kloning/)
3. Gemini TTS (cloud; langsung atau lewat OmniRoute) dan Drama 3 (cloud, per tokoh di mode teater)
"""

import os
import sys
import time
import datetime
import json
import re
import threading
import queue
import uuid
import shutil
from copy import deepcopy
import numpy as np
import soundfile as sf
from flask import Flask, render_template, request, jsonify, send_from_directory, send_file

import cleaner
import director
import drama3
import gemini_tts

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SUARA_DIR = os.path.join(BASE_DIR, "suara-kloning")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
APP_DIR = os.path.join(BASE_DIR, "static", "app")   # hasil build React (frontend/)
os.makedirs(OUTPUT_DIR, exist_ok=True)

app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"), static_folder=None)

# --- Engine 1: Pocket-TTS ---
POCKET_CONFIG = (
    "hf://anak10thn/pocket-tts-indonesian/indonesian_6l.yaml"
    "@382fe85ca848546efb04bf1b7fdba78c6396e2ce"
)
# Nilai terbaik menurut kartu model anak10thn/pocket-tts-indonesian (WER median 9,1% vs 13,3% pada -4,0)
POCKET_EOS_THRESHOLD = float(os.environ.get("POCKET_EOS_THRESHOLD", "-6.0"))
# Suhu sampling Pocket-TTS. Kosong = ikut model (0,3). Lebih tinggi (mis. 0,45-0,6) = intonasi lebih
# bervariasi/ekspresif, tetapi risiko artefak dan salah baca ikut naik. Set lewat env POCKET_TEMP.
POCKET_TEMP = os.environ.get("POCKET_TEMP", "").strip()
try:
    POCKET_DEFAULT_TEMP = max(0.1, min(1.2, float(POCKET_TEMP))) if POCKET_TEMP else 0.3
except ValueError:
    POCKET_DEFAULT_TEMP = 0.3
POCKET_DEFAULT_DECODE_STEPS = 1
# Batas token per potongan. Default pustaka 50 (dipakai sebelum ini) menghasilkan potongan ~49 token;
# pada model 6L Indonesia potongan sepanjang itu bisa melompati kata atau menyisipkan jeda hening panjang.
# 40 memecah kalimat panjang di tanda baca tanpa menambah terlalu banyak titik sambung.
POCKET_MAX_TOKENS = max(16, int(os.environ.get("POCKET_MAX_TOKENS", "40")))
pocket_model = None
pocket_sr = 24000
pocket_state_suara = {}
_pocket_last_params = {"temp": None, "decode_steps": None}

# --- Engine 2: Supertonic ---
supertonic_tts = None
SUPERTONIC_VOICES = [
    {"id": "M1", "name": "M1 - Pria (Standar Narator)", "gender": "male"},
    {"id": "M2", "name": "M2 - Pria (Santai)", "gender": "male"},
    {"id": "M3", "name": "M3 - Pria (Berat & Dalam)", "gender": "male"},
    {"id": "M4", "name": "M4 - Pria (Resmi / Berita)", "gender": "male"},
    {"id": "M5", "name": "M5 - Pria (Hangat)", "gender": "male"},
    {"id": "F1", "name": "F1 - Wanita (Jelas / Presenter)", "gender": "female"},
    {"id": "F2", "name": "F2 - Wanita (Lembut)", "gender": "female"},
    {"id": "F3", "name": "F3 - Wanita (Ceria)", "gender": "female"},
    {"id": "F4", "name": "F4 - Wanita (Formal)", "gender": "female"},
    {"id": "F5", "name": "F5 - Wanita (Ekspresif)", "gender": "female"},
]

# --- Suara kloning Supertonic ---
# File JSON gaya suara (style_ttl + style_dp) diletakkan manual di voices/supertonic/,
# mis. hasil pipeline https://github.com/Mimocro/supertonic-voice-cloning (butuh GPU CUDA).
CUSTOM_VOICE_DIR = os.path.join(BASE_DIR, "voices", "supertonic")
_custom_voice_cache = {"sig": None, "voices": []}


def _scan_custom_voices():
    """Baca voices/supertonic/*.json; berkas yang bukan style Supertonic 3 dilewati."""
    found = []
    try:
        names = sorted(os.listdir(CUSTOM_VOICE_DIR))
    except OSError:
        return found
    for fn in names:
        if not fn.lower().endswith(".json"):
            continue
        path = os.path.join(CUSTOM_VOICE_DIR, fn)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            dims_ttl = list((data.get("style_ttl") or {}).get("dims") or [])
            dims_dp = list((data.get("style_dp") or {}).get("dims") or [])
            if dims_ttl != [1, 50, 256] or dims_dp != [1, 8, 16]:
                raise ValueError("dimensi style_ttl/style_dp bukan milik Supertonic 3")
        except Exception as e:
            print(f"⚠️  Suara kloning dilewati: {fn} ({e})", flush=True)
            continue
        stem = os.path.splitext(fn)[0]
        slug = re.sub(r"[^A-Za-z0-9]+", "_", stem).strip("_") or "voice"
        found.append({
            "id": f"custom_{slug}",
            "name": f"{stem.replace('_', ' ').strip()} (kloning)",
            "path": path,
        })
    return found


def custom_supertonic_voices():
    """Daftar suara kloning; dipindai ulang otomatis saat isi folder berubah."""
    try:
        sig = os.stat(CUSTOM_VOICE_DIR).st_mtime_ns
    except OSError:
        return []
    if _custom_voice_cache["sig"] != sig:
        _custom_voice_cache["voices"] = _scan_custom_voices()
        _custom_voice_cache["sig"] = sig
    return list(_custom_voice_cache["voices"])


def supertonic_voice_options():
    """Preset bawaan + suara kloning untuk dropdown."""
    voices = [dict(v) for v in SUPERTONIC_VOICES]
    for v in custom_supertonic_voices():
        voices.append({"id": v["id"], "name": v["name"], "gender": "custom", "custom": True})
    return voices


# Global lock untuk menjaga eksekusi sintesis aman di CPU
lock_sintesis = threading.Lock()

# --- Antrian pekerjaan (satu pekerja) --------------------------------------
# Job disimpan di memori DAN dicadangkan ke queue_state.json setiap kali statusnya
# berubah. Saat server dinyalakan ulang, job yang masih menunggu/terputus dimasukkan
# kembali ke antrian, jadi restart (termasuk hot reload) tidak lagi menghilangkan job.
JOB_QUEUE: "queue.Queue[dict]" = queue.Queue()
JOB_STORE: dict = {}
job_store_lock = threading.Lock()
JOB_HISTORY_LIMIT = int(os.environ.get("JOB_HISTORY_LIMIT", "200"))
QUEUE_STATE_PATH = os.path.join(BASE_DIR, "queue_state.json")


def _now() -> float:
    return time.time()


# Perkiraan waktu proses per kata, per mesin (detik). Nilai awal kasar; setiap job yang
# selesai memperbarui angkanya (rata-rata bergerak) dan disimpan bersama antrian.
QUEUE_SPW = {"supertonic": 0.9, "pocket_tts": 4.0, "gemini_tts": 0.9, "gemini_gw": 0.6, "theater": 1.0}


def _payload_kind(data: dict) -> tuple[str, str]:
    """(jenis untuk statistik, teks gabungan) dari payload job."""
    lines = data.get("lines")
    if isinstance(lines, list) and lines:
        text = " ".join(str(ln.get("text", "")) for ln in lines if isinstance(ln, dict))
        return "theater", text
    return (str(data.get("engine") or "supertonic")), str(data.get("text", ""))


def _count_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]+", re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", text)))


def _estimate_job_seconds(data: dict) -> tuple[float, float, int]:
    """(perkiraan durasi audio, perkiraan waktu proses, jumlah kata)."""
    kind, text = _payload_kind(data)
    words = _count_words(text)
    audio = max(1.0, words / 140 * 60)                          # 140 kata per menit
    proc = max(2.0, words * QUEUE_SPW.get(kind, 0.9) + 2.0)     # +2 detik untuk overhead model
    return round(audio, 1), round(proc, 1), words


def _learn_spw(job: dict, result: dict):
    """Perbarui perkiraan detik-per-kata dari hasil nyata (rata-rata bergerak 65/35)."""
    words = int(job.get("word_count") or 0)
    try:
        proc = float((result or {}).get("process_time_sec") or 0)
    except (TypeError, ValueError):
        proc = 0
    if words < 5 or proc <= 0:
        return
    sample = proc / words
    if not (0.02 <= sample <= 30):
        return
    key = "theater" if job.get("type") == "theater" else (job.get("engine") or "supertonic")
    old = QUEUE_SPW.get(key)
    QUEUE_SPW[key] = round(sample if old is None else old * 0.65 + sample * 0.35, 3)


def _save_jobs_locked():
    """Tulis isi JOB_STORE ke disk. Pemanggil WAJIB memegang job_store_lock."""
    tmp = QUEUE_STATE_PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "jobs": list(JOB_STORE.values()), "spw": QUEUE_SPW}, f, ensure_ascii=False)
        os.replace(tmp, QUEUE_STATE_PATH)
    except Exception as e:
        print(f"⚠️  Gagal menyimpan antrian ke disk: {e}", flush=True)


def _save_jobs():
    with job_store_lock:
        _save_jobs_locked()


def restore_jobs():
    """Muat antrian dari disk. Job 'running' (terputus saat restart) diulang dari awal."""
    if not os.path.isfile(QUEUE_STATE_PATH):
        return
    try:
        with open(QUEUE_STATE_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"⚠️  Antrian tersimpan tidak terbaca ({e}); mulai dengan antrian kosong.", flush=True)
        return

    for key, value in (data.get("spw") or {}).items():
        try:
            QUEUE_SPW[str(key)] = float(value)
        except (TypeError, ValueError):
            pass

    resumed = 0
    with job_store_lock:
        for job in data.get("jobs") or []:
            jid = job.get("id")
            if not jid:
                continue
            if not job.get("est_process_sec"):                  # job lama: lengkapi estimasinya
                est_audio, est_proc, words = _estimate_job_seconds(job.get("payload") or {})
                job["est_audio_sec"], job["est_process_sec"] = est_audio, est_proc
                job.setdefault("word_count", words)
            was = job.get("status")
            if was in ("queued", "running"):
                job["status"] = "queued"
                job["started_at"] = None
                job["finished_at"] = None
                job["error"] = None
                job["message"] = ("Dilanjutkan setelah server dinyalakan ulang"
                                  if was == "running" else "Menunggu di antrian")
                JOB_QUEUE.put({"id": jid, "payload": job.get("payload") or {}})
                resumed += 1
            JOB_STORE[jid] = job
        _save_jobs_locked()
    if JOB_STORE:
        print(f"♻️  Antrian dipulihkan: {len(JOB_STORE)} job, {resumed} akan diproses", flush=True)

# Status kesiapan engine
engine_status = {
    "supertonic": {"ready": False, "loading": False, "error": None},
    "pocket_tts": {"ready": False, "loading": False, "error": None},
    "gemini_tts": {"ready": False, "loading": False, "error": None},   # cloud: siap bila GEMINI_KEY ada
    "gemini_gw": {"ready": False, "loading": False, "error": None},    # cloud lewat OmniRoute
}


def load_supertonic():
    global supertonic_tts
    if supertonic_tts is not None:
        return supertonic_tts
    engine_status["supertonic"]["loading"] = True
    try:
        from supertonic import TTS
        print("⚡ Memuat model Supertonic...", flush=True)
        t0 = time.time()
        supertonic_tts = TTS(auto_download=True)
        engine_status["supertonic"]["ready"] = True
        print(f"✅ Supertonic siap ({time.time()-t0:.1f}s)", flush=True)
    except Exception as e:
        engine_status["supertonic"]["error"] = str(e)
        print(f"❌ Gagal memuat Supertonic: {e}", flush=True)
    finally:
        engine_status["supertonic"]["loading"] = False
    return supertonic_tts


def load_pocket_tts():
    global pocket_model, pocket_sr
    if pocket_model is not None:
        return pocket_model
    engine_status["pocket_tts"]["loading"] = True
    try:
        from pocket_tts import TTSModel
        print("🎭 Memuat model Pocket-TTS 6L...", flush=True)
        t0 = time.time()
        kw = {"eos_threshold": POCKET_EOS_THRESHOLD}
        if POCKET_TEMP:
            kw["temp"] = float(POCKET_TEMP)
        pocket_model = TTSModel.load_model(config=POCKET_CONFIG, **kw)
        try:
            pocket_sr = int(pocket_model.config.mimi.sample_rate)
        except Exception:
            pocket_sr = 24000
        engine_status["pocket_tts"]["ready"] = True
        print(f"✅ Pocket-TTS siap ({time.time()-t0:.1f}s)", flush=True)
    except Exception as e:
        engine_status["pocket_tts"]["error"] = str(e)
        print(f"❌ Gagal memuat Pocket-TTS: {e}", flush=True)
    finally:
        engine_status["pocket_tts"]["loading"] = False
    return pocket_model


def prewarm_default_engines():
    """Supertonic dan Pocket-TTS dimuat awal secara non-blocking di background."""
    load_supertonic()
    load_pocket_tts()


def get_pocket_voices():
    if not os.path.isdir(SUARA_DIR):
        return []
    files = sorted(
        f for f in os.listdir(SUARA_DIR)
        if f.lower().endswith((".wav", ".mp3", ".ogg", ".flac"))
    )
    voices = []
    for f in files:
        file_id = os.path.splitext(f)[0]
        label = file_id.replace("_", " ").replace("-", " ").title()
        voices.append({
            "id": file_id,
            "filename": f,
            "name": label,
            "path": os.path.join(SUARA_DIR, f),
        })
    return voices


# --- ROUTES ---

@app.route("/")
def index():
    """Sajikan aplikasi React (static/app). Bila belum dibangun, jelaskan cara build."""
    if not os.path.isfile(os.path.join(APP_DIR, "index.html")):
        return (
            "<h1>Frontend belum dibangun</h1>"
            "<p>Jalankan <code>cd frontend &amp;&amp; pnpm install &amp;&amp; pnpm run build:vendor &amp;&amp; pnpm run build</code>,"
            " atau <code>./run.sh</code> yang membangunnya otomatis.</p>",
            503,
            {"Content-Type": "text/html; charset=utf-8"},
        )
    return send_from_directory(APP_DIR, "index.html")


@app.route("/assets/<path:filename>")
def serve_assets(filename):
    """Berkas hasil build Vite (JS, CSS, font)."""
    return send_from_directory(os.path.join(APP_DIR, "assets"), filename)


@app.route("/favicon.ico")
def favicon():
    icon = os.path.join(APP_DIR, "favicon.ico")
    if os.path.isfile(icon):
        return send_file(icon)
    return ("", 204)


@app.route("/api/status")
def api_status():
    engine_status["gemini_tts"]["ready"] = gemini_tts.is_configured()
    engine_status["gemini_gw"]["ready"] = gemini_tts.gateway_configured()
    return jsonify({
        "engines": engine_status
    })


@app.route("/api/options")
def api_options():
    """Mengembalikan daftar engine dan opsi suara masing-masing."""
    pocket_voices = get_pocket_voices()
    return jsonify({
        "engines": [
            {
                "id": "supertonic",
                "name": "Supertonic (Rekomendasi - Cepat & 44.1 kHz)",
                "description": "Sangat cepat di CPU (~10s untuk 20s audio), intonasi stabil, tanpa sampel file.",
                "supports_preview": False,
                "supports_speed": True,
                "voices": supertonic_voice_options(),
            },
            {
                "id": "gemini_tts",
                "name": "Gemini TTS (Cloud - Ekspresif, Storyteller)",
                "description": "gemini-3.8-flash-tts: bacaan Indonesia akurat, gaya bacaan bisa diatur, emosi dari [emosi X]. Teks dikirim ke Google; ada batas laju (±4 panggilan/menit).",
                "supports_preview": False,
                "supports_speed": False,
                "supports_style": True,
                "default_style": gemini_tts.DEFAULT_STYLE,
                "styles": gemini_tts.STYLES,
                "voices": gemini_tts.VOICES,
            },
            {
                "id": "gemini_gw",
                "name": "Gemini TTS via OmniRoute (Cepat, tanpa batas beruntun)",
                "description": "Model & suara sama dengan Gemini TTS, lewat gateway OmniRoute: ±3 detik per panggilan tanpa 429. Gaya bacaan nyaris tidak berpengaruh (tempo tetap), hanya suara yang terkendali.",
                "supports_preview": False,
                "supports_speed": False,
                "supports_style": False,
                "voices": gemini_tts.VOICES,
            },
            {
                "id": "pocket_tts",
                "name": "Pocket-TTS (Kloning Karakter Suara 24 kHz)",
                "description": "Kloning suara berbasis sampel file audio di folder suara-kloning/.",
                "supports_preview": True,
                "supports_speed": False,
                "default_temp": POCKET_DEFAULT_TEMP,
                "default_decode_steps": POCKET_DEFAULT_DECODE_STEPS,
                "voices": [
                    {"id": v["id"], "name": v["name"], "filename": v["filename"]}
                    for v in pocket_voices
                ],
            },
        ]
    })


@app.route("/api/sample/<voice_id>")
def api_sample(voice_id):
    """Streaming audio sampel referensi suara Pocket-TTS."""
    voices = get_pocket_voices()
    for v in voices:
        if v["id"] == voice_id:
            return send_file(v["path"])
    return jsonify({"error": "Sampel tidak ditemukan"}), 404


# --- Sampel suara untuk semua mesin ---------------------------------------
VOICE_SAMPLE_DIR = os.path.join(OUTPUT_DIR, "_voice_samples")
VOICE_SAMPLE_TEXT = (
    "Halo, ini contoh suara narasi bahasa Indonesia. "
    "Semoga hari Anda menyenangkan dan penuh cerita."
)


@app.route("/api/voice_sample", methods=["POST"])
def api_voice_sample():
    """
    Sampel singkat untuk suara mana pun. Pocket-TTS memakai berkas referensi;
    Supertonic dan Gemini disintesis sekali lalu di-cache di output/_voice_samples/.
    """
    data = request.get_json(silent=True) or {}
    engine = str(data.get("engine", "")).strip()
    voice_id = str(data.get("voice", "")).strip()
    if not engine or not voice_id:
        return jsonify({"ok": False, "message": "Mesin dan suara wajib diisi."}), 400

    if engine == "pocket_tts":
        if any(v["id"] == voice_id for v in get_pocket_voices()):
            return jsonify({"ok": True, "audio_url": f"/api/sample/{voice_id}", "cached": True})
        return jsonify({"ok": False, "message": "Sampel suara tidak ditemukan."}), 404

    if engine == "drama3":
        return jsonify({
            "ok": False,
            "message": "Drama 3 memakai deskripsi tokoh; coba suara dari kartu tokoh di mode teater.",
        }), 400

    if engine not in ("supertonic", "gemini_tts", "gemini_gw"):
        return jsonify({"ok": False, "message": f"Mesin '{engine}' tidak dikenal."}), 400

    os.makedirs(VOICE_SAMPLE_DIR, exist_ok=True)
    name = f"{engine}_{_safe_name(voice_id, 24) or 'voice'}.wav"
    path = os.path.join(VOICE_SAMPLE_DIR, name)
    cached = os.path.isfile(path) and not bool(data.get("refresh"))

    if not cached:
        if not lock_sintesis.acquire(blocking=False):
            if os.path.isfile(path):                 # sedang sibuk: pakai cache lama
                cached = True
            else:
                return jsonify({
                    "ok": False,
                    "message": "Mesin sedang membuat audio lain. Coba lagi setelah selesai.",
                }), 409
        else:
            try:
                wav, sr = synthesize_text(engine, VOICE_SAMPLE_TEXT, voice_id, 1.0)
                sf.write(path, wav, sr)
            except Exception as e:
                print(f"❌ Sampel suara gagal ({engine}/{voice_id}): {e}", flush=True)
                return jsonify({"ok": False, "message": str(e)}), 500
            finally:
                lock_sintesis.release()

    return jsonify({
        "ok": True,
        "audio_url": f"/output/_voice_samples/{name}",
        "cached": cached,
    })


@app.route("/api/clean", methods=["POST"])
def api_clean():
    data = request.get_json(silent=True) or {}
    text = data.get("text", "")
    title = ""
    if cleaner.looks_like_web_markdown(text):
        art = cleaner.extract_article(text)
        title, text = art["title"], art["text"]
    analysis = cleaner.analyze_text(text)
    analysis["title"] = title
    analysis["extracted"] = bool(title or text != data.get("text", ""))
    return jsonify(analysis)


@app.route("/api/fetch_url", methods=["POST"])
def api_fetch_url():
    """Ambil isi utama sebuah halaman web lewat Jina Reader (r.jina.ai), tanpa navigasi/iklan."""
    import urllib.request
    from urllib.parse import urlparse
    url = str((request.get_json(silent=True) or {}).get("url", "")).strip()
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.netloc:
        return jsonify({"ok": False, "message": "URL harus diawali http:// atau https://"}), 400
    try:
        req = urllib.request.Request(
            "https://r.jina.ai/" + url,
            headers={"User-Agent": "tts-narasi/1.0", "Accept": "text/plain"},
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            md = r.read(4_000_000).decode("utf-8", errors="replace")
    except Exception as e:
        return jsonify({"ok": False, "message": f"Gagal mengambil halaman: {e}"}), 502
    art = cleaner.extract_article(md)
    if len(art["text"]) < 200:
        return jsonify({"ok": False, "message": "Isi artikel tidak ditemukan di halaman ini."}), 422
    return jsonify({"ok": True, "title": art["title"], "text": art["text"], "source": url})


def _peak_norm(wav, level=0.95):
    peak = np.max(np.abs(wav)) if len(wav) else 0
    return (wav / peak) * level if peak > 0.001 else wav


def _synth_supertonic(text, voice_id, speed):
    tts = load_supertonic()
    if tts is None:
        raise RuntimeError("Gagal memuat Supertonic")
    custom = {v["id"]: v["path"] for v in custom_supertonic_voices()}
    if voice_id in custom:
        style = tts.get_voice_style_from_path(custom[voice_id])
    else:
        style_name = voice_id if voice_id in tts.voice_style_names else "M1"
        style = tts.get_voice_style(style_name)
    gap = np.zeros(int(tts.sample_rate * 0.12), dtype=np.float32)
    chunks = []
    # Kata Inggris dibacakan dengan model bahasa Inggris, sisanya bahasa Indonesia
    for lang, span in cleaner.split_language_spans(text):
        wav, _ = tts.synthesize(
            text=span, lang=lang, voice_style=style, total_steps=8,
            speed=max(0.7, min(1.4, speed)), silence_duration=0.1,
        )
        wav = wav[0] if wav.ndim > 1 else wav
        wav = _trim_edges(np.asarray(wav, dtype=np.float32), tts.sample_rate)
        chunks += [wav, gap]
    return np.concatenate(chunks[:-1]), tts.sample_rate


# Sampel referensi yang terlalu panjang merusak hasil Pocket-TTS: >=60 detik membuatnya tak pernah berhenti
# bicara (kalimat berujung ocehan) dan memuat sampel sangat lambat; 20 detik pun masih menurunkan keterbacaan
# (WER 28,6% vs 2-8% pada potongan 12 detik, diukur dengan Whisper). Pakai potongan paling "bersuara".
POCKET_REF_SECONDS = float(os.environ.get("POCKET_REF_SECONDS", "12"))
# Jeda eksplisit [jeda N] dipersingkat untuk Pocket-TTS: jeda AI 1-1,5 detik terasa seperti audio berhenti.
POCKET_PAUSE_SCALE = float(os.environ.get("POCKET_PAUSE_SCALE", "0.6"))
# Supertonic sudah menambah hening alami dari tanda baca; [jeda] AI yang panjang membuat narasi terasa putus-putus.
# Default 0 = abaikan [jeda N]; set 1 untuk menghormati durasi persis.
SUPERTONIC_PAUSE_SCALE = float(os.environ.get("SUPERTONIC_PAUSE_SCALE", "0"))


def _pocket_reference(path):
    """Kembalikan path referensi <= POCKET_REF_SECONDS detik (salinan di suara-kloning/_cache/; asli tak diubah)."""
    try:
        info = sf.info(path)
    except Exception:
        return path
    if info.duration <= POCKET_REF_SECONDS + 1:
        return path
    cache_dir = os.path.join(SUARA_DIR, "_cache")
    os.makedirs(cache_dir, exist_ok=True)
    name = os.path.splitext(os.path.basename(path))[0]
    out = os.path.join(cache_dir, f"{name}_{int(POCKET_REF_SECONDS)}s_{int(os.path.getmtime(path))}.wav")
    if os.path.exists(out):
        return out
    x, sr = sf.read(path, dtype="float32")
    mono = x if x.ndim == 1 else x.mean(axis=1)
    frame = max(1, int(sr * 0.02))
    n = len(mono) // frame
    rms = np.sqrt((mono[: n * frame].reshape(n, frame) ** 2).mean(axis=1))
    voiced = (rms > 0.1 * np.percentile(rms, 95)).astype(np.int32)
    csum = np.concatenate([[0], np.cumsum(voiced)])
    win = int(POCKET_REF_SECONDS / 0.02)
    starts = np.arange(0, max(1, n - win), int(0.5 / 0.02))
    scores = csum[starts + win] - csum[starts]
    best = int(starts[int(np.argmax(scores))]) * frame          # jendela dengan porsi suara tertinggi
    sf.write(out, mono[best: best + win * frame], sr)
    print(f"✂️ Referensi {name}: {info.duration:.0f}s -> {POCKET_REF_SECONDS:.0f}s ({os.path.basename(out)})", flush=True)
    return out


def _trim_edges(wav, sr, pad=0.04):
    """Buang hening di awal/akhir hasil satu segmen (Pocket/Supertonic membawa hening sendiri)."""
    wav = np.asarray(wav, dtype=np.float32)
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    frame = max(1, int(sr * 0.01))
    n = len(wav) // frame
    if n < 3:
        return wav
    rms = np.sqrt((wav[: n * frame].reshape(n, frame) ** 2).mean(axis=1))
    voiced = np.where(rms > 0.04 * np.percentile(rms, 95))[0]
    if len(voiced) == 0:
        return wav
    a = max(0, int(voiced[0] * frame - pad * sr))
    b = min(len(wav), int((voiced[-1] + 1) * frame + pad * sr))
    return wav[a:b]


def _synth_pocket(text, voice_id, temperature=None, decode_steps=None):
    m = load_pocket_tts()
    if m is None:
        raise RuntimeError("Gagal memuat Pocket-TTS: " + str(engine_status["pocket_tts"]["error"]))
    from pocket_tts.data.audio import stream_audio_chunks

    pvoices = get_pocket_voices()
    v_match = next((v for v in pvoices if v["id"] == voice_id), None)
    v_path = v_match["path"] if v_match else (pvoices[0]["path"] if pvoices else None)
    if not v_path:
        raise ValueError("Tidak ada file sampel di suara-kloning/")
    key = v_match["id"] if v_match else pvoices[0]["id"]
    if key not in pocket_state_suara:
        pocket_state_suara[key] = m.get_state_for_audio_prompt(_pocket_reference(v_path))
    st = pocket_state_suara[key]

    temp = POCKET_DEFAULT_TEMP if temperature is None else max(0.1, min(1.2, float(temperature)))
    steps = POCKET_DEFAULT_DECODE_STEPS if decode_steps is None else max(1, min(5, int(decode_steps)))
    # TTSModel._run_flow_lm membaca self.temp & self.sampler_decode_steps saat inferensi,
    # jadi cukup ubah atribut per job (dipulihkan di finally) tanpa memuat ulang bobot model.
    if _pocket_last_params["temp"] != temp or _pocket_last_params["decode_steps"] != steps:
        print(f"🎭 Pocket-TTS params: temperature={temp:.1f}, decode_steps={steps}", flush=True)
        _pocket_last_params["temp"] = temp
        _pocket_last_params["decode_steps"] = steps

    # Model Indonesia tak bisa membaca Inggris/angka: pakai ejaan lisan Indonesia
    text = cleaner.spell_numbers_id(text)
    text = cleaner.respell_loanwords(text)
    text = text.replace('"', "").replace("“", "").replace("”", "")   # tanda kutip mengacaukan pembacaan Pocket-TTS
    # Tokenizer model tidak punya ':', ';', dan '!' (tertokenisasi <unk> lalu terdengar seperti suku kata asing).
    text = text.replace(":", ",").replace(";", ",").replace("!", ".")

    # Biarkan Pocket-TTS memecah kalimat sendiri (split_into_best_sentences).
    # Memotong per 90 karakter di sini membuat prosodi reset di tiap potongan dan
    # menambah jeda buatan -> audio terdengar putus-putus. Batas token 40 menjaga
    # kalimat panjang tetap terpecah di tanda baca sehingga kata tidak terlewat.
    prev_temp, prev_steps = m.temp, m.sampler_decode_steps
    tmp = f"/tmp/pocket_{os.getpid()}.wav"
    try:
        m.temp = temp
        m.sampler_decode_steps = steps
        stream_audio_chunks(tmp, m.generate_audio_stream(st, text, max_tokens=POCKET_MAX_TOKENS), pocket_sr)
        wav, _ = sf.read(tmp)
    finally:
        m.temp = prev_temp
        m.sampler_decode_steps = prev_steps
        if os.path.exists(tmp):
            os.remove(tmp)
    wav = _trim_edges(wav, pocket_sr)
    if len(wav) == 0:
        raise RuntimeError("Gagal sintesis audio.")
    return wav, pocket_sr


# Pengali kecepatan baca per emosi (Supertonic/Pocket-TTS punya kontrol emosi terbatas, jadi ekspresi lewat tempo + jeda)
EMOTION_SPEED = {
    "netral": 1.0, "senang": 1.05, "sedih": 0.9, "marah": 1.04, "takut": 1.07, "kaget": 1.06,
    "berbisik": 0.92, "tegas": 1.0, "lembut": 0.94, "licik": 0.95, "menggoda": 0.95,
}


def _change_speed(wav, factor):
    """Percepat/perlambat audio dengan resampling berfilter anti-alias (pitch ikut bergeser sedikit)."""
    from fractions import Fraction
    factor = max(0.75, min(1.35, float(factor)))
    if abs(factor - 1.0) < 0.01 or len(wav) < 2:
        return wav
    try:
        from scipy.signal import resample_poly
        frac = Fraction(1.0 / factor).limit_denominator(100)
        out = resample_poly(np.asarray(wav, dtype=np.float32), frac.numerator, frac.denominator)
        return np.asarray(out, dtype=np.float32)
    except Exception:
        n = max(1, int(len(wav) / factor))
        return np.interp(np.linspace(0, len(wav) - 1, n), np.arange(len(wav)), wav).astype(np.float32)


def synthesize_text(engine, cleaned, voice_id, speed, emotion="netral", style=None, pitch=0.0,
                    temperature=None, decode_steps=None):
    """
    Sintesis teks bersih -> (wav float, sample_rate). Penanda [jeda N] menjadi hening
    (kecuali Supertonic: default diabaikan); [emosi X] mengatur tempo baca (Supertonic).
    """
    out, sr = [], None
    emotion = cleaner.norm_emotion(emotion)
    # Supertonic default: buang penanda jeda sebelum sintesis supaya kalimat tidak dipecah
    # menjadi beberapa panggilan model (tiap panggilan menambah hening ekor sendiri).
    if engine == "supertonic" and SUPERTONIC_PAUSE_SCALE <= 0:
        cleaned = re.sub(r"\[jeda\s+[0-9]+(?:[.,][0-9]+)?\]", " ", cleaned)
        cleaned = re.sub(r"\n\s*\n+", "\n", cleaned)
    for kind, val in cleaner.split_directives(cleaned):
        if kind == "emotion":
            emotion = val
            continue
        if kind == "pause":
            if sr is None:
                sr = {"supertonic": 44100, "pocket_tts": pocket_sr, "gemini_tts": 24000, "gemini_gw": 24000}.get(engine, 24000)
            sec = val
            if engine == "pocket_tts":
                sec *= POCKET_PAUSE_SCALE
            elif engine == "supertonic":
                sec *= SUPERTONIC_PAUSE_SCALE
            out.append(np.zeros(int(sr * sec), dtype=np.float32))
            continue
        if engine == "supertonic":
            wav, sr_new = _synth_supertonic(val, voice_id, speed * EMOTION_SPEED.get(emotion, 1.0))
            wav = _pitch_shift(wav, sr_new, pitch)
        elif engine == "pocket_tts":
            wav, sr_new = _synth_pocket(val, voice_id, temperature=temperature, decode_steps=decode_steps)
            wav = _change_speed(wav, speed * EMOTION_SPEED.get(emotion, 1.0))
            wav = _pitch_shift(wav, sr_new, pitch)
        elif engine in ("gemini_tts", "gemini_gw"):
            try:
                wav, sr_new = gemini_tts.speak(val, voice_id or gemini_tts.DEFAULT_VOICE, emotion, style,
                                               routes=["omniroute"] if engine == "gemini_gw" else None)
            except gemini_tts.GeminiTTSError as e:
                raise RuntimeError(str(e))
        else:
            raise ValueError(f"Engine '{engine}' tidak dikenali.")
        if sr is not None and sr != sr_new:
            raise RuntimeError("Sample rate tidak konsisten")
        sr = sr_new
        out.append(np.asarray(wav, dtype=np.float32))
    if not any(len(x) for x in out):
        raise ValueError("Teks kosong setelah dibersihkan.")
    return _peak_norm(np.concatenate(out)), sr


def _slug(title, maxlen=60):
    """'Kota Rawa: Dunia Antara' -> 'kota-rawa-dunia-antara' (aman untuk nama folder)."""
    import re
    import unicodedata
    t = unicodedata.normalize("NFKD", str(title)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:maxlen].strip("-")


def _record_info(folder, title, scene_no, text, engine, voice_id, lines=None):
    """Catat judul & naskah tiap scene di <folder>/info.json (dipakai tahap video nanti)."""
    import json
    path = os.path.join(OUTPUT_DIR, folder, "info.json")
    try:
        info = json.load(open(path, encoding="utf-8"))
    except Exception:
        info = {}
    info["title"] = title or info.get("title", folder)
    info["engine"], info["voice"] = engine, voice_id
    if lines:
        info.setdefault("lines", {})[f"{scene_no:02d}"] = lines
    if scene_no:
        info.setdefault("scenes", {})[f"{scene_no:02d}"] = text
        info.setdefault("voices", {})[f"{scene_no:02d}"] = voice_id
    else:
        info["text"] = text
    with open(path, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)


def _pitch_shift(wav, sr, semitones):
    """Geser nada tanpa mengubah tempo, memakai sox (kecepatan tidak berubah)."""
    import subprocess
    import tempfile
    if not semitones or abs(semitones) < 0.05:
        return wav
    with tempfile.TemporaryDirectory() as d:
        src, dst = os.path.join(d, "in.wav"), os.path.join(d, "out.wav")
        sf.write(src, wav, sr)
        r = subprocess.run(["sox", src, dst, "pitch", str(int(round(semitones * 100)))],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("sox gagal: " + r.stderr[:200])
        out, _ = sf.read(dst, dtype="float32")
    return out


def _resample(wav, sr_from, sr_to):
    if sr_from == sr_to:
        return wav
    n = int(len(wav) * sr_to / sr_from)
    return np.interp(np.linspace(0, len(wav) - 1, n), np.arange(len(wav)), wav).astype(np.float32)


def _speak_drama3(ln, text):
    """Bacakan teks (boleh berisi [jeda N] / [emosi X]) dengan suara Drama 3 milik tokoh ini."""
    d3 = drama3.get()
    emotion = cleaner.norm_emotion(ln.get("emotion"))
    pieces = []
    sr = None
    for kind, val in cleaner.split_directives(text):
        if kind == "emotion":
            emotion = val
            continue
        if kind == "pause":
            pieces.append(("pause", val))
            continue
        wav, sr_new = d3.speak(str(ln.get("name", "")), str(ln.get("description", "")), val, emotion)
        sr = sr_new
        pieces.append(("wav", np.asarray(wav, dtype=np.float32)))
    sr = sr or 44100
    out = [np.zeros(int(sr * v), dtype=np.float32) if k == "pause" else v for k, v in pieces]
    return _peak_norm(np.concatenate(out)), sr


def _speak_gemini(ln, text, routes=None):
    """Bacakan teks (boleh berisi [jeda N] / [emosi X]) dengan suara Gemini TTS milik tokoh ini."""
    emotion = cleaner.norm_emotion(ln.get("emotion"))
    voice = str(ln.get("gemini_voice") or gemini_tts.DEFAULT_VOICE)
    style = str(ln.get("style") or "").strip() or None
    pieces, sr = [], None
    for kind, val in cleaner.split_directives(text):
        if kind == "emotion":
            emotion = val
        elif kind == "pause":
            pieces.append(("pause", val))
        else:
            wav, sr_new = gemini_tts.speak(val, voice, emotion, style, routes=routes)
            sr = sr_new
            pieces.append(("wav", np.asarray(wav, dtype=np.float32)))
    sr = sr or 24000
    out = [np.zeros(int(sr * v), dtype=np.float32) if k == "pause" else v for k, v in pieces]
    return _peak_norm(np.concatenate(out)), sr


def synthesize_lines(lines):
    """
    Mode teater: tiap baris dibacakan dengan suara tokohnya. Penyedia per tokoh:
    "supertonic" (lokal, dengan kecepatan & geser nada) atau "drama3" (Space cloud). Bila Drama 3
    gagal, baris itu otomatis dibacakan Supertonic dengan suara cadangan tokoh. Baris berurutan
    dari tokoh yang sama (dan emosi sama, untuk Drama 3) digabung supaya intonasi mengalir.
    Mengembalikan (wav, sr, peringatan[]).
    """
    groups = []
    for ln in lines:
        text = str(ln.get("text", "")).strip()
        if not text:
            continue
        provider = ln.get("provider", "supertonic")
        emotion = cleaner.norm_emotion(ln.get("emotion"))
        try:
            pause = max(0.0, min(5.0, float(ln.get("pause", 0) or 0)))
        except (TypeError, ValueError):
            pause = 0.0
        key = (provider, str(ln.get("voice", "M1")), round(float(ln.get("speed", 1.0)), 3),
               round(float(ln.get("pitch", 0.0)), 2), emotion)
        if provider == "drama3":
            key += (str(ln.get("name", "")), str(ln.get("description", "")))
        elif provider in ("gemini_tts", "gemini_gw"):
            key += (str(ln.get("gemini_voice", "")),)
        # Baris disatukan hanya bila suara & emosi sama dan baris sebelumnya tidak minta jeda panjang
        if groups and groups[-1][0] == key and groups[-1][3] < 0.3:
            groups[-1][1].append(text)
            groups[-1][3] = pause
        else:
            groups.append([key, [text], ln, pause])
    if not groups:
        raise ValueError("Tidak ada baris untuk dibacakan.")

    out, sr, prev, prev_pause, warnings = [], None, None, 0.0, []
    for key, texts, first, last_pause in groups:
        provider, voice, speed, pitch, emotion = key[:5]
        cleaned = cleaner.clean_text(" ".join(texts))
        if not cleaned:
            continue
        wav = None
        if provider == "drama3":
            try:
                wav, sr_new = _speak_drama3(first, cleaned)
            except Exception as e:
                warnings.append(f"{first.get('name', '?')}: Drama 3 gagal ({e}); dibacakan Supertonic {voice}.")
                print(f"⚠️ Drama 3 gagal untuk {first.get('name')}: {e}", flush=True)
        elif provider in ("gemini_tts", "gemini_gw"):
            try:
                wav, sr_new = _speak_gemini(first, cleaned, routes=["omniroute"] if provider == "gemini_gw" else None)
            except Exception as e:
                warnings.append(f"{first.get('name', '?')}: Gemini TTS gagal ({e}); dibacakan Supertonic {voice}.")
                print(f"⚠️ Gemini TTS gagal untuk {first.get('name')}: {e}", flush=True)
        if wav is None:
            wav, sr_new = synthesize_text("supertonic", cleaned, voice, speed, emotion)
            wav = _pitch_shift(wav, sr_new, pitch)
        if sr is None:
            sr = sr_new
        wav = _resample(np.asarray(wav, dtype=np.float32), sr_new, sr)
        speaker = (provider, voice, first.get("name", ""))
        gap = 0.45 if prev is not None and prev != speaker else 0.28
        if out:
            out.append(np.zeros(int(sr * max(gap, prev_pause)), dtype=np.float32))
        out.append(wav)
        prev, prev_pause = speaker, last_pause
    if not out:
        raise ValueError("Teks kosong setelah dibersihkan.")
    return _peak_norm(np.concatenate(out)), sr, warnings


@app.route("/api/annotate", methods=["POST"])
def api_annotate():
    """Sisipkan penanda [emosi X] dan [jeda N] ke teks narasi (AI, cadangan aturan generik)."""
    data = request.get_json(silent=True) or {}
    texts = data.get("texts")
    if texts is None:
        texts = [data.get("text", "")]
    results = []
    for t in texts:
        t = cleaner.clean_text(cleaner.strip_directives(str(t)))   # petakan ulang dari teks polos
        results.append(director.annotate(t, use_ai=bool(data.get("use_ai", True))) if t else
                       {"text": "", "segments": [], "info": {"mode": "rules", "note": "Teks kosong."}})
    return jsonify({"ok": True, "results": results})


@app.route("/api/recommend_voice", methods=["POST"])
def api_recommend_voice():
    """Rekomendasi mesin + suara + kecepatan + gaya berdasarkan isi naskah (AI, cadangan aturan)."""
    data = request.get_json(silent=True) or {}
    text = cleaner.clean_text(cleaner.strip_directives(str(data.get("text", ""))))
    if not text:
        return jsonify({"ok": False, "message": "Naskah kosong; bersihkan teks dulu."}), 400
    try:
        rec = director.recommend_voice(text, use_ai=bool(data.get("use_ai", True)))
        return jsonify({"ok": True, **rec})
    except ValueError as e:
        return jsonify({"ok": False, "message": str(e)}), 400
    except Exception as e:
        print(f"❌ Rekomendasi suara gagal: {e}", flush=True)
        return jsonify({"ok": False, "message": str(e)}), 500


def _read_srt_text(path: str) -> str:
    """Ambil teks cue dari berkas SRT secara berurutan (tanpa nomor/timestamp/tag HTML)."""
    raw = open(path, encoding="utf-8-sig", errors="replace").read()
    blocks = re.split(r"\r?\n\s*\r?\n", raw.strip())
    cues = []
    ts_re = re.compile(r"^\d{2}:\d{2}:\d{2}[,.]\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}[,.]\d{3}")
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        if lines[0].isdigit():
            lines = lines[1:]
        if lines and ts_re.match(lines[0]):
            lines = lines[1:]
        cue = re.sub(r"<[^>]+>", "", " ".join(lines)).strip()
        if cue:
            cues.append(cue)
    return " ".join(cues)


def _load_project_script(folder: str) -> dict:
    """Baca naskah & metadata project dari output/<folder>/info.json (cadangan: berkas .srt)."""
    import json
    name = os.path.basename(folder.strip())
    if not name or name in (".", ".."):
        raise ValueError("Nama project tidak valid.")
    base_real = os.path.realpath(OUTPUT_DIR)
    proj_dir = os.path.realpath(os.path.join(OUTPUT_DIR, name))
    if not proj_dir.startswith(base_real + os.sep) or not os.path.isdir(proj_dir):
        raise ValueError(f"Project '{name}' tidak ditemukan di folder output.")

    title, engine, voice, voices = name, "", "", {}
    text, scene_count, source_type = "", 0, ""

    info_path = os.path.join(proj_dir, "info.json")
    if os.path.isfile(info_path):
        try:
            info = json.load(open(info_path, encoding="utf-8"))
        except Exception:
            info = {}
        if isinstance(info, dict):
            title = str(info.get("title") or name).strip() or name
            engine = str(info.get("engine") or "").strip()
            voice = str(info.get("voice") or "").strip()
            if isinstance(info.get("voices"), dict):
                voices = {str(k): str(v) for k, v in info["voices"].items()}
            scenes = info.get("scenes")
            if isinstance(scenes, dict) and scenes:
                ordered = []
                for k in sorted(scenes.keys()):
                    val = str(scenes[k] or "").strip()
                    if val:
                        ordered.append(val)
                if ordered:
                    text = "\n\n".join(ordered)
                    scene_count = len(ordered)
                    source_type = "info_scenes"
            if not text:
                single = str(info.get("text") or "").strip()
                if single:
                    text = single
                    scene_count = 1
                    source_type = "info_text"

    if not text:
        srt_files = sorted(f for f in os.listdir(proj_dir) if f.lower().endswith(".srt"))
        srt_texts = []
        for fn in srt_files:
            cue_text = _read_srt_text(os.path.join(proj_dir, fn))
            if cue_text:
                srt_texts.append(cue_text)
        if srt_texts:
            text = "\n\n".join(srt_texts)
            scene_count = len(srt_texts)
            source_type = "srt"

    if not text:
        raise ValueError(f"Project '{name}' tidak memiliki teks di info.json maupun berkas SRT.")

    return {
        "folder": name,
        "title": title,
        "engine": engine,
        "voice": voice,
        "voices": voices,
        "scene_count": scene_count,
        "source_type": source_type,
        "text": text,
    }


@app.route("/api/recommend_style", methods=["POST"])
def api_recommend_style():
    """Rekomendasi gaya visual Lemo-Opuscar dari isi naskah atau project VO (AI, cadangan kata kunci)."""
    from videopipe import stylepick
    data = request.get_json(silent=True) or {}
    folder = str(data.get("folder") or "").strip()
    source_meta = None
    if folder:
        try:
            proj = _load_project_script(folder)
        except ValueError as e:
            return jsonify({"ok": False, "message": str(e)}), 400
        raw_text = proj["text"]
        source_meta = {
            "kind": proj["source_type"],
            "folder": proj["folder"],
            "title": proj["title"],
            "engine": proj["engine"],
            "voice": proj["voice"],
            "voices": proj["voices"],
            "scene_count": proj["scene_count"],
        }
    else:
        raw_text = str(data.get("text", ""))
    text = cleaner.clean_text(cleaner.strip_directives(raw_text))
    if not text:
        msg = f"Project '{folder}' tidak memiliki teks yang bisa dianalisa." if folder else "Naskah kosong; bersihkan teks dulu."
        return jsonify({"ok": False, "message": msg}), 400
    try:
        rec = stylepick.recommend(text, use_ai=bool(data.get("use_ai", True)))
        if source_meta:
            rec["source"] = source_meta
        return jsonify({"ok": True, **rec})
    except stylepick.StyleError as e:
        return jsonify({"ok": False, "message": str(e)}), 400
    except Exception as e:
        print(f"❌ Rekomendasi gaya gagal: {e}", flush=True)
        return jsonify({"ok": False, "message": str(e)}), 500


@app.route("/api/style_thumb/<slug>")
def api_style_thumb(slug):
    """Contoh visual satu gaya: poster lokal bila ada, selain itu diambil sekali dari galeri Lemo lalu di-cache."""
    from videopipe import stylepick, stylethumb
    try:
        path = stylethumb.ensure(slug, lib=stylepick.library())
    except stylethumb.ThumbError as e:
        return jsonify({"ok": False, "message": str(e)}), 404
    except Exception as e:
        print(f"❌ Still gaya {slug} gagal: {e}", flush=True)
        return jsonify({"ok": False, "message": str(e)}), 502
    resp = send_file(path, mimetype="image/jpeg", max_age=604800)
    resp.headers["Cache-Control"] = "public, max-age=604800"
    return resp


@app.route("/api/render_style", methods=["POST"])
def api_render_style():
    """Mulai render pratinjau gaya (job latar) dari komposisi di style-previews.json."""
    from videopipe import stylepick, stylerender
    data = request.get_json(silent=True) or {}
    try:
        job = stylerender.start(str(data.get("slug") or ""), lib=stylepick.library())
    except (stylerender.RenderError, stylepick.StyleError) as e:
        return jsonify({"ok": False, "message": str(e)}), 400
    except Exception as e:
        print(f"❌ Render pratinjau gagal dimulai: {e}", flush=True)
        return jsonify({"ok": False, "message": str(e)}), 500
    return jsonify({"ok": True, "job": job})


@app.route("/api/render_style/<job_id>")
def api_render_style_status(job_id):
    """Status satu job render pratinjau."""
    from videopipe import stylerender
    job = stylerender.get(job_id)
    if not job:
        return jsonify({"ok": False, "message": "job render tidak dikenal"}), 404
    return jsonify({"ok": True, "job": job})


@app.route("/api/direct", methods=["POST"])
def api_direct():
    """Petakan cerita -> scene, tokoh, baris, dan usulan suara (AI, cadangan aturan generik)."""
    data = request.get_json(silent=True) or {}
    text = str(data.get("text", "")).strip()
    if not text:
        return jsonify({"ok": False, "message": "Naskah kosong."}), 400
    if cleaner.looks_like_web_markdown(text):
        art = cleaner.extract_article(text)
        text = art["text"]
    result = director.direct(text, use_ai=bool(data.get("use_ai", True)))
    result["drama3_available"] = drama3.is_configured()
    result["gemini_available"] = gemini_tts.is_configured()
    result["gemini_gw_available"] = gemini_tts.gateway_configured()
    for c in result["characters"]:
        c["gemini_voice"] = gemini_tts.DEFAULT_VOICE
        # Narator memakai Gemini (suara favorit) bila tersedia: bacaan storyteller paling akurat dan ekspresif
        if result["gemini_available"] and c["name"] == director.NARATOR:
            c["provider"] = "gemini_tts"
        # Suara anak: Drama 3 (mode Design) jauh lebih natural daripada Supertonic + geser nada
        if c["age"] == "child" and result["drama3_available"]:
            c["provider"] = "drama3"
    result["ok"] = True
    return jsonify(result)


def _safe_name(value, maxlen=40):
    return "".join(c for c in str(value) if c.isalnum() or c in "-_")[:maxlen]


@app.route("/api/clean_scenes", methods=["POST"])
def api_clean_scenes():
    """Pecah naskah jadi scene, lalu bersihkan tiap scene."""
    data = request.get_json(silent=True) or {}
    scenes = []
    text = str(data.get("text", ""))
    title = ""
    if cleaner.looks_like_web_markdown(text):
        art = cleaner.extract_article(text)
        title, text = art["title"], art["text"]
    try:
        group_words = int(data.get("group_words") or 0)
    except (TypeError, ValueError):
        group_words = 0
    for raw in cleaner.split_scenes(text, group_words):
        a = cleaner.analyze_text(raw)
        if not a["cleaned_text"]:
            continue
        scenes.append({
            "index": len(scenes) + 1,
            "raw_text": raw,
            "cleaned_text": a["cleaned_text"],
            "word_count": a["word_count"],
            "estimated_duration": a["estimated_duration"],
            "english_words": a["english_words"],
            "warnings": a["warnings"],
        })
    return jsonify({"scenes": scenes, "title": title})


def _synthesize_payload(data):
    """
    Inti sintesis: dipakai bersama oleh /api/synthesize dan pekerja antrian.
    Mengembalikan dict hasil; melempar ValueError untuk masukan yang tidak valid.
    """
    engine = str(data.get("engine", "supertonic")).strip()
    text = str(data.get("text", "")).strip()
    voice_id = str(data.get("voice", "")).strip()
    style = str(data.get("style", "")).strip() or None
    try:
        speed = float(data.get("speed", 1.0))
    except (TypeError, ValueError):
        speed = 1.0
    try:
        pitch = max(-6.0, min(8.0, float(data.get("pitch", 0.0) or 0.0)))
    except (TypeError, ValueError):
        pitch = 0.0
    temperature = None
    decode_steps = None
    if engine == "pocket_tts":
        raw_temp = data.get("temperature")
        if raw_temp is not None and raw_temp != "":
            try:
                temperature = max(0.1, min(1.2, float(raw_temp)))
            except (TypeError, ValueError):
                temperature = None
        raw_steps = data.get("decode_steps")
        if raw_steps is not None and raw_steps != "":
            try:
                decode_steps = max(1, min(5, int(raw_steps)))
            except (TypeError, ValueError):
                decode_steps = None

    lines = data.get("lines")
    if isinstance(lines, list) and lines:
        engine = "supertonic"
        text = " ".join(str(ln.get("text", "")) for ln in lines).strip()
    else:
        lines = None
    if not text:
        raise ValueError("Teks narasi kosong.")
    cleaned = cleaner.clean_text(text)
    if not cleaned:
        raise ValueError("Teks kosong setelah dibersihkan.")

    # Folder hasil = slug dari judul. Mode scene wajib punya folder (cadangan: scene-<tanggal>).
    title = str(data.get("title", "")).strip()
    is_scene = data.get("scene") is not None
    folder = _slug(title)
    preview = bool(data.get("preview"))
    if preview:
        folder, is_scene = "_preview", True
    if is_scene and not folder:
        folder = "scene-" + datetime.datetime.now().strftime("%Y%m%d")
    scene_no = int(data.get("scene") or 1) if is_scene else 0
    if folder:
        os.makedirs(os.path.join(OUTPUT_DIR, folder), exist_ok=True)
        if preview:
            out_filename = "_preview/coba.wav"
        elif is_scene:
            out_filename = f"{folder}/scene_{scene_no:02d}.wav"
        else:
            out_filename = f"{folder}/narasi_{engine}_{_safe_name(voice_id, 20) or 'voice'}.wav"
    else:
        now_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        out_filename = f"narasi_{engine}_{now_str}_{_safe_name(voice_id, 20) or 'voice'}.wav"
    out_path = os.path.join(OUTPUT_DIR, out_filename)

    t0 = time.time()
    with lock_sintesis:
        if lines:
            wav, sr, warns = synthesize_lines(lines)
        else:
            (wav, sr), warns = synthesize_text(
                engine, cleaned, voice_id, speed, style=style, pitch=pitch,
                temperature=temperature, decode_steps=decode_steps,
            ), []

    sf.write(out_path, wav, sr)
    duration_sec = len(wav) / sr
    if folder and not preview:
        _record_info(folder, title, scene_no, cleaned, engine, voice_id, lines)
    return {
        "ok": True,
        "folder": folder,
        "engine": engine,
        "filename": out_filename,
        "audio_url": f"/output/{out_filename}",
        "voice": voice_id,
        "duration": f"{duration_sec:.1f} detik",
        "duration_sec": duration_sec,
        "size_bytes": os.path.getsize(out_path),
        "process_time_sec": round(time.time() - t0, 2),
        "warnings": warns,
    }


@app.route("/api/synthesize", methods=["POST"])
def api_synthesize():
    """
    Sintesis satu teks. Tanpa 'folder': file narasi_*.wav di output/.
    Dengan 'folder' (mode scene): output/<folder>/scene_NN.wav.
    """
    data = request.get_json(silent=True) or {}
    try:
        return jsonify(_synthesize_payload(data))
    except ValueError as e:
        return jsonify({"ok": False, "message": str(e)}), 400
    except Exception as e:
        print(f"❌ Sintesis gagal ({data.get('engine', 'supertonic')}): {e}", flush=True)
        return jsonify({"ok": False, "message": str(e)}), 500


@app.route("/api/zip/<folder>")
def api_zip(folder):
    """Unduh seluruh folder scene sebagai satu ZIP."""
    import io
    import zipfile
    folder = _safe_name(folder, 60)
    d = os.path.join(OUTPUT_DIR, folder)
    if not folder or not os.path.isdir(d):
        return jsonify({"error": "Folder tidak ditemukan"}), 404
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for f in sorted(os.listdir(d)):
            if f.endswith(".wav"):
                z.write(os.path.join(d, f), f)
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True, download_name=f"{folder}.zip")


@app.route("/output/<path:filename>")
def serve_output(filename):
    return send_from_directory(OUTPUT_DIR, filename)


@app.route("/api/history")
def api_history():
    files = []
    if os.path.isdir(OUTPUT_DIR):
        for f in os.listdir(OUTPUT_DIR):
            if f.endswith(".wav"):
                full_path = os.path.join(OUTPUT_DIR, f)
                mtime = os.path.getmtime(full_path)
                parts = f.replace(".wav", "").split("_")
                engine_tag = parts[1] if len(parts) > 2 else "pocket"
                voice_tag = parts[-1] if parts else "Unknown"
                files.append({
                    "filename": f,
                    "url": f"/output/{f}",
                    "size": os.path.getsize(full_path),
                    "mtime": mtime,
                    "time": datetime.datetime.fromtimestamp(mtime).strftime("%d/%m/%Y %H:%M"),
                    "engine": engine_tag,
                    "voice": voice_tag
                })
    files.sort(key=lambda x: x["mtime"], reverse=True)

    folders = []
    if os.path.isdir(OUTPUT_DIR):
        for f in os.listdir(OUTPUT_DIR):
            d = os.path.join(OUTPUT_DIR, f)
            if os.path.isdir(d) and not f.startswith("_"):
                wavs = sorted(x for x in os.listdir(d) if x.endswith(".wav"))
                if wavs:
                    folders.append({
                        "folder": f,
                        "count": len(wavs),
                        "files": [{"name": x, "url": f"/output/{f}/{x}"} for x in wavs],
                        "mtime": os.path.getmtime(d),
                        "time": datetime.datetime.fromtimestamp(os.path.getmtime(d)).strftime("%d/%m/%Y %H:%M"),
                    })
    folders.sort(key=lambda x: x["mtime"], reverse=True)
    return jsonify({"files": files[:25], "folders": folders[:15]})


# --- Hapus hasil -----------------------------------------------------------

def _safe_output_path(rel: str):
    """Path absolut di dalam OUTPUT_DIR, atau None bila keluar folder (anti path traversal)."""
    root = os.path.realpath(OUTPUT_DIR)
    target = os.path.realpath(os.path.join(root, rel))
    if target == root or not target.startswith(root + os.sep):
        return None
    return target


@app.route("/api/history/file/<path:filename>", methods=["DELETE"])
def api_delete_file(filename):
    """Hapus satu berkas hasil (hanya .wav) di dalam output/."""
    if not filename.lower().endswith(".wav"):
        return jsonify({"ok": False, "message": "Hanya berkas .wav yang bisa dihapus."}), 400
    target = _safe_output_path(filename)
    if target is None or not os.path.isfile(target):
        return jsonify({"ok": False, "message": "Berkas tidak ditemukan."}), 404
    os.remove(target)
    parent = os.path.dirname(target)
    if parent != os.path.realpath(OUTPUT_DIR):
        try:
            if not os.listdir(parent):              # folder scene jadi kosong → ikut dibersihkan
                os.rmdir(parent)
        except OSError:
            pass
    return jsonify({"ok": True})


@app.route("/api/history/folder/<folder>", methods=["DELETE"])
def api_delete_folder(folder):
    """Hapus satu folder hasil beserta seluruh scene di dalamnya."""
    name = _safe_name(folder, 80)
    if not name or name.startswith("_"):
        return jsonify({"ok": False, "message": "Folder tidak valid."}), 400
    target = _safe_output_path(name)
    if target is None or not os.path.isdir(target):
        return jsonify({"ok": False, "message": "Folder tidak ditemukan."}), 404
    shutil.rmtree(target)
    return jsonify({"ok": True, "deleted": name})


# --- Antrian: pekerja tunggal + endpoint -----------------------------------


def _job_public(job: dict) -> dict:
    """Salinan job untuk JSON (tanpa payload penuh agar respons ringkas)."""
    payload = job.get("payload") or {}
    lines = payload.get("lines")
    status = job["status"]
    est_proc = float(job.get("est_process_sec") or 0)

    elapsed = 0.0
    eta = 0.0
    progress = 0.0
    if status == "running" and job.get("started_at"):
        elapsed = max(0.0, _now() - job["started_at"])
        progress = min(0.97, elapsed / est_proc) if est_proc > 0 else 0.0
        eta = max(0.0, est_proc - elapsed) if est_proc > 0 else 0.0
    elif status == "done":
        progress = 1.0
        if job.get("started_at") and job.get("finished_at"):
            elapsed = max(0.0, job["finished_at"] - job["started_at"])
    elif status == "queued":
        eta = est_proc

    return {
        "id": job["id"],
        "status": status,
        "type": job["type"],
        "created_at": job["created_at"],
        "started_at": job["started_at"],
        "finished_at": job["finished_at"],
        "message": job["message"],
        "title": payload.get("title", ""),
        "engine": job.get("engine") or ("teater" if isinstance(lines, list) else payload.get("engine", "")),
        "result": job.get("result"),
        "error": job.get("error"),
        "est_audio_sec": job.get("est_audio_sec") or 0,
        "est_process_sec": est_proc,
        "elapsed_sec": round(elapsed, 1),
        "eta_sec": round(eta, 1),
        "progress": round(progress, 3),
    }


def _prune_jobs():
    """Batasi riwayat job di memori supaya tidak tumbuh tanpa batas."""
    with job_store_lock:
        if len(JOB_STORE) <= JOB_HISTORY_LIMIT:
            return
        done = sorted(
            (j for j in JOB_STORE.values() if j["status"] in ("done", "error", "cancelled")),
            key=lambda j: j.get("finished_at") or j["created_at"],
        )
        for job in done[: max(0, len(JOB_STORE) - JOB_HISTORY_LIMIT)]:
            JOB_STORE.pop(job["id"], None)
        _save_jobs_locked()


def queue_worker():
    """Ambil satu job pada satu waktu, jalankan sintesis, perbarui statusnya."""
    while True:
        item = JOB_QUEUE.get()
        jid = item.get("id")
        payload = item.get("payload") or {}
        with job_store_lock:
            job = JOB_STORE.get(jid)
            if job is None or job["status"] != "queued":
                JOB_QUEUE.task_done()
                continue
            job["status"] = "running"
            job["started_at"] = _now()
            job["message"] = "Sedang diproses…"
            _save_jobs_locked()
        try:
            result = _synthesize_payload(payload)
            with job_store_lock:
                job = JOB_STORE.get(jid)
                if job is not None:
                    job.update(status="done", finished_at=_now(), result=result, message="Selesai")
                    _learn_spw(job, result)
                    _save_jobs_locked()
        except Exception as e:                     # job gagal tidak menghentikan pekerja
            print(f"❌ Antrian job {jid} gagal: {e}", flush=True)
            with job_store_lock:
                job = JOB_STORE.get(jid)
                if job is not None:
                    job.update(status="error", finished_at=_now(), error=str(e), message=f"Gagal: {e}")
                    _save_jobs_locked()
        finally:
            JOB_QUEUE.task_done()


@app.route("/api/queue/enqueue", methods=["POST"])
def api_queue_enqueue():
    data = request.get_json(silent=True) or {}
    jid = uuid.uuid4().hex
    lines = data.get("lines")
    est_audio, est_proc, word_count = _estimate_job_seconds(data)
    job = {
        "id": jid,
        "type": "theater" if isinstance(lines, list) and lines else "synthesize",
        "engine": data.get("engine", ""),
        "payload": deepcopy(data),
        "status": "queued",
        "created_at": _now(),
        "started_at": None,
        "finished_at": None,
        "result": None,
        "error": None,
        "message": "Menunggu di antrian",
        "est_audio_sec": est_audio,
        "est_process_sec": est_proc,
        "word_count": word_count,
    }
    with job_store_lock:
        JOB_STORE[jid] = job
        _save_jobs_locked()
    JOB_QUEUE.put({"id": jid, "payload": deepcopy(data)})
    _prune_jobs()
    return jsonify({"ok": True, "job_id": jid, "status": "queued", "position": JOB_QUEUE.qsize()})


@app.route("/api/queue/list")
def api_queue_list():
    with job_store_lock:
        items = [_job_public(j) for j in JOB_STORE.values()]
    items.sort(key=lambda j: j["created_at"], reverse=True)
    return jsonify({"ok": True, "items": items, "queued": JOB_QUEUE.qsize()})


@app.route("/api/queue/jobs/<jid>")
def api_queue_job(jid):
    with job_store_lock:
        job = JOB_STORE.get(jid)
        if job is None:
            return jsonify({"ok": False, "message": "Job tidak ditemukan"}), 404
        return jsonify({"ok": True, "job": _job_public(job)})


@app.route("/api/queue/clear_done", methods=["POST"])
def api_queue_clear_done():
    with job_store_lock:
        to_delete = [k for k, v in JOB_STORE.items() if v["status"] in ("done", "error", "cancelled")]
        for key in to_delete:
            JOB_STORE.pop(key, None)
        _save_jobs_locked()
    return jsonify({"ok": True, "deleted": len(to_delete)})


@app.route("/api/queue/cancel/<jid>", methods=["POST"])
def api_queue_cancel(jid):
    with job_store_lock:
        job = JOB_STORE.get(jid)
        if job is None:
            return jsonify({"ok": False, "message": "Job tidak ditemukan"}), 404
        if job["status"] != "queued":
            return jsonify({"ok": False, "message": "Hanya job yang masih menunggu bisa dibatalkan."}), 400
        job.update(status="cancelled", finished_at=_now(), message="Dibatalkan")
        _save_jobs_locked()
    return jsonify({"ok": True})


@app.route("/api/queue/remove/<jid>", methods=["POST"])
def api_queue_remove(jid):
    """Hapus satu catatan job yang sudah selesai/gagal/dibatalkan (berkas tetap ada)."""
    with job_store_lock:
        job = JOB_STORE.get(jid)
        if job is None:
            return jsonify({"ok": False, "message": "Job tidak ditemukan"}), 404
        if job["status"] in ("queued", "running"):
            return jsonify({"ok": False, "message": "Batalkan dulu sebelum menghapus."}), 400
        JOB_STORE.pop(jid, None)
        _save_jobs_locked()
    return jsonify({"ok": True})


# Hot reload: kode Python memicu restart otomatis. Antrian kini disimpan di queue_state.json dan dipulihkan saat start,
# tetapi job yang sedang berjalan akan diulang dari awal. Slot suara Drama 3 tetap hidup di memori dan hilang saat restart.
app.config["TEMPLATES_AUTO_RELOAD"] = True
RELOAD = os.environ.get("RELOAD", "1") != "0"


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5055"))
    # Dengan reloader proses induk hanya mengawasi berkas; model dimuat di proses anak (WERKZEUG_RUN_MAIN=true)
    is_worker = (not RELOAD) or os.environ.get("WERKZEUG_RUN_MAIN") == "true"
    if is_worker:
        restore_jobs()
        threading.Thread(target=prewarm_default_engines, daemon=True).start()
        threading.Thread(target=queue_worker, daemon=True).start()
        print("🧵 Pekerja antrian aktif (1 job sekaligus)", flush=True)
        print(f"🚀 Studio Narasi aktif di http://127.0.0.1:{port}" + ("  (hot reload aktif)" if RELOAD else ""), flush=True)
    app.run(
        host="0.0.0.0", port=port, debug=False,
        use_reloader=RELOAD, reloader_type="stat",
        # hanya kode proyek yang diawasi; hasil audio, cache, video, dan paket tidak memicu restart
        exclude_patterns=["*/.venv/*", "*/output/*", "*/videos/*", "*/suara-kloning/*", "*/audio/*",
                          "*/__pycache__/*", "*/.git/*", "*/docs/*"],
    )
