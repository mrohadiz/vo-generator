# Generator komposisi per scene untuk film narasi penuh

Status: **rancangan**. Pratinjau gaya sudah jalan (`pilot-circuit/` + `style-previews.json`); dokumen ini
merancang tingkat berikutnya: satu narasi utuh (5–12 scene hasil TTS) menjadi satu film vektor Lemo-Opuscar
1080×1920, dengan komposisi per scene yang dibuat otomatis.

## 1. Masalah dan keputusan inti

Pilot membuktikan satu film 20 detik bisa dibuat bagus, tetapi seluruh isinya ditulis tangan: dunia papan
(`world.js`), kamera per segmen (`SEG`), caption, dan event suara. Untuk film 8 menit, menulis itu per scene
tidak masuk akal, dan membiarkan AI menulis JavaScript per scene juga tidak: satu kesalahan tanda kurung
menggagalkan render setelah 6 menit, dan hasilnya tidak bisa diperiksa sebelum dirender.

Keputusan: **AI tidak menghasilkan kode, ia menghasilkan rencana (JSON).** Satu *engine* JS yang ditulis
tangan sekali memutar rencana apa pun; yang berbeda antar scene hanya berkas data. Akibatnya:

- rencana bisa divalidasi sebelum satu bingkai pun dirender (id, cakupan kalimat, waktu baca label, lintasan kamera);
- memperbaiki film = mengubah JSON, bukan menambal skrip;
- determinisme gampang dijaga karena tidak ada kode yang lahir dari model.

Keputusan pendukung:

| Topik | Keputusan | Alasan |
|---|---|---|
| Kosakata AI | Tertutup: hanya `kind` stasiun, `do` aksi, dan 8 gerak kamera dari `STYLE.md` §6 | Model memilih, bukan mengarang. Tidak ada koordinat, tidak ada CSS |
| Geometri | Dikompilasi deterministik oleh `layout.js` dari graf stasiun + relasi | Posisi, routing 0/45/90°, clearance, dan anti-silang bisa diuji dan stabil |
| Sumber musik/efek | Disintesis (`filmaudio.py`), bukan aset | Sama seperti pilot; bebas lisensi dan ikut tempo rencana |
| Caption | Dibakar di dalam komposisi (pad `#sub`), plus `.srt` | Satu render, tidak perlu overlay terpisah; waktu sudah ada dari `align` |
| Gaya | Satu adapter per gaya; adapter pertama `circuit-board` | Hanya gaya ini yang komposisinya sudah terbukti; adapter lain menyusul |
| Pipa lama | `videos/*` (HyperFrames + B-roll) tetap untuk episode lama | Dua pipa hidup berdampingan sampai gaya vektor terbukti untuk film penuh |

## 2. Alur

```
output/<judul>/info.json + scene_XX.wav
        │
        ├─ align.align() ................ kata + waktu per scene (sudah ada)
        ├─ stylepick.recommend() ........ gaya + STYLE.md (sudah ada)
        │
        ▼
filmplan.py   ── AI per scene ──►  films/<judul>/scenes/scene_01.json   (rencana, bukan kode)
        │                         films/<judul>/film.json              (urutan, carry kamera, bed)
        ▼
filmcompose.py ── validasi gerbang §6 ── materialisasi folder render
        │                                  films/<judul>/build/scene_01/{index.html, plan.js, engine/, fonts/}
        ▼
video.mjs (per scene)  +  filmaudio.py (voice+bed per scene)  +  mux.sh
        │
        ▼
out/scene_01.mp4 … ── concat ──► films/<judul>/out/film.mp4
```

Setiap scene tetap satu komposisi Lemo yang sah (folder berisi `index.html` + `window.DUR`), jadi bisa
dirender, diinspeksi, dan diulang sendiri-sendiri. Ini juga yang membuat `stylerender.py` nanti bisa
memakai scene mana pun sebagai pratinjau.

## 3. Struktur berkas

```
films/<judul>/
  film.json                  urutan scene, gaya, palet, bed, parameter master
  engine/                    player netral gaya (ditulis tangan sekali, ~6 berkas)
  adapter/circuit-board/     kosakata gaya: world dari rencana, parts, post, palette
  scenes/scene_01.json       rencana scene (data; satu-satunya yang ditulis AI)
  build/scene_01/            bahan render, dibuat ulang tiap build (tidak masuk git)
  out/                       video/audio per scene + master
```

