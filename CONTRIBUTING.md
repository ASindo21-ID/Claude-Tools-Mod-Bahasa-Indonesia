# Kontribusi

Terima kasih sudah mau membantu!

- **Bug**: buka Issue berisi nama game (engine & versi Unity/Unreal bila tahu, keluaran `cek_game.py`), perintah yang dijalankan, dan pesan galat lengkap. **Jangan lampirkan file game.**
- **Pull Request**:
  - Satu perubahan per PR, dengan penjelasan singkat dalam Bahasa Indonesia atau Inggris.
  - Skrip tetap: tanpa akses internet, tanpa menjalankan proses/skrip luar, tanpa `eval`/`exec`/`pickle`, tidak menimpa file sumber, dan path dari luar divalidasi (`common.check_rel` / `safe_join`).
  - Uji dengan game milik sendiri dan jelaskan cara mengujinya. Untuk format biner (pak, utoc, locres, paket Zen, dz), sertakan uji round-trip: baca lalu tulis tanpa perubahan harus identik byte per byte.
  - **Laporan uji di game sangat dibutuhkan** untuk fitur Unreal (baru teruji di satu game UE 5.8; .pak/.locres dan UE4 masih eksperimental) dan Marmalade SDK (baru terverifikasi di tingkat berkas pada satu game): sebutkan game, versi engine/SDK, dan apakah mod tampil benar.
  - Jangan menambahkan file game, font berhak cipta, atau teks terjemahan game (dialog game adalah milik developer).
- **Gaya bahasa**: usulan perubahan aturan di `references/gaya-bahasa.md` sebaiknya disertai contoh sebelum/sesudah.
