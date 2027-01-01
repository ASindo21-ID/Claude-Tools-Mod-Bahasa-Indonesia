# Riwayat versi

## v1.3.2 (Desember 2026)
Dukungan engine **Stingray / Bitsquid**, arsip **ZIP terpecah (.z01 ... .zip)**, dan alat **gambar ulang berbasis resep** untuk semua
engine. Dari pengalaman melokalisasi Helldivers 2 (11.902 teks unik dan 73 gambar).
- **Teks teruji tampil di game** (30 Desember 2026, Helldivers 2). Di tingkat berkas, 23.561 string dibaca ulang dari patch hasil
  (jumlah, ID, tag, dan cap waktu cocok), dan 73 tekstur dibaca ulang dengan pembaca terpisah. Tekstur dan kamus XAML **belum
  dilihat di game**. Game memakai anti-cheat, jadi mod bisa ditolak; alat ini tidak melewatinya.
- **Tidak ada yang dihapus.** Semua file, perintah, dan opsi v1.3.1 tetap ada.

Baru:
- `stingray_teks.py`: teks semua bahasa di game Stingray: `info`, `cari`, `dump`, `build`, `cek`. Hasilnya file `.patch_N`; file asli
  tidak disentuh. Cap waktu subtitle dijaga otomatis, dan versi HURUF BESAR dibuat sendiri. Kamus XAML (label antarmuka NoesisGUI
  yang terpisah dari bank teks) ikut dengan `--kamus`.
- `stingray_tekstur.py`: tekstur Stingray: `list`, `ambil` (bisa versi kecil untuk OCR), `pasang` (bisa digabung dengan patch teks).
  Format BC1, BC3, BC4, BC5, BC7, RGBA8, BGRA8, R8.
- `stingray_util.py`: pustaka bersama untuk dua alat di atas. Mengenali data `bundles.nxa` dan paket biasa.
- `zip_pecah.py`: ZIP terpecah gaya WinZip/WinRAR: `list` dan `ekstrak`, bisa sebagian saja (`--cocok REGEX`), tanpa menggabungkan
  bagian-bagiannya dulu. Mendukung ZIP64 dan mengecek CRC.
- `gambar_ulang.py`: ganti tulisan di banyak PNG dengan satu resep JSON: hapus huruf tanpa merusak gambar di belakangnya, teks miring,
  melingkar, berbayang, berbingkai, dan atlas yang diputar 90 derajat. Perintah `relief` menghitung ulang normal map huruf.
- `references/stingray.md`: panduan engine Stingray, termasuk peringatan anti-cheat.

Diubah:
- `ekstrak_aman.py`: menerima `.z01 ... .zip` dan `.zip.001`.
- `cek_game.py`: mengenali Stingray, dan memberi tahu kalau ada Easy Anti-Cheat, BattlEye, GameGuard, atau XIGNCODE3.
- `SKILL.md`: engine baru, risiko anti-cheat disampaikan sebelum mulai, resep gambar, dan enam pelajaran baru.
- `references/tekstur.md`, `references/engine-lain.md`, `references/distribusi.md`, dan `templates/BACA_DULU.txt`: menyesuaikan.
- `requirements.txt`: tambah `lz4` dan `texture2ddecoder` (untuk Stingray).

## v1.3.1 (Desember 2026)
Pemeriksaan **teks yang terpotong/ketimpa**, pemeriksaan **DLL**, dan dukungan game yang semua datanya dikemas dalam satu
**`data.unity3d`**. Dari pengalaman memperbaiki mod Volcano Princess (Unity 6000.0, Mono) dan No One to See: Pinebark Camp
(Unity 2022.3, Mono).
- **Terverifikasi di tingkat berkas** (28 Desember 2026): pembacaan label dicocokkan pada 13 set file game Unity 2019.2
  sampai 6000.0; `cek_dll.py --semua` tidak memberi alarm palsu pada 29 DLL dari berbagai game, lalu 200 DLL lain dari tiga game.
  Hasil di `data.unity3d` dicocokkan dengan hasil di file lepas pada 8 set file game (Unity 2019.2 sampai 6000.0); wadahnya
  dirakit sendiri dari file lepas itu. `teks_ui.py atur` dan `data.unity3d` **belum teruji di game**.
