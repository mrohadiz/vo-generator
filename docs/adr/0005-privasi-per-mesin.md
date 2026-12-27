# ADR-005: Privasi per mesin dinyatakan terus terang

Keputusan: Supertonic dan Pocket-TTS lokal sepenuhnya. Gemini, Drama 3, dan fitur AI (analisis, pemetaan, rekomendasi, ambil URL) mengirim teks keluar, dan itu dinyatakan di README serta UI.

Alasan: naskah bisa berisi materi pribadi atau klien; pengguna harus tahu mesin mana yang meninggalkan mesin ini sebelum menekan generate.

Konsekuensi: fitur AI baru wajib menyatakan apakah ia mengirim teks keluar, dan menyediakan cadangan aturan generik bila AI tidak tersedia.
