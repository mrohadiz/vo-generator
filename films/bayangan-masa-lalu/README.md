# Bayangan Masa Lalu — scene 01

Film narasi penuh (81,16 dtk, 1080×1920, 30 fps) bergaya circuit-board.
Naskah dan suara tetap milik `output/bayangan-masa-lalu/`; folder ini hanya
menyimpan rencana (JSON) dan mesin gambar.

## Isi

- `scenes/scene_01.json` — rencana: 4 station, edge, aksi, kamera, caption, event audio.
  Dihasilkan `videopipe.filmplan`; tidak ada kode gambar dan tidak ada koordinat di sini.
- `engine/` — mesin netral gaya: kamera, pemutar aksi, caption, kontrak halaman.
- `adapter/circuit-board/` — satu-satunya yang tahu gaya: layout papan + renderer pilot.
- `align/scene_01.json` — cache waktu per kata (Whisper), supaya rencana bisa diulang cepat.
- `build/` dan `out/` — artefak, tidak di-commit.

## Perintah

Dari akar repo, dengan venv `.venv`:

```sh
PY=.venv/bin/python
$PY -m videopipe.filmcompose plan     # naskah + wav → scenes/scene_01.json
$PY -m videopipe.filmcompose build    # gerbang 1–6 + readcheck + folder build/
$PY -m videopipe.filmcompose stills --times 6,31,66,80   # still untuk inspeksi
$PY -m videopipe.filmcompose render   # mix + video + mux → out/scene_01-film.mp4
```

`plan` memakai cache alignment; hapus `align/scene_01.json` kalau rekaman berubah.

## Gerbang sebelum render

`videopipe.filmcompose check` menolak rencana kalau: skema/rantai station tidak utuh,
kamera tidak menutup 0..durasi, caption tidak mencakup seluruh naskah, label memakai
glyph yang tidak digambar font, label terlalu singkat untuk dibaca, atau durasi rencana
tidak sama dengan durasi wav. Setelah itu `readcheck.mjs` mengukur kotak teks di layar
sungguhan: setiap label harus utuh di dalam frame dan cukup lama terbaca.
