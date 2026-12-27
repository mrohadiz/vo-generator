# ADR-001: Empat mesin suara dengan karakter berbeda

Keputusan: Supertonic (lokal, preset stabil), Pocket-TTS (lokal, kloning identitas), Gemini TTS (cloud, ekspresif terarah), Drama 3 (cloud, per tokoh teater). Tidak ada satu mesin yang dipaksa untuk semua.

Alasan: kestabilan, identitas, ekspresi, dan multi-tokoh adalah kebutuhan berbeda; memaksa satu mesin mengorbankan tiga lainnya.

Konsekuensi: penanda `[emosi X]` tidak berarti sama di semua mesin. Gemini menaatinya penuh, Pocket lewat rekaman referensi, Supertonic hanya tempo dan jeda. UI dan dokumentasi wajib menyatakan perbedaan ini.