- **Tidak ada yang dihapus.** Semua file, perintah, dan opsi v1.3.0 tetap ada. Dengan masukan yang sama, `unity_string_mb.py
  apply` dan `dll_string.py` menghasilkan berkas yang identik dengan v1.3.0, dan semua teks yang ditemukan `scan` v1.3.0
  tetap ditemukan (diuji pada 13 set file game dan 6 DLL). Yang hilang dari `scan` hanya noise seperti "ff&". Pengecualian:
  di Unity 6 isinya sama, tetapi letak objeknya sekarang mengikuti file asli (lihat Diperbaiki).

Baru:
- `teks_ui.py`: label antarmuka Unity, dibaca dari komponennya (UI Text, TextMeshPro, TextMesh).
  - `daftar`: semua label beserta jalur objeknya dan apakah diatur sistem lokalisasi. Tidak menebak dari string, jadi label
    satu kata, satu huruf, dan angka ikut, tanpa noise. Kelas turunan Text/TextMeshPro buatan game juga ikut. Hasilnya bisa
    langsung dipakai `unity_string_mb.py apply`.
  - `cek`: terjemahan yang terpotong, menimpa teks lain, keluar dari kotak atau gambar latarnya, padahal teks aslinya tidak.
    Dihitung dengan font dan kotak dari game itu sendiri.
  - Sumbernya boleh folder data, satu file, bundle, atau `data.unity3d`. Folder yang salah ditolak dengan pesan jelas, bukan
    dilaporkan "0 temuan".
  - `uji`: coba teks tertentu di label tertentu. `atur`: ukuran huruf, Best Fit/Auto Size, lebar kotak, dan posisi.
- `cek_dll.py`: membandingkan DLL asli dan hasil mod: method yang berubah, pasangan teks lama dan baru, placeholder atau spasi
  yang hilang, dan susunan IL (kedalaman stack, lompatan, penunjuk teks). Teks donor dipisahkan dari teks terjemahan.
  Terbukti menangkap kesalahan nyata yang membuat satu layar game berhenti di angka contoh. Hanya membaca file.
- `unity_ui_util.py`: pustaka bersama untuk `teks_ui.py` dan `unity_string_mb.py`.
- **`data.unity3d`**: teks di komponen (`unity_string_mb.py scan`/`apply`), TextAsset (`unity_teks.py`), tabel I2 (`unity_i2.py`),
  dan tekstur (`tekstur.py`) di dalamnya bisa diganti langsung, dengan perintah yang sama. Bagian yang tidak diubah tetap
  identik, dan setiap hasil dimuat ulang lalu dicocokkan. Gambar dan model dibaca seperlunya, jadi file 1 GB (isi 2,6 GB)
  cukup dengan memori sekitar 650 MB. Pustakanya: `data_unity3d.py`.
- `patch_rentang.py`: mode `susun` untuk `data.unity3d`. Hanya blok yang berubah yang disimpan, walaupun ukuran filenya berubah:
  mod `data.unity3d` 1 GB (teks, ukuran huruf, tiga gambar) menjadi patch 0,8 MB.

Diperbaiki:
- `unity_string_mb.py`: label satu aksara (Mandarin/Jepang/Korea, misalnya "否" atau "1月") terlewat walau memakai `--kata`.
  Teks Kiril dan Thai, serta "OK"/"No" dengan `--kata`, sekarang juga ikut.
- `dll_string.py`: DLL tanpa teks sama sekali (banyak modul UnityEngine) tidak lagi berhenti dengan traceback.
- `unity_string_mb.py`: `"overflow": true` ditolak di game Unity 2019.2 ke atas karena letak datanya berbeda dari Unity 2018.
  Sekarang mengenali TMP 1.x, 2.0, dan 2.1 ke atas, serta UI Text versi baru. Cara v1.3.0 tetap dipakai sebagai cadangan.
