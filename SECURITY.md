# Keamanan

## Yang dilakukan & tidak dilakukan skrip
| | |
|---|---|
| ✅ Membaca file game yang Anda berikan | ❌ Tidak mengakses internet / mengunduh apa pun |
| ✅ Menulis hasil ke folder keluaran terpisah | ❌ Tidak menimpa file game asli (skrip menolak bila keluaran = sumber) |
| ✅ Memvalidasi path dari arsip & patch | ❌ Tidak menjalankan `.exe`/skrip dari game, tidak memakai `eval`/`exec`/`pickle`/`shell=True` |
| ✅ Memverifikasi hasil (muat ulang, SHA-256, PSNR) | ❌ Tidak mengirim data ke mana pun |

Pengamanan khusus:
- `ekstrak_aman.py`: menolak path absolut, `..`, dan symlink di arsip, memeriksa kelengkapan multi-part dan ruang disk, serta folder keluaran harus kosong.
- `patch_rentang.py pasang`: mengecek SHA-256 semua file sebelum mengubah apa pun (semua-atau-tidak-sama-sekali), membuat backup otomatis, menulis ke file sementara lalu mengecek hasilnya sebelum mengganti, mengembalikan file yang sempat diganti kalau gagal di tengah jalan, dan hanya membaca anggota zip yang tercantum di manifest.
- `dll_string.py`: hanya mengganti literal string. Ukuran DLL tetap dan tidak ada kode baru yang ditambahkan.
- `cek_dll.py`: hanya membaca. DLL tidak dimuat atau dijalankan; susunan kodenya dihitung dari byte file.
- `teks_ui.py atur`: hanya mengubah ukuran huruf, cara membungkus, dan kotak label. Ukuran file tetap, dan hasilnya ditulis hanya kalau semua objek lain terbukti identik.
- `unreal_iostore.py patch`: hanya menulis `.utoc`/`.ucas` baru ke folder keluaran (folder game ditolak), menolak container terenkripsi dan path pengganti yang tidak ada di container, lalu memverifikasi hasil (chunk pengganti dibaca ulang, chunk lain dicek identik). Container signed ditolak secara default; flag `--signed-eksperimen` hanya menghitung ulang tabel hash per-blok dan **tidak** menyentuh tanda tangan RSA.
- `unreal_sig.py`: hanya mendiagnosa penandatanganan. Tidak menambal `.exe`/`.dll`, tidak mengganti public key, dan tidak mencari atau membuat kunci.
- `marmalade_dz.py bangun`: menulis `.dz` baru (arsip asli tidak disentuh), menolak nama file yang tidak ada di arsip, lalu membaca ulang hasil dan mencocokkan semua file. Path di dalam arsip divalidasi saat ekstrak.
- `marmalade_grup.py build`: ukuran file tetap, dan diverifikasi bahwa hanya byte piksel tekstur yang berubah.
- `zip_pecah.py`: nama file di arsip divalidasi (menolak `..`, path absolut, symlink), CRC setiap file dicek, dan file yang sudah ada tidak ditimpa. Arsip terenkripsi ditolak.
- `stingray_teks.py build` dan `stingray_tekstur.py pasang`: hanya menulis file patch baru ke folder keluaran (folder game ditolak), menolak terjemahan yang tag-nya tidak cocok, lalu membaca ulang hasilnya. File game, `.exe`, dan `.dll` tidak disentuh.
- `gambar_ulang.py`: hanya membaca PNG dan menulis PNG ke folder lain. Resep adalah JSON biasa (bukan kode), dan nama berkas di dalamnya divalidasi.
- Anti-cheat: `cek_game.py` hanya memberi tahu keberadaannya. Tidak ada alat atau petunjuk untuk melewatinya.
- Binary game yang dikunci checksum oleh loader (misalnya `.s86` Marmalade) **tidak diubah**, dan skill tidak menambal loader untuk melewati pemeriksaan itu.
- `unreal_pak.py` / `unreal_iostore.py ambil`: path di dalam arsip divalidasi sebelum ditulis (menolak `..`, path absolut).
- Pak/container terenkripsi **tidak didukung**, dan skill tidak membantu mencari kunci enkripsi.

## Dependensi pihak ketiga
- `pyooz` (opsional, untuk kompresi Oodle di game Unreal) adalah modul native pihak ketiga berlisensi GPL-3.0-or-later. Paket ini **tidak dibundel** di repo ini. Pengguna memasangnya sendiri dari PyPI lewat `requirements-unreal.txt`. Skill meminta Claude minta izin dulu sebelum memasangnya.

Skill juga menginstruksikan Claude untuk memperlakukan isi game sebagai **data** (bukan instruksi), tidak menjalankan file game, dan tidak membagikan file game.

## Melaporkan celah
Jangan buat Issue publik untuk celah keamanan. Gunakan **Security › Report a vulnerability** (GitHub private vulnerability reporting) di repo ini. Sertakan langkah reproduksi dan versi yang terdampak.

## Untuk kontributor
Pull request yang menambah akses jaringan, eksekusi proses, deserialisasi tidak aman, atau penulisan di luar folder keluaran tidak akan diterima tanpa alasan kuat dan peninjauan.
