# ADR-002: Emosi Pocket-TTS lewat referensi, bukan parameter

Keputusan: Pocket-TTS tidak punya parameter emosi; penyampaian diatur oleh prosodi rekaman referensi. Satu VO boleh memakai referensi berbeda per scene.

Alasan: temperature mengatur variasi acak, bukan emosi. Bawaan 0,3 menghasilkan keluaran datar; slider temperature dan decode steps per job ditambahkan 27 Des 2026 (commit `5ede267`), suara per scene menyusul (commit `b15134a`).

Konsekuensi: sampel referensi adalah aset produksi. Sampel ideal 10-15 detik, satu penutur, bersih. Energi yang tidak ada di sampel tidak bisa ditambahkan model.
