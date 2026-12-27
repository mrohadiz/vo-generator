# ADR-006: Gaya Field Notes Notebook masuk katalog gaya visual

Keputusan: gaya visual brand jalur pribadi pemilik, Retro Engineering Notebook, didaftarkan ke katalog Lemo-Opuscar sebagai gaya resmi `field-notebook` (Field Notes Notebook). Definisi gaya disimpan di repo ini pada `styles/field-notebook/` dan ditautkan ke katalog lokal agar terbaca pemilih gaya tanpa mengubah upstream.

Alasan: analisa gaya visual untuk naskah Server-Shield memilih `ascii-crt`, `blueprint`, dan `dark-keynote`. Ketiganya cocok dengan subjek teknis tetapi bertabrakan dengan brand jalur pribadi. Pemilih AI hanya bisa memilih gaya yang ada di katalog, jadi brand yang tidak terdaftar tidak akan pernah terpilih. Sesudah gaya ini didaftarkan, analisa yang sama menempatkan `field-notebook` di peringkat pertama dengan skor 92 (commit 4909312).

Konsekuensi: token brand mengikat gaya ini, kertas Paper White `#F7F4EE`, tinta Ink `#2B2B2B`, aksen Warm Amber `#B07A3F`, tipografi Lora dan Inter, footer `@mrohadiz • mrohadiz.github.io`, teks layar maksimal 7 kata, satu aksen per adegan, tanpa subtitle terbakar. Gaya ini untuk explainer teknis personal, bukan cerita fiksi atau promosi produk umum. Definisi katalog belum sama dengan komposisi render; status siap render mengikuti ketersediaan komposisi di stylerender.
