# Pilot: Circuit Board — 20 detik dari narasi "Industri AI"

Gaya: `circuit-board` (Lemo-Opuscar). Bahan: rekaman Enzo, 0,0–20,6 detik.
Keluaran: 1080×1920, 30 fps, subtitle Indonesia dibakar + `.srt`.

## 1. Tiga calon struktur

**A. Satu papan, satu penopang.** Kamera mulai makro di satu pad sumber, mengikuti cahaya naik melewati tiga komponen besar (akselerator, laboratorium model, awan), lalu menarik mundur sampai terlihat bahwa seluruh rantai itu duduk di atas satu jalur tembaga selebar satu pad.
→ Dipilih. Alasannya: narasi ini bergerak dari "valuasi triliunan" ke "satu tiang tunggal", dan gaya ini membuat "tiang" itu harfiah. Penarikan mundur di akhir adalah kalimat terakhir narasi, bukan hiasan.

**B. Tiga raja yang berlomba.** Tiga komponen menyala bergantian, masing-masing mencetak angka yang naik, lalu kamera menurun ke satu via di bawahnya.
→ Ditolak: tiga komponen bersaing membuat penonton mengira filmnya tentang ketiganya, padahal tesisnya tentang yang di bawah.

**C. Peta rantai pasok.** Papan sebagai peta: tambang, peleburan, litografi, perakitan, pusat data, sebagai stasiun di satu trace panjang.
→ Ditolak untuk pilot: butuh 40–60 detik agar tiap stasiun terbaca; untuk 20 detik hasilnya jadi denah yang lewat.

## 2. Logline dan busur

Satu papan yang tampak tak terbatas ternyata ditopang satu titik.

- **Setup (0–5 dtk):** papan gelap, satu jalur tembaga menyala dari bawah; tegangan naik. "Bahaya besar" belum ditunjuk.
- **Turn (5–14 dtk):** cahaya memecah ke tiga komponen besar; masing-masing menyala, angka valuasi mencetak di silkscreen. Skala terasa besar.
- **Ending (14–20,6 dtk):** kamera menarik mundur dan seluruh papan menyusut jadi satu jalur sempit di atas satu pad. Cahaya berhenti di pad itu; papan lain di luar tetap gelap.

## 3. Benchmark

- **Belajar:** *Seven Milliseconds* (demo gaya ini) untuk cara cahaya menjadi penjelasan; diagram satu-garis untuk disiplin "satu simbol satu fungsi"; fotografi makro PCB untuk rim tembaga dan kedalaman bidang.
- **Jangan ambil:** tata letak papan, label, dan jalur kamera demo; tata letak papan nyata mana pun; merek atau logo apa pun.

## 4. Daftar shot

| # | Waktu | Framing | Gerak kamera | Kenapa |
|---|---|---|---|---|
| 1 | 0,0–5,4 | Makro pada pad sumber di dasar papan | Naik perlahan sambil mengunci kepala cahaya (ride the pulse), z 0,55 → 0,30 | Menanam satu titik sebagai asal seluruh gambar; makro memberi tekstur tembaga dan ketidaknyamanan |
| 2 | 5,4–9,2 | Lebar sedang: tiga komponen sejajar | Whip pendek antar komponen, berhenti di tengah | Tiga nama dalam narasi butuh tiga kedatangan, bukan satu pan datar |
| 3 | 9,2–14,0 | Sedang, satu komponen mengisi sepertiga tinggi | Tahan terkunci (locked hold) sambil angka mencetak | Angka "triliunan" harus dibaca, jadi kamera berhenti |
| 4 | 14,0–20,6 | Dari sedang ke seluruh papan | Pull-out kontinu (rise while following) sampai tepi papan masuk frame | Titik balik narasi; satu-satunya gerak besar, jadi terasa sebagai pengungkapan |

Empat gerak berbeda: ride, whip, hold, pull-out.

## 5. Beat sheet