- Unity 6: objek di file game ada di kelipatan 16 byte, tetapi hasil simpan memakai kelipatan 8, jadi semua objek ikut bergeser.
  Sekarang objek yang membesar ditaruh di ujung file dan objek lain tidak dipindah, sama seperti mod Volcano Princess.
- `unity_teks.py` dan `unity_i2.py`: di file yang berisi beberapa bagian, objek dengan `path_id` sama bisa tertukar atau
  ditolak. Sekarang kuncinya boleh memakai nama bagian (`resources.assets:123`), dan kunci yang mendua ditolak dengan jelas.
- `patch_rentang.py pasang`: kalau gagal di tengah jalan, file yang sempat diganti dikembalikan. Backup lama dari versi game
  sebelumnya diperbarui, tidak lagi dipakai begitu saja. File game yang terpaksa disimpan utuh di patch ditandai [CEK].

Diubah:
- `SKILL.md` dan `references/unity.md`: inventaris label memakai `teks_ui.py daftar`; `teks_ui.py cek` dan `cek_dll.py` masuk
  langkah verifikasi; pelajaran baru (label statis yang luput, ukuran huruf dari tabel, risiko mengubah kode DLL).
- `references/unity.md`: bagian B4 (`data.unity3d`, termasuk cara menjalankan langkahnya berantai) dan B5 (Unity 6).
- `references/distribusi.md`: perbaikan mod selalu berupa ZIP lengkap; patch kecil hanya tambahan.
- `unity_string_mb.py apply`, `unity_teks.py build`, dan `tekstur.py build --inline`: hasilnya dimuat ulang dan semua objek lain
  dicocokkan dengan aslinya. Kalau ada yang berbeda, hasilnya tidak ditulis.
- `cek_game.py` dan `dll_string.py`: menunjuk ke alat yang baru. `cek_game.py` juga mengenali game yang memakai `data.unity3d`.

## v1.3.0 (Desember 2026)
Dukungan **I2 Localization tanpa typetree**, **halaman web tertanam ZFBrowser** (`Resources/browser_assets`), dan
**halaman HTML**, ditambah perbaikan pemindaian teks Unity. Dari pengalaman melokalisasi The Game of Life 2 (Unity 2022.3,
IL2CPP), Welcome to the Game (Unity 2017.2, Mono), dan Welcome to the Game II (Unity 2018.2, Mono).
- **Terverifikasi di tingkat berkas** (27 Desember 2026): file hasil dibaca ulang dan dicocokkan dengan aslinya.
  Round-trip identik pada dua arsip `browser_assets` (130 dan 742 file) dan 175 + 157 dokumen HTML.
  **Belum teruji di game.**

Baru:
- `unity_i2.py`: tabel bahasa I2 (`I2Languages`) yang tidak membawa typetree: `cari`, `dump`, `build`, `uji`.
  Hanya string kolom bahasa yang diganti, byte lain disalin apa adanya. `build` memeriksa tag/placeholder dan memuat
  ulang hasilnya. Susunan I2 2.8.x teruji pada satu game; susunan lama dikenali tetapi belum teruji.
- `zfb_res.py`: arsip halaman web milik plugin ZFBrowser / Embedded Browser (penanda `zfbRes_v1`): `list`, `ekstrak`,
  `bangun`, `uji`. `bangun` hanya mengganti file yang sudah ada (nama sama persis), menyesuaikan ukuran dan offset,
  lalu memverifikasi seluruh isi arsip hasil.
- `html_teks.py`: teks di file HTML: `dump` (per kalimat, tag sebaris menjadi penanda bernomor), `apply` (menolak kalau
  penanda tidak cocok, lalu memastikan tag, skrip, CSS, dan komentar tidak berubah), `uji`.

