# Riwayat versi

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