Kenapa `build/` dipisah: Lemo memasang **satu folder** di `/@film/` (`serve.mjs` → `filmDir`), jadi font,
engine, dan rencana harus berada di dalam folder komposisi. `build/` memuat salinan yang selalu segar dari
`engine/`, `adapter/`, dan `fonts/`, sehingga tidak pernah ada salinan basi seperti pada `pilot-circuit/`.

## 4. Kontrak data

### 4.1 `scenes/scene_01.json` (keluaran AI, satu per scene)

```json
{
  "id": "scene_01",
  "dur": 81.52,
  "beats": [
    { "t0": 0.0, "t1": 14.2, "name": "Satu titik", "intent": "satu paket berjalan dari tepi ke inti" }
  ],
  "stations": [
    { "id": "fab",  "label": "FABRIKASI", "kind": "module", "role": "asal" },
    { "id": "pack", "label": "PAKET",     "kind": "chip",   "role": "tahap" },
    { "id": "dc",   "label": "PUSAT DATA", "kind": "capBank", "role": "tujuan" }
  ],
  "edges": [
    { "id": "t_main", "from": "fab", "to": "pack", "kind": "chain" },
    { "id": "t_2",    "from": "pack", "to": "dc",  "kind": "chain" }
  ],
  "actions": [
    { "do": "pulse",   "t0": 0.4,  "t1": 6.2, "trace": "t_main", "flow": "dc", "speed": 1.0 },
    { "do": "arrive",  "t": 6.5,  "station": "pack" },
    { "do": "label",   "t": 6.9,  "label": "cap_pack", "hold": 2.6 },
    { "do": "scale",   "t": 40.0, "to": "whole", "move": "pull_out" },
    { "do": "fault",   "t": 72.0, "trace": "t_2" }
  ],
  "camera": [
    { "t0": 0.0, "t1": 6.2, "move": "ride",   "at": "fab", "z0": 4.7, "z1": 3.1 },
    { "t0": 6.2, "t1": 14.2, "move": "locked_macro", "at": "pack", "z0": 3.0, "z1": 2.8 }
  ],
  "audio": [
    { "t": 0.9, "ev": "relay", "gain": 0.7 },
    { "t": 6.5, "ev": "relay", "gain": 0.7 }
  ]
}
```

Aturan yang divalidasi (bukan disarankan): `do` ∈ {pulse, arrive, label, scale, fault, glow, matched_cut};
`move` ∈ 8 gerak `STYLE.md` §6 (`ride`, `rise_follow`, `crash_zoom`, `locked_macro`, `whip`, `matched_cut`,
`plunge`, `pull_out`); setiap `station`/`trace`/`label` yang dirujuk wajib ada; `actions` dan
`camera` menutup `[0, dur]` tanpa lubang; setiap kalimat punya ≥1 aksi di rentang waktunya.

Caption **tidak** ada di rencana: dibuat dari `align` + kalimat asli (`beats.sentences`), supaya waktu
kata selalu berasal dari audio, bukan karangan model.

### 4.2 `film.json` (keluaran AI sekali per film)

```json
{
  "title": "Satu Titik",
  "style": "circuit-board",
  "size": "1080x1920",
  "fps": 30,
  "scenes": ["scene_01", "scene_02", "scene_03"],
  "carry": { "01>02": { "z_out": 0.86, "station_out": "whole", "z_in": 3.4 } },
  "bed": { "drone_hz": 49, "key": "A", "arc": [["00:00", 0.6], ["01:20", 1.0], ["01:30", 0.9]] }
}
```

`carry` adalah hukum sambung: zoom keluar di akhir scene menjadi zoom masuk scene berikutnya (gerak
menyambung, bukan potongan mati), sesuai disiplin `motion-doctrine` yang sudah dipakai proyek ini.

### 4.3 Kontrak halaman (dipenuhi `engine/`)

`index.html` → `main.js` dengan `window.DUR`, `window.render(t)`, `window.TEXTS(t)`, `window.EV`,
`window.READY` — sama persis dengan `core/README.md` dan `main.js` pilot, jadi `video.mjs`, `still.mjs`,
dan `readcheck.mjs` bekerja tanpa perubahan.

