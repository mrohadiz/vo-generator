# ADR-003: Sanitasi teks sebelum sintesis

Keputusan: teks dibersihkan sebelum masuk model. Tanda baca yang tidak dikenal tokenizer Pocket (titik dua, titik koma, tanda seru) diganti koma atau titik; potongan dibatasi `POCKET_MAX_TOKENS` bawaan 40 dan dipecah di tanda baca; kata serapan di-respell lewat `LOANWORD_RESPELL` hanya setelah terbukti salah baca pada uji 3x.

Alasan: token tidak dikenal memicu jeda dan kata hilang, terverifikasi 27 Des 2026 (jeda 0,66 detik hilang sesudah patch, commit `2a009b8`; `database` menjadi `databeis` sesudah uji 9/9, commit `093dff3`).

Konsekuensi: kamus respell hanya tumbuh lewat bukti uji, bukan tebakan. Kata yang terbaca benar tidak diubah.
