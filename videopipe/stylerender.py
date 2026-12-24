"""Render pratinjau gaya Lemo-Opuscar sebagai job latar untuk panel Studio.

Pratinjau memakai **komposisi milik repo ini**, bukan demo dari katalog: demo resmi Lemo tidak menyertakan
asetnya (font, three, audio JSON) sehingga tidak bisa dirender apa adanya. Daftar komposisi yang siap render
ada di `style-previews.json` (kunci = slug gaya, nilai = folder berisi `index.html` + `window.DUR`).

    from videopipe import stylerender
    job = stylerender.start("circuit-board")
    stylerender.get(job["id"])        # status: queued / running / done / error

Satu render berjalan pada satu waktu (RUN_LOCK); permintaan berikutnya menunggu dengan status `queued`.
Hasil disimpan di `output/style-preview/<job_id>/preview.mp4` dan disajikan lewat route `/output/...`.
"""
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid

from .stylepick import StyleError, library

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW_ROOT = os.path.join(BASE_DIR, "output", "style-preview")
REGISTRY = os.path.join(BASE_DIR, "style-previews.json")
SIZE = "960x540"
FPS = 24
WORKERS = 3
KEEP = 3                                  # jumlah pratinjau terakhir yang disimpan (±23 MB per film)
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{1,60}")
PROGRESS_RE = re.compile(r"^w(\d+)\s+(\d+)/(\d+)")

JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()
RUN_LOCK = threading.Lock()


class RenderError(RuntimeError):
    pass


def compositions() -> dict[str, dict]:
    """Isi `style-previews.json` tanpa kunci catatan."""
    try:
        with open(REGISTRY, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in raw.items() if not k.startswith("_") and isinstance(v, dict)}


def composition(slug: str) -> dict:
    """Entri komposisi siap-render untuk satu gaya, atau RenderError yang menjelaskan sebabnya."""
    slug = str(slug or "").strip()
    if not SLUG_RE.fullmatch(slug):
        raise RenderError("slug gaya tidak valid")
    entry = compositions().get(slug)
    if not entry:
        ready = ", ".join(sorted(compositions())) or "belum ada"
        raise RenderError(
            f"belum ada komposisi siap-render untuk gaya {slug}. "
            f"Pratinjau memakai komposisi milik repo ini (tersedia: {ready}); "
            "untuk gaya lain, komposisinya harus dibuat dulu mengikuti STYLE.md gaya itu."
        )
    path = os.path.join(BASE_DIR, str(entry.get("dir") or ""))
    if not os.path.isfile(os.path.join(path, "index.html")):
        raise RenderError(f"komposisi untuk {slug} tidak ditemukan di {entry.get('dir')}")
    return {**entry, "path": path}


def _public(job: dict) -> dict:
    out = {k: job.get(k) for k in ("id", "slug", "status", "progress", "message", "frames", "size")}
    started, finished = job.get("started"), job.get("finished")
    if started:
        out["elapsed"] = round((finished or time.time()) - started, 1)
    if job.get("status") == "done":
        out["url"] = f"/output/style-preview/{job['id']}/preview.mp4"
    return out


def get(job_id: str) -> dict | None:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        return _public(job) if job else None


def _update(job: dict, **fields) -> None:
    with JOBS_LOCK:
        job.update(fields)


def _prune() -> None:
    """Simpan hanya KEEP pratinjau terakhir; sisanya dihapus dari disk."""
    try:
        dirs = sorted(
            (os.path.join(PREVIEW_ROOT, d) for d in os.listdir(PREVIEW_ROOT)),
            key=os.path.getmtime,
            reverse=True,
        )
    except OSError:
        return
    for old in dirs[KEEP:]:
        shutil.rmtree(old, ignore_errors=True)


def _run(job: dict) -> None:
    cmd = [
        "node", "core/render/video.mjs", job["path"],
        "--fps", str(job["fps"]), "--workers", str(WORKERS), "--size", job["size"],
        "--out", job["out"],
    ]
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join(filter(None, [env.get("PATH"), os.path.expanduser("~/.local/bin")]))
    with RUN_LOCK:
        _update(job, status="running", started=time.time(), message="menyiapkan browser…")
        try:
            proc = subprocess.Popen(
                cmd, cwd=job["lib"], env=env, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
        except OSError as e:
            _update(job, status="error", message=f"tidak bisa menjalankan node: {e}", finished=time.time())
            return
        done: dict[int, int] = {}
        totals: dict[int, int] = {}
        tail: list[str] = []
        for line in proc.stdout:
            line = line.rstrip()
            if not line:
                continue
            m = PROGRESS_RE.match(line)
            if m:
                w, d, t = int(m.group(1)), int(m.group(2)), int(m.group(3))
                done[w], totals[w] = d, t
                _update(
                    job,
                    progress=round(min(1.0, sum(done.values()) / max(1, sum(totals.values()))), 3),
                    message=f"{sum(done.values())}/{sum(totals.values())} bingkai",
                )
                continue
            tail = (tail + [line])[-4:]
            if line.startswith("done "):
                parts = line.split()
                _update(job, frames=int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None)
        code = proc.wait()
        if code == 0 and os.path.isfile(job["out"]):
            _update(job, status="done", progress=1.0, message="pratinjau siap", finished=time.time())
            _prune()
        else:
            msg = tail[-1] if tail else f"node keluar dengan kode {code}"
            _update(job, status="error", message=f"render gagal: {msg}", finished=time.time())


def start(slug: str, lib: str | None = None) -> dict:
    """Buat job render pratinjau untuk satu gaya, kembalikan status awalnya."""
    entry = composition(slug)
    lib = library(lib)
    jid = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    out_dir = os.path.join(PREVIEW_ROOT, jid)
    os.makedirs(out_dir, exist_ok=True)
    job = {
        "id": jid, "slug": slug, "path": entry["path"], "lib": lib,
        "size": str(entry.get("size") or SIZE), "fps": int(entry.get("fps") or FPS),
        "out": os.path.join(out_dir, "preview.mp4"),
        "status": "queued", "progress": 0.0,
        "message": "menunggu render sebelumnya" if RUN_LOCK.locked() else "dalam antrian",
        "frames": None, "started": None, "finished": None,
    }
    with JOBS_LOCK:
        JOBS[jid] = job
    threading.Thread(target=_run, args=(job,), daemon=True).start()
    return _public(job)


__all__ = ["RenderError", "StyleError", "composition", "compositions", "start", "get"]
