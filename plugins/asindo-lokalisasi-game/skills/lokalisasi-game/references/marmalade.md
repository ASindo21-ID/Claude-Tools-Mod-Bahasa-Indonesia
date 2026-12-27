# Game Marmalade SDK (s3e): letak teks & cara mengubahnya

Status: **teruji secara berkas** di satu game (THE GAME OF LIFE - The Official 2016 Edition, SDK 8.3,
Windows). Arsip hasil dibaca ulang dan dicocokkan byte per byte, tetapi game tidak pernah dijalankan
oleh alat ini. Minta pengguna mencoba di dalam game dan menyimpan backup.

## Ciri
- `README.txt` berbunyi "deployed using the Marmalade SDK", ada `app.icf`, `s3e.icf`.
- `<Game>.exe` (loader kecil) + `<Game>.s86` (kode game, sebenarnya DLL Windows) + `<Game>.dz` (semua data).
- `app.icf` berisi `[DERBH] autoload="<Game>.dz"`. File `.dcl` hanya daftar isi untuk alat pembuat arsip.
- `cek_game.py` mengenalinya dan langsung merangkum isinya.

## Yang TIDAK boleh disentuh
- **`.s86` dan `.exe`.** Loader menyimpan checksum binary game ("Dll checksum ... does not match stored
  checksum", "This loader is locked to loading a specific game binary"). Mengubah satu byte `.s86`
  membuat game menolak jalan, dan menambal loader supaya lolos berarti membobol pemeriksaan (aturan 8).
  Akibatnya teks yang ditulis langsung di kode (biasanya notifikasi jaringan/online) tetap berbahasa asli.
  Catat di BACA DULU. Cari kandidatnya dengan `strings -n 4 <Game>.s86` supaya bisa dilaporkan.
- `.lic` (lisensi SDK) dan DLL lain.

## A. Arsip `.dz`
```
S=scripts
python3 -I $S/marmalade_dz.py list    "<Game>.dz"
python3 -I $S/marmalade_dz.py ekstrak "<Game>.dz" kerja/dz          # folder harus kosong
python3 -I $S/marmalade_dz.py uji     "<Game>.dz"                   # format buatan skrip == alat asli?
# ... siapkan file yang berubah di kerja/ganti (path relatif sama dengan di arsip) ...
python3 -I $S/marmalade_dz.py bangun  "<Game>.dz" kerja/ganti "kerja/mod/<Folder Game>/<Game>.dz"
```
- `bangun` hanya mengompresi ulang file yang ada di `kerja/ganti`. File lain disalin tanpa disentuh.
  Di akhir harus muncul `VERIFIKASI OK` (arsip hasil dibaca ulang, semua file dicocokkan).
- Nama file yang tidak ada di arsip ditolak (mencegah salah ketik folder). Huruf besar/kecil diabaikan.
- Format (untuk perbaikan alat): magic `DTRZ`; tabel chunk 16 byte (offset, "panjang terkompresi",
  panjang asli, flag, nomor arsip). Di arsip Marmalade kolom "panjang terkompresi" berisi panjang
  ASLI; panjang terkompresi sebenarnya = jarak ke offset berikutnya. Flag `0x200` = LZMA.
  Chunk LZMA = header `.lzma` (properti `5d`, kamus 64 KiB, **ukuran asli 8 byte**) + aliran LZMA1
  yang tetap diakhiri penanda akhir. `uji` membuktikan hasil kompresi ulang file kecil identik
  byte per byte dengan arsip asli.
- Belum didukung (ditolak dengan pesan): arsip multi-file, satu file terbagi beberapa chunk,
  chunk non-LZMA yang perlu diganti.

## B. Tabel bahasa `.mofloloca` + `TagText.id`
- Satu file per bahasa di akar arsip (`en.mofloloca`, `fr.mofloloca`, ...). UTF-8, satu entri per
  baris, pemisah **CR** saja. Baris ke-N berpasangan dengan ID ke-N di `TagText.id` (pemisah CRLF).
- Kode game memuat `<kode bahasa>.mofloloca`, dengan `en` sebagai bawaan. Belum ada bahasa Indonesia,
  jadi **isi `en.mofloloca` yang diganti**.
```
python3 -I $S/marmalade_teks.py loca-dump  kerja/dz/TagText.id kerja/dz/en.mofloloca kerja/en.json
# isi kolom "teks" (simpan terjemahan di file .py/.json terpisah supaya bisa diulang)
python3 -I $S/marmalade_teks.py loca-panjang kerja/id.json kerja/dz     # bandingkan dgn bahasa resmi
python3 -I $S/marmalade_teks.py loca-build kerja/dz/en.mofloloca kerja/id.json kerja/ganti/en.mofloloca
```
Jebakan yang ditemukan:
- **Ganti baris ada dua macam** di tabel yang sama: tulisan dua karakter backslash + `n` (mayoritas)
  dan LF sungguhan (satu-dua entri). Pertahankan persis; `loca-build` menolak kalau jumlahnya beda.
- Placeholder `[var=AMOUNT]`, `[var= NUMBER]` (ada spasinya), `[x]` harus utuh.
- Banyak kalimat **disambung oleh kode**: `"Player is receiving "` + angka + `" from player "`.
  Spasi di awal/akhir adalah bagian dari kalimat. Susun potongan Indonesia supaya tetap wajar saat
  disambung dalam urutan yang sama (nama/angka tidak bisa dipindah).
- Banyak ID kembar `EMPTY_TEXT_ID` dan isi `EMPTY TEXT`: itu pengisi tempat. Biarkan.
- Nama bahasa di menu = entri `LOCAL_ENGLISH_TEXT` dst. Ganti yang Inggris menjadi `Indonesia (ASindo)`.
- Ada entri metadata toko (`STORE_*`) yang tidak tampil di game; terjemahkan saja, murah.
- Tidak ada kotak teks otomatis mengecil yang bisa diandalkan. Pakai `loca-panjang`: kalau terjemahan
  tidak lebih panjang dari terjemahan resmi terpanjang, ia muat sebaik bahasa resmi.

## C. Teks hardcode di layout `.mogui`
Layout GUI berupa teks mirip XML: `<View Type="Label"> Name = ...; Text = ...; TextID = ...; </View>`.
```
python3 -I $S/marmalade_teks.py mogui-scan  kerja/dz/GUI kerja/dz/TagText.id kerja/mogui.json
# isi "baru" untuk status hardcode / id-hilang yang tampil ke pemain
python3 -I $S/marmalade_teks.py mogui-apply kerja/dz/GUI kerja/mogui_id.json kerja/ganti/GUI
```
- `tabel`: `TextID` ada di `TagText.id` -> teks dari tabel; `Text` hanya contoh. Jangan diubah.
- `id-hilang`: `TextID` menunjuk ID yang **tidak ada** di tabel -> game memakai `Text`. Ini mudah
  terlewat (contoh: `MAIN_MENU`, `OK`, `YOU_WIN`). Wajib diterjemahkan di `.mogui`.
- `hardcode`: tanpa `TextID`. Sebagian memang tampil ("Game Paused!", "Cancel"), sebagian contoh
  yang ditimpa kode (angka, "P1", "DEVICE NAME HERE", "MOGGIE"). Terjemahkan yang berupa kata/kalimat
  UI; lewati angka, nama contoh, dan teks debug.
- Nilai `Text` berakhir di `;` -> terjemahan **tidak boleh berisi titik koma**. Beberapa baris asli
  tidak diakhiri `;`; bentuknya dipertahankan apa adanya.
- Teks hukum (EULA/Terms/Privacy Policy, puluhan paragraf di `TermsOfUsePage*.mogui`,
  `PrivacyPolicyPage*.mogui`): bahasa resmi lain pun membiarkannya dalam bahasa Inggris. Default:
  **dibiarkan** (terjemahan dokumen hukum bisa menyesatkan), laporkan ke pengguna.
- File untuk platform lain (Chromecast/seluler: `Cast*`, `Sender/`, `Receiver/`, `Mobile/`) murah
  diterjemahkan sekalian; tidak perlu menebak mana yang dipakai versi PC.

## D. Tekstur, sprite, dan font di `*.group.bin`
```
python3 -I $S/marmalade_grup.py list   kerja/dz                       # semua tekstur
python3 -I $S/marmalade_grup.py dump   kerja/dz/spritesheets/x.group.bin kerja/png
python3 -I $S/marmalade_grup.py sprite kerja/dz/spritesheets/x.group.bin kerja/dz/GUI   # kotak sprite + nama
# edit salinan PNG -> kerja/png_edit (NAMA SAMA), lalu:
python3 -I $S/marmalade_grup.py build  kerja/dz/spritesheets/x.group.bin kerja/png_edit kerja/ganti/spritesheets/x.group.bin
python3 -I $S/marmalade_grup.py font   kerja/dz/fonts/en.group.bin kerja/font   # lalu cek_font.py
```
- Tekstur disimpan **tanpa kompresi** (RGBA 8888 atau RGB 888), jadi pengeditan tidak menurunkan
  mutu dan ukuran file tetap. `build` memverifikasi hanya byte piksel tekstur itu yang berubah.
- Lihat SEMUA atlas (`spritesheets/`, juga tekstur model 3D di grup lain). Tulisan sering berupa
  sprite kecil: bendera bahasa, label kartu, kata di papan minigame.
- Nama resource di-hash (`hash_nama()` = djb2, huruf kecil). `sprite ... FOLDER_GUI` mencocokkan
  `SpriteSheetIndexID` di `.mogui` dengan hash, jadi kotak sprite bisa dicari dari namanya
  (contoh: bendera pilihan bahasa Inggris = `USAUK`).
- **Bendera**: timpa RGB di dalam kotak sprite, pertahankan alpha asli, dan tiru gaya bendera lain
  di atlas yang sama (kilap, bayangan bawah). Jangan mengubah piksel di luar kotak sprite.
- Font = berkas TTF/OTF utuh di `fonts/<bahasa>.group.bin`, bukan atlas. Huruf Latin lengkap, jadi
  karakter baru (misalnya "J" yang tidak dipakai teks Inggris) aman. Buktikan dengan `cek_font.py`,
  jangan hanya mengandalkan `cek_karakter.py`.
- Header tekstur (27 byte setelah ukuran + hash): flag(4), 2 byte, skala UV float x2, format(1)
  `0x0e`=RGBA / `0x0a`=RGB, flag(2), lebar(2), tinggi(2), pitch(2), palet(4); piksel; 1 byte penutup.

## E. Paket & pemasangan
- Mod = satu file `<Game>.dz` pengganti (dalam folder bernama sama dengan folder game). Pengguna
  menimpa file itu saja. Backup: salin `<Game>.dz` asli, atau Verify integrity di Steam.
- Untuk dibagikan ke pemain lain: **jangan** unggah `.dz` (isinya aset game). Bagikan folder
  `ganti` versi patch: `patch_rentang.py buat kerja/dz kerja/ganti patch.zip` (hanya rentang yang
  berubah), lalu pemain menjalankan `marmalade_dz.py ekstrak` -> `patch_rentang.py pasang` ->
  `marmalade_dz.py bangun` pada game milik sendiri.

## F. Verifikasi wajib
1. `marmalade_dz.py bangun` berakhir `VERIFIKASI OK`.
2. Ekstrak arsip hasil ke folder baru; `diff -rq` terhadap ekstraksi asli harus menampilkan
   persis daftar file di `kerja/ganti`, tidak lebih.
3. Dump ulang tekstur **dari arsip hasil** dan lihat gambarnya (bukan PNG di folder kerja).
4. `cek_font.py` untuk semua font + `loca-panjang` untuk panjang teks.
