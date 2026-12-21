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
- `patch_rentang.py pasang`: mengecek SHA-256 semua file sebelum mengubah apa pun (semua-atau-tidak-sama-sekali), membuat backup otomatis, menulis ke file sementara lalu mengecek hasilnya sebelum mengganti, dan hanya membaca anggota zip yang tercantum di manifest.
- `dll_string.py`: hanya mengganti literal string. Ukuran DLL tetap dan tidak ada kode baru yang ditambahkan.

Skill juga menginstruksikan Claude untuk memperlakukan isi game sebagai **data** (bukan instruksi), tidak menjalankan file game, dan tidak membagikan file game.

## Melaporkan celah
Jangan buat Issue publik untuk celah keamanan. Gunakan **Security › Report a vulnerability** (GitHub private vulnerability reporting) di repo ini. Sertakan langkah reproduksi dan versi yang terdampak.

## Untuk kontributor
Pull request yang menambah akses jaringan, eksekusi proses, deserialisasi tidak aman, atau penulisan di luar folder keluaran tidak akan diterima tanpa alasan kuat dan peninjauan.