Diperbaiki:
- `unity_string_mb.py`: **bug perataan 4 byte**. Setelah menemukan string yang panjangnya bukan kelipatan 4, pemindai
  bergeser dari batas kata sehingga semua string sesudahnya di objek itu terlewat. Akibatnya `m_Text` pada UI Text
  (label menu, tombol) tidak pernah ditemukan. Hasil `scan` versi lama bisa jauh lebih sedikit dari yang sebenarnya.
- `cek_game.py`: file `.pak` milik Chromium/CEF (browser tertanam) tidak lagi dikira Unreal Engine.

Diubah:
- `unity_string_mb.py`: opsi `scan --kata` (ikutkan label satu kata seperti QUIT/OPTIONS), teks dengan karakter kontrol
  nyasar di akhir tetap terbaca, dan entri PETA boleh diberi `"overflow": true` (UI Text dan TextMeshPro) supaya teks
  satu baris yang lebih panjang dari kotaknya melebar, bukan terlipat.
- `dll_string.py`: literal yang dipakai beberapa kelas dengan terjemahan yang sama ditimpa sekali di tempat, dan satu
  donor dipakai bersama untuk teks baru yang sama. Donor tidak lagi cepat habis.
- `unity_util.py`: `load()` mengambil versi Unity dari file game bila bundle dibuat dengan versi dibuang
  ("No valid Unity version found"); fungsi baru `versi_game()`.
- `cek_game.py`: melaporkan bila ada objek `I2Languages` atau `Resources/browser_assets` milik ZFBrowser, dan mengarahkan
  ke alat yang sesuai.
- `references/unity.md`: bagian B2 (I2 tanpa typetree), B3 (bundle tanpa versi), C2 (halaman web tertanam dan HTML),
  serta catatan baru untuk teks scene, TextMeshPro, dan literal bersama di DLL.
- `references/tekstur.md`: resep 9, peta pendamping (relief, kilap, cahaya).
- `SKILL.md`: inventaris menyebut alat baru dan `--kata`; pelajaran baru (antarmuka berupa gambar, `tekstur.py build
  --inline` untuk `.resS` besar, konten sensitif, `.pak` CEF, halaman web tertanam, halaman HTML, halaman yang tersimpan
  dua kali, baris yang terlewat OCR, peta pendamping).

## v1.2.0 (Desember 2026)
Dukungan **Marmalade SDK**, dari pengalaman melokalisasi THE GAME OF LIFE - The Official 2016 Edition (SDK 8.3),
dan **diagnosa penandatanganan Unreal**.
- **Terverifikasi di tingkat berkas** (27 Desember 2026, The Game of Life 2016): arsip `.dz` hasil dibaca ulang,
  642 file dicocokkan, hanya file yang diganti yang berbeda. **Belum teruji di game.**
- Penandatanganan Unreal: mode `--signed-eksperimen` **belum teruji** pada game signed.

Baru:
- `marmalade_dz.py`: arsip `.dz` (Dzip "DTRZ", chunk LZMA): `list`, `ekstrak`, `bangun` (hanya file yang berubah yang
  dikompresi ulang, hasil diverifikasi otomatis), dan `uji` (kompresi ulang file kecil identik byte per byte dengan asli).
- `marmalade_teks.py`: tabel bahasa `.mofloloca` + `TagText.id` (`loca-dump`, `loca-build`, `loca-panjang`) dan teks
  hardcode di layout `.mogui` (`mogui-scan`, `mogui-apply`). Menandai label yang `TextID`-nya tidak ada di tabel.
- `marmalade_grup.py`: tekstur, sprite, dan font di `*.group.bin` (`list`, `dump`, `sprite`, `build`, `font`).
- `cek_font.py`: cek glyph terjemahan langsung di berkas font TTF/OTF game.
- `unreal_sig.py`: diagnosa `.sig` dan container signed (`info`, `cek`, `tabel`). Tidak menambal exe, tidak mengganti
  public key, tidak mencari kunci.
- `references/marmalade.md`: panduan lengkap Marmalade + pelajaran dari The Game of Life.