## 5. Engine dan adapter

`engine/` (netral gaya, tidak tahu apa itu papan sirkuit):

| Berkas | Isi |
|---|---|
| `player.js` | `plan → sc(t)`: aksi `pulse`→`dc/ac`, `arrive`→`flash`, `label`→`labels[id]`, `fault`, `glow`; interpolasi `glow` bebas gaya |
| `camera.js` | `camera` + `carry` → `{x, y, z, r}` per t; easing dari `core/lib.js`; larangan lompat tanpa `scale`/`matched_cut` |
| `captions.js` | kata + kalimat → cue 1–2 baris, aman di bawah 14% tinggi frame; `.srt` ditulis lewat `core/render/srt.py` |
| `labels.js` | jam baca label: mulai saat label utuh di frame, berhenti saat keluar |
| `events.js` | `EV` untuk `mix` (relay, bell, sweep) |
| `contract.js` | memasang `window.*`, `document.fonts.ready` → `READY` |

`adapter/<gaya>/` (khusus gaya, berisi semua yang demo sediakan): `world.js` (stations+edges → `BOARD`,
`TRACES`, `PADS`, `LABELS`, `SILK`, `VIAS`), `layout.js` (grid deterministik + routing `octi` + clearance +
anti-silang + keep-out label), `parts.js`/`render.js`/`post.js`/`palette.js`/`font.js` (salinan dari demo
gaya, boleh diedit), `vocab.js` (peta `kind` → builder nyata: `chip`, `capBank`, `xfmr`, `tag`, `box`, … dan
`flow` → warna).

Aturannya sama dengan yang sudah ditulis `STYLE.md` §10: salin ke proyek, jangan impor dari `styles/`.

## 6. Gerbang validasi (sebelum render)

Dijalankan `filmcompose.py`; satu kegagalan menghentikan build dengan pesan yang menyebut scene, aksi, dan
waktu — bukan render 6 menit yang berakhir `[pageerror]`.

1. **Skema + integritas**: JSON schema rencana; id unik; waktu menaik; semua rujukan ada; `dur` cocok dengan
   durasi WAV (±1/30 dtk).
2. **Cakupan**: setiap kalimat punya aksi; setiap beat punya kamera; tidak ada celah waktu.
3. **Jam baca label**: `hold ≥ max(1.5, 4.5/s CJK atau 15/s Latin)`, dan label utuh di frame selama hold —
   diuji dengan menyampel kamera tiap 0,1 dtk lalu memakai kotak dari `TEXTS(t)`.
4. **Safe area**: caption di bawah 14%; label tidak masuk pita depth-of-field; tidak ada teks terpotong tepi.
5. **Cakupan glyph**: setiap huruf/hanzi label ada di tabel font; kalau tidak, ganti kata (bukan `?`).
6. **Geometri**: tidak ada trace bersilang di lapisan yang sama, tidak ada stasiun bertumpuk, clearance ≥ 6 px.
7. **Determinisme**: `render(t)` dua kali pada t yang sama → hash piksel identik; sampel 3 bingkai dari dua
   proses render terpisah → identik (menangkap `Date.now`/`Math.random`).
8. **Master**: jumlah durasi scene = durasi audio total ±0,1 dtk; semua segmen 1080×1920/30 fps sebelum concat.

Gerbang 3, 4, dan 6 inilah yang paling sering menangkap kesalahan rencana AI sebelum menjadi video jelek.

## 7. Audio

`filmaudio.py` = `pilot-circuit/mix.py` yang digeneralisasi:

- **Voice**: rantai pilot (high-pass 70 Hz, presence 2,6–5,2 kHz, kompresi lembut) per scene; tanpa normalisasi
  per scene — loudness diukur sekali di master.
- **Bed**: drone dari `bed.drone_hz` (50/60 Hz mengikuti nada gaya), tremolo = aliran AC, gain mengikuti
  `bed.arc`; ducking oleh envelope voice seperti pilot (≈15–18 dB di bawah suara).
- **Event**: `EV` dari rencana (relay di `arrive`, bell di tujuan, noise sweep di `pull_out`, klik lebih rendah
  untuk `fault`) — disintesis deterministik dengan seed tetap.
