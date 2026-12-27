# Governance — Studio Narasi TTS Indonesia

## Proses dev
- Gunakan graphify untuk memetakan struktur kode yang akan disentuh sebelum mengedit; laporkan simpul dan relasi relevan.
- Gunakan rtk untuk menjalankan dan meringkas perintah; laporkan ringkasan, bukan log mentah.
- Bila graphify atau rtk gagal, berhenti dan laporkan. Jangan kembali ke cara manual tanpa persetujuan pemilik.
- Commit terpisah per fitur, stage hanya hunk yang terkait. Perubahan agent lain di working tree adalah koordinasi multi-agent, bukan untuk ditimpa atau ikut di-stage.
- Folder hasil generate dan graph (`graphify-out/`, `output/`) tidak masuk git kecuali diputuskan lain.

## Uji penerimaan
- Setiap fitur punya uji penerimaan yang bisa diverifikasi ulang: berkas ada, transkrip Whisper, isi `info.json`, status HTTP.
- Klaim perbaikan audio wajib bukti ukur: durasi, hening terdeteksi, kata hilang. Perasaan lebih enak bukan bukti.
- Respell kata serapan hanya sesudah uji sebelum dan sesudah tercatat.

## Batas keputusan
- Perubahan perilaku mesin, ambang, dan bawaan yang memengaruhi hasil suara adalah keputusan pemilik, bukan agent.
- Mengaktifkan linger, mengubah unit systemd di luar aplikasi ini, dan menghapus folder proyek adalah keputusan pemilik.
- Audio hasil generate sebelum patch tidak dianggap mewakili perilaku sesudah patch; generate ulang untuk menilai.

## Dokumentasi
- Keputusan arsitektur baru dicatat sebagai ADR bernomor berikutnya, dengan alasan dan konsekuensi, bukan hanya keputusan.
- README menyatakan kelemahan tiap mesin sejujur kelebihannya.