Diubah:
- `cek_game.py`: mengenali Marmalade SDK (isi `.dz`, tabel bahasa, layout, resource) dan kunci checksum loader pada
  `.s86`; untuk Unreal melaporkan `.utoc` signed dan mengarahkan ke `unreal_sig.py cek`.
- `unreal_iostore.py`: container signed tetap ditolak secara default; flag baru `--signed-eksperimen` menghitung ulang
  tabel hash SHA1 per-blok (tanda tangan RSA dipertahankan apa adanya).
- `unreal_util.py`: membaca blok tanda tangan `.utoc`.
- `references/unreal.md`: bagian 1b tentang penandatanganan.
- `references/engine-lain.md`: baris Marmalade dan langkah untuk engine yang belum dikenal.
- `SKILL.md`: alur Marmalade, aturan penandatanganan, cek panjang terhadap bahasa resmi, dan pelajaran baru
  (dua macam ganti baris, ID teks yang hilang, kalimat sambungan, pemeriksaan integritas binary).
- `requirements.txt`: tambah `fonttools`.
- `templates/BACA_DULU.txt`: langkah pasang untuk Marmalade.
- `.gitignore`: abaikan file Marmalade (.dz, .s86, .mofloloca, .mogui, .group.bin).

Belum didukung: teks hardcode di binary `.s86` (dikunci checksum loader, sengaja tidak dilewati), arsip `.dz`
multi-file atau ber-chunk non-LZMA, tekstur Marmalade terkompresi.

## v1.1.0 (Desember 2026)
Dukungan **Unreal Engine**, dari pengalaman melokalisasi Drunken Goddess Reflux (UE 5.8).
- **Teruji di game** (22 Desember 2026, Drunken Goddess Reflux): patch IoStore .utoc/.ucas, tabel teks di paket Zen, dan tekstur.
- **Eksperimental**, belum teruji di game: .pak, .locres, dan Unreal Engine 4.

Baru:
- `unreal_pak.py`: baca .pak v3–v12 tanpa enkripsi (list, ambil, cari teks). Kompresi Zlib/Gzip/Oodle.
- `unreal_iostore.py`: baca IoStore UE5 (.utoc/.ucas v3–v8), cari teks, ambil paket, dan **patch** container.
  Paket pengganti ditambahkan di akhir .ucas, lalu offset, tabel blok, dan hash BLAKE3 diperbarui. Hasil diverifikasi otomatis.
- `unreal_locres.py`: dump/build file .locres (versi lama, 1, 2, 3). Round-trip identik pada 49 file .locres UE5.
- `unreal_tekstur.py`: daftar, ambil PNG, dan encode ulang tekstur di dalam paket (BC7/DXT5/DXT1/RGBA).
- `unreal_util.py`: pustaka bersama (FString, pak, IoStore, paket Zen, tekstur).
- `references/unreal.md`: panduan lengkap Unreal + pelajaran dari Drunken Goddess.
- `templates/contoh_tabel_zen_unreal.py`: contoh parser/builder tabel teks khusus di paket Zen.
- `requirements-unreal.txt`: `pyooz` (Oodle, opsional, pihak ketiga GPL-3.0+), `blake3`.

Diubah:
- `patch_rentang.py`: mode baru `grow` untuk file yang bertambah di ujung (mis. .ucas). Patch mod Unreal 366 MB jadi 1,1 MB.
- `cek_game.py`: mengenali IoStore, versi pak/utoc, enkripsi, file .sig, dan jumlah .locres.
- `SKILL.md`: alur Unreal dan panduan bekerja di Claude Code (langsung di komputer pengguna).
- `.gitignore`: abaikan file Unreal (.utoc, .ucas, .uasset, .uexp, .ubulk, .locres, .ufont, .sig).

Belum didukung: menulis/menyusun ulang .pak, pak/container terenkripsi, tekstur di .ubulk.

## v1.0.0
Rilis pertama: alur lokalisasi Unity (tabel Localization, TextAsset, teks scene, string DLL, tekstur),
ekstrak arsip aman, paket ZIP + BACA DULU, dan patch kecil.