- **Master**: `mux.sh` (-14 LUFS, true peak < -1 dBTP), sama seperti pilot.

## 8. Render dan biaya

Terukur di mesin ini (pilot 1080×1920, 618 bingkai, `--workers 3`): **8,8 bingkai/detik**, jadi ±0,11 dtk per
bingkai. Perkiraan: scene 45 dtk (±1.350 bingkai) ≈ 2,5 menit; film 8,5 menit (±15.300 bingkai) ≈ **30 menit**
ditambah concat dan audio. Berkas: encode pilot CRF 14 ±23 MB per 20 dtk, jadi master 8 menit ±550 MB —
master akhir sebaiknya dirender sekali pada 1080×1920 lalu di-encode ulang ke CRF 18 (±150 MB); pratinjau
memakai 540×960.

Render per scene bisa diulang tanpa menyentuh scene lain, dan berjalan sebagai job latar dengan pola yang sama
seperti `stylerender.py` (satu render sekaligus, progres per bingkai, hasil disajikan lewat `/output/...`).

## 9. Tahapan

| Tahap | Isi | Kriteria selesai | Perkiraan |
|---|---|---|---|
| M1 | `engine/`, `adapter/circuit-board/`, `filmplan.py` (1 scene), `filmcompose.py` gerbang 1–6 | Scene 1 "Bayangan Masa Lalu" (81,5 dtk) jadi film Lemo; tidak ada label yang gagal jam baca; mutu visual setara pilot | 2–3 hari |
| M2 | Multi-scene: `film.json`, `carry`, `filmaudio.py`, concat, master | Film 6 scene utuh, tanpa lompatan kamera di sambungan; durasi total cocok | +2 hari |
| M3 | Adapter gaya kedua (mis. `blueprint`) di atas engine yang sama | Rencana scene yang sama bisa dirender dua gaya tanpa mengubah JSON | +2 hari |
| M4 | Integrasi Studio: tombol "Buat film", progres per scene, pratinjau per scene | Panel menampilkan rencana, gerbang yang gagal, dan film hasil | +2 hari |

M1 sengaja tidak menyentuh gaya kedua, supaya yang diuji dulu adalah mutu satu film, bukan keluasan.

## 10. Risiko

| Risiko | Penanganan |
|---|---|
| Rencana AI masuk akal di JSON tetapi membosankan di layar ("papan hijau kosong") | Gerbang kepadatan: setiap beat wajib ≥2 aksi visual; tinjauan still per beat sebelum render penuh |
| Label keluar frame saat kamera bergerak | Gerbang 3 memakai kotak `TEXTS(t)` pada lintasan nyata, bukan perkiraan |
| Kamera menyambung jelek antar scene | `carry` wajib; uji sambungan dengan 0,5 dtk sebelum/sesudah potong |
| Biaya render 30 menit per iterasi | `still.mjs` per beat untuk iterasi cepat; render penuh hanya setelah gerbang lulus |
| Model memilih aksi yang tidak ada padanannya di adapter | `vocab.js` menolak `kind`/`do` asing; validator memeriksa sebelum render |
| Dua pipa (Lemo vektor vs HyperFrames B-roll) membingungkan | Satu tombol di Studio menyebut mesinnya; dokumentasi menyatakan pipe mana untuk gaya mana |

## 11. Keputusan yang masih terbuka

1. **Caption**: dibakar (seperti pilot) atau `.srt` saja supaya bisa diperbaiki tanpa render ulang? Rancangan
   ini membakar **dan** mengekspor `.srt`; kalau render ulang terlalu mahal, caption bisa dipindah ke overlay
   terpisah saat master.
2. **Rasio**: 9:16 saja untuk sekarang; 16:9 menuntut `layout.js` kedua (grid horizontal) dan dianggap adapter
   baru, bukan parameter.
3. **Bahasa label**: Indonesia (pilot) atau mengikuti gaya (`STYLE.md` circuit-board menyebut pasangan
   CJK+Latin)? Rancangan memakai satu bahasa sesuai narasi, karena hanzi buatan tangan menambah beban glyph.
4. **Nasib pipa B-roll**: dipensiunkan setelah M2 atau tetap untuk episode bergaya arsip?
