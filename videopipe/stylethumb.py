"""Contoh visual (still) per gaya Lemo-Opuscar untuk panel Studio.

Urutan sumber: poster lokal (`$LIB/styles/<slug>/poster.jpg`) lalu galeri resmi (`img/<slug>_0.jpg`),
masing-masing disimpan sekali ke cache `static/style-thumbs/<slug>.jpg` agar panel tetap tampil tanpa internet.
Edisi perpustakaan yang dipakai di sini hanya membawa beberapa demo, jadi galeri yang jadi sumber utama.
"""
import os
import re
import threading
import urllib.error
import urllib.request

GALLERY = os.environ.get("LEMO_GALLERY", "https://lemomo-ai.github.io/lemo-opuscar").rstrip("/")
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(BASE_DIR, "static", "style-thumbs")

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


class ThumbError(RuntimeError):
    pass


def _lock(slug: str) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(slug, threading.Lock())


def path_for(slug: str) -> str:
    """Lokasi berkas cache untuk satu gaya."""
    return os.path.join(CACHE_DIR, f"{slug}.jpg")


def _download(slug: str) -> bytes:
    url = f"{GALLERY}/img/{slug}_0.jpg"
    req = urllib.request.Request(url, headers={"User-Agent": "tts-narasi/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        raise ThumbError(f"galeri tidak punya still untuk {slug} ({e.code})") from e
    if len(data) < 5000:                     # halaman 404 GitHub, bukan gambar
        raise ThumbError(f"galeri tidak punya still untuk {slug}")
    return data


def ensure(slug: str, lib: str | None = None) -> str:
    """Pastikan cache still ada, lalu kembalikan path-nya."""
    slug = str(slug or "").strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,60}", slug):
        raise ThumbError("slug gaya tidak valid")
    dst = path_for(slug)
    if os.path.isfile(dst) and os.path.getsize(dst) > 5000:
        return dst
    with _lock(slug):
        if os.path.isfile(dst) and os.path.getsize(dst) > 5000:
            return dst
        os.makedirs(CACHE_DIR, exist_ok=True)
        poster = os.path.join(lib or "", "styles", slug, "poster.jpg")
        tmp = dst + ".part"
        if lib and os.path.isfile(poster):
            with open(poster, "rb") as src, open(tmp, "wb") as out:
                out.write(src.read())
        else:
            with open(tmp, "wb") as out:
                out.write(_download(slug))
        os.replace(tmp, dst)
        return dst
