# Claude Tools Mod Bahasa Indonesia (ASindo)

Plugin dan skill untuk **Claude** yang membantu membuat **mod Bahasa Indonesia** untuk game PC. Mulai dari membongkar file game, menerjemahkan semua teks dengan gaya bahasa yang enak dibaca, mengganti tulisan di gambar (rambu, dokumen, surat, poster), sampai membuat paket mod siap pasang.

Dikembangkan dari pengalaman **ASindo** melokalisasi game Unity (Capsule Hotel, No One to See: Pinebark Camp, Volcano Princess), Unreal Engine 5 (Drunken Goddess Reflux), Marmalade SDK (THE GAME OF LIFE - The Official 2016 Edition), dan Stingray (Helldivers 2).

| Engine | Status |
|---|---|
| Unity (Mono) | Didukung: tabel bahasa, TextAsset, teks scene dan label antarmuka, string DLL, tekstur. Sejak v1.3.1 ada pemeriksaan teks yang terpotong/ketimpa, pemeriksaan DLL, dan dukungan game yang semua datanya dikemas dalam satu `data.unity3d` (terverifikasi di tingkat berkas) |
| Unity (IL2CPP) | Tabel & tekstur didukung, string hardcode belum |
| Unreal Engine 5 (IoStore .utoc/.ucas) | Didukung sejak v1.1: teks di paket, tekstur, patch container. **Teruji di game** pada satu game: Drunken Goddess Reflux (UE 5.8) |
| Unreal .pak / .locres, dan Unreal Engine 4 | **Eksperimental**: baca .pak, dump/build .locres. Menulis .pak belum didukung, belum teruji di game |
| Marmalade SDK (arsip .dz) | Didukung sejak v1.2: tabel bahasa .mofloloca, teks di layout .mogui, tekstur/sprite di .group.bin, bangun ulang .dz. Hasil **terverifikasi di tingkat berkas** pada satu game (The Game of Life 2016), **belum teruji di game**. Teks di binary .s86 tidak bisa diubah (dikunci checksum loader) |
| Stingray / Bitsquid (data `bundles.nxa` atau paket 16 digit heksa) | Didukung sejak v1.3.2: teks semua bahasa, subtitle, tekstur, dan mod berupa file `.patch_N` tanpa menimpa file asli. Teks **teruji tampil di game** pada satu game (Helldivers 2); tekstur baru terverifikasi di tingkat berkas. Game online dengan anti-cheat bisa menolak mod; alat ini tidak melewatinya |
| Engine lain | Panduan saja (lihat `references/engine-lain.md`) |

> Proyek komunitas. **Bukan** produk resmi Anthropic.

---

## Isi

