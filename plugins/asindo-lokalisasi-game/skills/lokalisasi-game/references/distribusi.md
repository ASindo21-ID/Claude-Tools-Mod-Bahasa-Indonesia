# Paket & distribusi

## Untuk pengguna (pembuat mod)
- Default: **ZIP**. Pakai 7z hanya kalau diminta.
- Isinya folder data game dengan susunan yang sama seperti aslinya (misalnya `<Game>_Data/...`), ditambah `BACA DULU.txt`.
- Batas 400 MiB per file. `buat_paket.py` memecah otomatis menjadi `_Bagian1.zip`, `_Bagian2.zip`, dst. Setiap bagian bisa diekstrak sendiri dan isinya tidak saling menimpa. Bagian yang berisi teks diberi label WAJIB di BACA DULU.
- `BACA DULU.txt` memakai encoding Windows-1252 + CRLF supaya terbaca di Notepad lama. Hindari emoji dan karakter di luar cp1252.
- Tulis versi mod (v1, v2, ...). Kalau versi baru hanya menambah file, jelaskan apakah pengguna cukup menimpa saja.
- **Memperbaiki mod yang sudah dikirim:** selalu beri ZIP lengkap versi baru, karena ada pemain yang belum pernah memasang versi lama. Kalau file yang berubah jauh lebih kecil, tambahkan ZIP kecil dengan nama yang jelas, misalnya `..._v1.1_perbaikan_khusus_yang_sudah_pasang_v1.zip`, dan tulis syarat itu di baris pertama BACA DULU-nya.

## Untuk dibagikan ke pemain lain (publik)
**Jangan unggah file game utuh** (.assets, .resS, .dll, .bundle, .pak, .utoc/.ucas) ke situs publik. Isinya milik developer.
Gunakan patch kecil yang hanya berisi bagian yang berubah:
```
python3 -I scripts/patch_rentang.py buat  FOLDER_GAME_ASLI  FOLDER_MOD  Mod_ASindo_patch.zip
```
Bagikan `Mod_ASindo_patch.zip` bersama dua file skrip: `patch_rentang.py` dan `common.py` (dari folder `scripts/`).
Pemain memasangnya ke game milik sendiri (butuh Python 3, tanpa pustaka tambahan kecuali numpy untuk perintah `buat`):
```
python3 patch_rentang.py pasang  "C:/.../Nama Game"  Mod_ASindo_patch.zip
python3 patch_rentang.py kembalikan  "C:/.../Nama Game"  "C:/.../Nama Game_backup_asindo"
```
- Patch memeriksa SHA-256 semua file sebelum mengubah apa pun. Kalau versi game berbeda, patch ditolak tanpa mengubah apa pun.
- File asli dibackup otomatis.
- File yang hanya bertambah di ujung (misalnya `.ucas` Unreal hasil `unreal_iostore.py patch`) disimpan sebagai rentang yang berubah + ekornya saja (mode `grow`).
- `data.unity3d` disimpan sebagai daftar salinan dari file asli + blok yang berubah saja (mode `susun`), walaupun ukurannya berubah.
- Baris bertanda [CEK] saat `buat` berarti file game itu terpaksa disimpan utuh di dalam patch. Jangan diunggah ke publik.
- Kalau pemasangan gagal di tengah jalan (misalnya patch rusak), file yang sempat diganti dikembalikan seperti semula.
- Contoh nyata: mod tekstur Unity 500 MB menjadi patch 3,4 MB, dan mod Unreal Drunken Goddess 366 MB menjadi patch 1,1 MB.

Catatan lisensi untuk dibagikan:
- File terjemahan dan patch adalah karya Anda. File/aset game tetap milik developer.
- Hormati permintaan developer kalau mereka tidak mengizinkan mod. Banyak developer indie justru senang, jadi coba hubungi mereka.

## Template BACA DULU
Lihat `templates/BACA_DULU.txt`. Bagian wajibnya:
1. Judul + versi + "Bahasa Indonesia (ASindo)"
2. ISI: apa saja yang diterjemahkan (teks & gambar)
3. CARA PASANG: langkah timpa, daftar file yang ditimpa, saran backup, cara memilih bahasa
4. CARA HAPUS: kembalikan backup / Verify integrity of game files (mod berupa file tambahan, misalnya `.patch_N` di Stingray, harus dihapus manual)
5. CATATAN: yang sengaja dibiarkan, update game (pasang ulang), gameplay tidak diubah
