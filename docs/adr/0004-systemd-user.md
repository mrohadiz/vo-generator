# ADR-004: Berjalan sebagai systemd --user

Keputusan: Studio Narasi berjalan sebagai unit `tts-narasi.service` di `systemd --user`, bukan `pm2` dan bukan `nohup`.

Alasan: mesin sudah menstandarkan `systemd --user` untuk service lain; `pm2` menambah lapisan baru. Linger aktif, restart `on-failure`, `--no-reload` agar job panjang tidak terputus perubahan file.

Konsekuensi: `PATH` di unit eksplisit dan memaku versi Node nvm; upgrade Node mewajibkan memeriksa unit file. Restart manual sesudah update kode: `systemctl --user restart tts-narasi`.