- 0,0–1,0 papan kosong gelap; satu via di dasar menyala; bunyi relay.
- 1,0–3,3 cahaya naik di jalur tunggal; ketukan 16-an mulai.
- 3,3–4,7 pad sumber berdenyut; narasi "bahaya besar"; denyut melemah satu ketukan.
- 4,7–5,7 jeda sunyi 0,9 dtk (papan tetap menyala).
- 5,7–7,4 whip ke komponen 1 (akselerator); pad menyala; label `U1` mencetak.
- 7,4–8,7 whip ke komponen 2 (laboratorium model); `U2`.
- 8,7–9,9 whip ke komponen 3 (awan); `U3`.
- 9,9–13,3 tiga pad menyala bergantian, angka `3.4T` mencetak dan naik tiga langkah.
- 13,3–14,0 sunyi kedua; cahaya berhenti bergerak.
- 14,0–19,0 pull-out; tepi papan masuk; jalur tunggal terlihat sebagai satu-satunya sambungan.
- 19,0–20,6 tahan pada seluruh papan; hanya satu pad yang menyala; LED daya tetap hidup.

## 6. Cue map

Tempo 96 BPM (0,625 dtk per ketukan), 4/4. Ketukan jatuh di 0,0 · 0,625 · 1,25 …
- Bagian A (0–5,4): drone 50 Hz (G1) + ketuk 16-an, tanpa melodi.
- Bagian B (5,4–14,0): drone naik satu oktaf; tiap kedatangan komponen = relay click; angka = glockenspiel satu nada per langkah.
- Bagian C (14,0–20,6): rhythm drop, hanya tone panjang; pull-out diiringi noise sweep turun.
- Sunyi: 4,7–5,7 dan 13,3–14,0.

## 7. Desain suara

| Bagian | Ambience | Foley utama | Musik |
|---|---|---|---|
| A | hum papan (low-pass 400 Hz) | relay, scratch silkscreen | drone + tick |
| B | hum naik | tiga relay click, tiga nada glockenspiel | drone oktaf atas |
| C | hum turun jadi senyap | satu relay terakhir di 19,0 | tone panjang saja |

## 8. Subtitle dan tipografi

- Silkscreen: font monoline dirutekan 0/45/90°, huruf kapital, hanya kata kunci dan angka (`U1`, `AI ACCEL`, `3.4T`, `ONE SOURCE`). Tidak ada nama merek di papan — nama hanya ada di subtitle.
- Subtitle: piring gelap di safe area bawah, Noto Sans (OFL) 34 px, satu baris Indonesia, mengikuti waktu kata dari Whisper. Kata kunci ditebalkan.
- Judul papan (silk, 60 px ke atas) muncul hanya di akhir: `ONE SOURCE`.

## 9. Yang belum pasti

- 20 detik mungkin terlalu pendek untuk pull-out terbaca sebagai pengungkapan; kalau still menunjukkan tepi papan tidak sempat masuk, shot 4 dimulai 0,8 dtk lebih awal dan shot 3 dipotong.
- Kerapatan tekstur papan saat makro (via fence, mottling) belum diuji terhadap batas glow.

## 10. Catatan setelah produksi

- **Bidikan 4 berubah.** Rencana awal menarik mundur sampai seluruh papan masuk frame. Hasilnya: pad "satu sumber" jatuh tepat di bawah plat subtitle, jadi bukti terakhir tertutup teks. Kamera akhirnya berhenti di z 0,86 dengan papan tergeser ke atas — tepi bawah papan tetap terlihat, bagian atas terpotong, dan pad berada di atas plat.
- **Bidikan 1 juga bergeser.** Makro awal pada pad terlalu dekat: pad memenuhi layar sebagai bidang emas tanpa konteks. Kamera ditarik ke z 4,7 dan diturunkan sampai tepi bawah papan masuk frame, sehingga "satu sumber" terbaca sebagai satu-satunya konektor di tepi papan.
- **Mux resmi.** Mesin ini semula hanya punya ffmpeg 6.1.1, yang ditolak `core/render/mux.sh`. Sekarang FFmpeg 8.1.3 statis terpasang di `~/.local/opt/ffmpeg-8.1` (simlink di `~/.local/bin`), dan film ini digabung dengan `mux.sh` resmi: −14,0 LUFS, true peak −1,6 dBFS, LRA 3,9 LU. Catatan: 7.1 tidak lagi dipublikasikan sebagai build statis; 8.1 memenuhi syarat ≥7 yang dipakai perkakas.
- **Subtitle** hanya bahasa Indonesia, satu bahasa di dalam plat (gaya ini aslinya menumpuk dua bahasa). Plat memakai Noto Sans, bukan font silkscreen, karena subtitle dibaca dan silkscreen tidak.
- **Belum dikerjakan:** `.srt` ditulis manual (bukan `core/render/srt.py`), dan `readcheck.mjs` belum dijalankan — teks papan sudah diperiksa dengan mata pada still, bukan oleh alat.