| Bagian | Fungsi |
|---|---|
| **Skill `lokalisasi-game`** | Instruksi kerja untuk Claude: aturan keamanan, alur kerja langkah demi langkah, gaya bahasa ASindo, resep tekstur, dan cara membuat paket |
| `ekstrak_aman.py` | Ekstrak .zip/.7z dan versi terpecahnya (.7z.001, .zip.001, .z01 + .zip) dengan aman (menolak path berbahaya, cek bagian lengkap) |
| `zip_pecah.py` | ZIP terpecah .z01 ... .zip: lihat isi dan ambil sebagian saja tanpa menggabungkan dulu, dengan cek CRC |
| `cek_game.py` | Kenali engine dan letak teks, serta beri tahu kalau ada anti-cheat |
| `unity_lokalisasi.py` | Tabel Unity Localization (Addressables): dump, build, dan perbaikan CRC katalog |
| `unity_teks.py` | TextAsset (tabel JSON/CSV/XML) |
| `unity_i2.py` | Tabel bahasa I2 Localization (`I2Languages`) tanpa typetree: cari, dump, build (terverifikasi), uji round-trip |
| `teks_ui.py` | Label antarmuka Unity (UI Text, TextMeshPro, TextMesh): daftar lengkap, **cek teks yang terpotong/ketimpa/keluar kotak**, coba teks, dan atur ukuran huruf atau kotaknya |
| `unity_string_mb.py` | Cari & ganti teks statis di scene/prefab (TextMeshPro, dll.), termasuk di komponen data (dialog, dokumen) |
| `zfb_res.py` | Arsip halaman web tertanam ZFBrowser (`Resources/browser_assets`): list, ekstrak, bangun (terverifikasi), uji round-trip |
| `html_teks.py` | Teks di halaman HTML (misalnya hasil `zfb_res.py ekstrak`): dump per kalimat, apply terjemahan tanpa mengubah tag/skrip (terverifikasi), uji round-trip |
| `dll_string.py` | String hardcode di `Assembly-CSharp.dll` (Mono) |
| `cek_dll.py` | Periksa DLL hasil mod sebelum dikirim: apa saja yang berubah, dan apakah kodenya masih akan diterima Mono. Hanya membaca, tidak menjalankan |
| `tekstur.py` | Daftar/ambil/encode ulang tekstur (DXT1/DXT5/BC7/RGBA/RGB) dan pustaka edit gambar (hapus tulisan, tulis teks, rambu, dokumen, cap) |
| `gambar_ulang.py` | Ganti tulisan di banyak PNG sekaligus memakai resep JSON (teks miring, melingkar, berbayang, atlas yang diputar) dan hitung ulang normal map. Untuk semua engine |
| `pratinjau_grid.py` | Pratinjau gambar dengan grid koordinat |
| `cek_karakter.py` | Cek karakter terjemahan yang tidak ada di font game |
| `cek_font.py` | Cek glyph langsung di berkas font TTF/OTF game (lebih pasti bila font disimpan utuh) |
| `buat_paket.py` | ZIP + BACA DULU.txt, dipecah otomatis per 400 MiB |
| `patch_rentang.py` | Patch kecil (hanya byte yang berubah / ekor tambahan / blok `data.unity3d` yang berubah) + pemasang dengan backup & cek versi |
| `unreal_pak.py` | Unreal .pak (v3-v12, tanpa enkripsi): daftar, ambil, cari teks |
| `unreal_iostore.py` | Unreal 5 IoStore .utoc/.ucas: daftar, ambil, cari teks, **patch** (ganti paket + hash, terverifikasi) |
| `unreal_locres.py` | File .locres (tabel terjemahan standar UE): dump JSON & build ulang |
| `unreal_tekstur.py` | Tekstur Unreal: daftar, ambil PNG, encode ulang (BC7/DXT/RGBA) |
| `unreal_sig.py` | Diagnosa penandatanganan Unreal (.sig / container signed): apakah mod akan termuat. Tidak membobol tanda tangan |
| `marmalade_dz.py` | Arsip .dz Marmalade SDK: daftar, ekstrak, bangun ulang (terverifikasi), uji format |
| `marmalade_teks.py` | Tabel bahasa .mofloloca dan teks hardcode di layout .mogui: dump, build, cek panjang |
| `marmalade_grup.py` | Tekstur, sprite, dan font di .group.bin: daftar, ambil PNG, pasang kembali |
| `stingray_teks.py` | Teks Stingray/Bitsquid: daftar bahasa, cari, dump, bangun patch, cek (terverifikasi) |
| `stingray_tekstur.py` | Tekstur Stingray/Bitsquid: daftar, ambil PNG, pasang ke patch (bisa digabung dengan patch teks) |

## Cara pasang

### Di aplikasi Claude (web / desktop)
**Cara A: lewat marketplace (dapat update otomatis)**
1. Buka **Plugin** › **Tambahkan** › **Add marketplace**
2. Masukkan: `ASindo21-ID/Claude-Tools-Mod-Bahasa-Indonesia`
3. Pasang plugin **asindo-lokalisasi-game**

**Cara B: upload ZIP**
1. Unduh `asindo-lokalisasi-game.zip` dari halaman [Releases](https://github.com/ASindo21-ID/Claude-Tools-Mod-Bahasa-Indonesia/releases)
2. **Plugin** › **Tambahkan** › **Upload plugin** › pilih ZIP tersebut

Fitur **eksekusi kode / pembuatan file** di Claude harus aktif, karena skill ini menjalankan skrip Python. Di akun Team/Enterprise, admin organisasi bisa membatasi penambahan plugin.

### Di Claude Code (terminal / aplikasi desktop)
```bash
claude plugin marketplace add ASindo21-ID/Claude-Tools-Mod-Bahasa-Indonesia
claude plugin install asindo-lokalisasi-game@asindo-lokalisasi
pip install -r <folder plugin>/skills/lokalisasi-game/scripts/requirements.txt
# khusus game Unreal:
pip install -r <folder plugin>/skills/lokalisasi-game/scripts/requirements-unreal.txt
```
Di Claude Code, semua pekerjaan berjalan **di komputer Anda sendiri**. Claude membaca file game langsung dari folder yang Anda buka, menjalankan skrip dengan Python Anda, dan menulis hasilnya ke disk Anda. Tidak perlu upload, dan tidak ada batas ukuran kirim. Claude Code meminta izin sebelum mengedit file atau menjalankan perintah. Saran:
- Buka **salinan** folder game (atau folder kerja terpisah), jangan langsung folder instalasi Steam.
- Baca dulu perintah yang diminta izinnya sebelum menyetujui.
- Pemakaian token sebanding dengan jumlah teks game. Game besar bisa makan banyak kuota.

## Cara pakai
Buka chat baru, ketik `/` lalu pilih **lokalisasi-game** (atau cukup minta langsung), kirim file game Anda, lalu tulis misalnya:

> Tolong lokalisasi game ini ke Bahasa Indonesia, termasuk tulisan di gambar. Gantikan bahasa Inggris, label bahasanya "Indonesia (ASindo)".

Tips:
- Game besar: kompres jadi 7z atau ZIP multi-part (mis. 400 MB per bagian), kirim bertahap, dan bilang ke Claude untuk **menunggu sampai semua bagian lengkap**.
- Minta Claude menunjukkan pratinjau tekstur sebelum dan sesudah diedit.
- Tes di game, lalu kirim screenshot kalau ada teks yang terpotong atau kurang pas.

## Keamanan
- Skrip **tidak mengakses internet**, tidak menjalankan file dari game, tidak memakai `eval`/`exec`/`pickle`/shell.
- File game asli **tidak pernah ditimpa**. Semua hasil ditulis ke folder keluaran terpisah.
- Path dari arsip/patch divalidasi (menolak `..`, path absolut, symlink).
- Skill memerintahkan Claude untuk memperlakukan isi game sebagai **data**, bukan perintah.

Detail: [SECURITY.md](SECURITY.md).

## Hukum & etika
- Gunakan hanya untuk game yang Anda **beli secara sah**.
- **Jangan unggah file game** (asli maupun hasil mod, termasuk .pak/.utoc/.ucas/.dz) ke repo ini atau ke situs publik. Untuk berbagi, pakai patch kecil (`patch_rentang.py`) yang hanya berisi perubahan.
- Game, aset, dan font bawaan game adalah milik developernya. Lisensi MIT repo ini hanya untuk **alat dan dokumentasi** di sini.
- Game online dengan anti-cheat: mod bisa ditolak atau berisiko pada akun. Alat ini tidak berisi dan tidak menerima kontribusi berupa cara melewati anti-cheat.
- Hormati developer: kalau mereka melarang mod, jangan disebarkan. Banyak developer indie justru senang kalau dihubungi.

## Struktur repo
```
.claude-plugin/marketplace.json            katalog marketplace
plugins/asindo-lokalisasi-game/
  .claude-plugin/plugin.json               manifest plugin
  skills/lokalisasi-game/
    SKILL.md                               instruksi utama untuk Claude
    references/                            gaya bahasa, Unity, Unreal, Marmalade, Stingray, tekstur, distribusi, engine lain
    scripts/                               alat Python
    templates/                             BACA DULU, contoh peta DLL, contoh job tekstur, contoh tabel Unreal
```

## Riwayat versi
Lihat [CHANGELOG.md](CHANGELOG.md).

## Kontribusi
Laporan bug, perbaikan, dan dukungan engine baru dipersilakan lewat Issue / Pull Request. Lihat [CONTRIBUTING.md](CONTRIBUTING.md).

## Lisensi
[MIT](LICENSE) © ASindo21-ID
