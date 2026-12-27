# Game Unity: letak teks & cara mengubahnya

Folder data Unity: `<Game>_Data/`. Isinya antara lain:
- `globalgamemanagers`, `level0..N` (scene), `sharedassets*.assets`, `resources.assets`
- `*.resS` / `*.resource`: data besar (tekstur, audio) milik file `.assets` di sampingnya
- `Managed/Assembly-CSharp.dll`: kode game (Mono). Kalau yang ada `GameAssembly.dll` + `il2cpp_data`, berarti IL2CPP.
- `StreamingAssets/aa/`: Addressables (bundle + `catalog.json`)

## A. Unity Localization (com.unity.localization)
Tanda-tandanya: file `localization-string-tables-<bahasa>_assets_all.bundle` dan `localization-assets-shared_assets_all.bundle` di `StreamingAssets/aa/<platform>/`.
```
S=scripts
python3 -I $S/unity_lokalisasi.py dump  ".../localization-string-tables-english(en)_assets_all.bundle" ".../localization-assets-shared_assets_all.bundle" kerja/en.json
# isi kolom "teks" di kerja/en.json (simpan juga salinannya)
python3 -I $S/cek_karakter.py kerja/en.json kerja/en.json
python3 -I $S/unity_lokalisasi.py build ".../localization-string-tables-english(en)_assets_all.bundle" kerja/en.json "kerja/mod/<Game>_Data/StreamingAssets/aa/StandaloneWindows64/localization-string-tables-english(en)_assets_all.bundle"
python3 -I $S/unity_lokalisasi.py crc ".../aa/catalog.json" "kerja/mod/.../localization-string-tables-english(en)_assets_all.bundle" --out "kerja/mod/<Game>_Data/StreamingAssets/aa/catalog.json"
```
- Tabel bahasa Inggris yang diganti, supaya langsung terpakai.
- `crc` WAJIB. Tanpa itu, Addressables menolak bundle yang berubah.
- Nama bahasa di menu biasanya ada di DLL (lihat bagian D) atau di objek Locale.

## B. TextAsset (JSON/CSV/XML/teks berbahasa)
```
python3 -I $S/unity_teks.py list <Game>_Data/resources.assets
python3 -I $S/unity_teks.py dump <Game>_Data/resources.assets kerja/textasset
# buat file terjemahan, lalu peta {"<path_id>": "file.json"}
python3 -I $S/unity_teks.py build <Game>_Data/resources.assets kerja/peta.json kerja/mod/<Game>_Data/resources.assets
```
- Ganti TextAsset bahasa Inggris dengan isi terjemahan. Struktur (kunci, urutan, format) harus sama persis.
- Kalau sudah ada TextAsset bahasa Indonesia resmi, jadikan dasar lalu dirapikan.
- Cek juga `sharedassets*.assets` dan bundle.

## B2. I2 Localization tanpa typetree (`I2Languages`)
Banyak game (terutama IL2CPP) menyimpan semua teks di satu MonoBehaviour bernama `I2Languages`. Di build pemain objek
itu tidak membawa typetree, jadi `read_typetree()` gagal. `unity_i2.py` membaca susunan binernya langsung.
```
python3 -I $S/unity_i2.py cari  <Game>_Data                         # file, path_id, daftar bahasa, jumlah terisi
python3 -I $S/unity_i2.py uji   <Game>_Data/resources.assets        # round-trip HARUS identik sebelum menulis
python3 -I $S/unity_i2.py dump  <Game>_Data/resources.assets kerja/i2.json
# buat kerja/peta.json = {"Nama/Term": "teks Indonesia", ...}
python3 -I $S/unity_i2.py build <Game>_Data/resources.assets kerja/peta.json kerja/mod/<Game>_Data/resources.assets --bahasa en-GB
```
- `--bahasa` menerima nama, kode, atau indeks kolom. Ganti kolom bahasa Inggris (pasti ada dan pasti dimuat).
- `build` menolak kalau tag/placeholder (`<...>`, `{...}`, `%KATA%`, `&#10;`, `\n`, LF, tab) tidak sama dengan aslinya,
  atau kalau terjemahan kosong (string kosong membuat I2 jatuh ke bahasa cadangan; pakai satu spasi kalau memang
  harus "kosong", misalnya akhiran ordinal `st/nd/rd/th`).
- Hanya string kolom itu yang diganti; byte lain disalin apa adanya. Hasil dimuat ulang: objek lain dan bahasa lain
  harus identik (`VERIFIKASI OK`).
- Terjemahkan per teks Inggris UNIK lalu petakan ke semua term yang memakainya (banyak term berbagi teks).
- Pertahankan spasi di awal/akhir teks asli: banyak potongan kalimat yang disambung oleh kode.
- Kolom pertama sering bernama `Description` (catatan developer per term). Baca: sangat membantu konteks.
- Label di layout yang tidak punya komponen `Localize` (`mTerm`) sering tetap diisi kode saat game berjalan. Tandanya:
  placeholder di scene berbahasa campur (Portugis, Jerman) atau teks contoh ("Player name"). Jangan buru-buru mengubah
  bundle hanya untuk placeholder; laporkan ke pengguna sebagai kemungkinan sisa bahasa Inggris.
- Status: susunan I2 2.8.x teruji di tingkat berkas pada satu game (Unity 2022.3 IL2CPP). Susunan lama (ada
  `Description` per term) dikenali tetapi belum teruji.

## B3. Bundle yang versi Unity-nya dibuang
Build dengan opsi "strip Unity version" menghasilkan bundle berversi `0.0.0`; UnityPy menolak ("No valid Unity version
found"). `unity_util.load()` sekarang mengambil versi dari `globalgamemanagers`/`*.assets` game yang sama secara
otomatis, jadi semua skrip `unity_*.py` dan `tekstur.py` bisa membaca bundle seperti itu.

## C. Teks statis di scene / prefab (MonoBehaviour)
Contohnya teks TextMeshPro yang ditulis langsung di scene, seperti papan tanda 3D atau label yang tidak lewat sistem lokalisasi.
```
python3 -I $S/unity_string_mb.py scan <Game>_Data kerja/mb.json
# isi "baru" HANYA untuk entri yang memang tampil ke pemain
python3 -I $S/unity_string_mb.py apply <Game>_Data kerja/mb.json kerja/mod/<Game>_Data
```
- Banyak string di scene adalah placeholder yang ditimpa sistem lokalisasi saat game berjalan. Cocokkan dengan tabel: kalau sama dengan isi tabel, tidak perlu diubah.
- Panjang sama berarti patch byte langsung (paling aman). Panjang beda: objek diserialisasi ulang dengan padding yang disesuaikan.
- **Menu satu kata** (QUIT, OPTIONS, CONTINUE): tambahkan `--kata` saat `scan`. Tanpa itu string satu kata dibuang
  karena mirip nama field. Dengan `--kata` hasilnya penuh noise, jadi pilih dengan teliti:
  - JANGAN terjemahkan `Normal/Highlighted/Pressed/Disabled` (trigger animasi tombol) dan
    `Horizontal/Vertical/Submit/Cancel` (nama sumbu input). Itu bukan teks tampil.
  - Terjemahkan label hanya di objek UI Text (data mentahnya memuat `MaskableGraphic+CullStateChangedEvent` sebelum
    teks). Kata yang sama di objek data lain bisa berupa kunci atau jawaban yang dibandingkan oleh kode.
  - Nama file, URL, kode sandi, kunci, dan pilihan jawaban kuis yang harus cocok dengan sumber lain: biarkan.
- **Kotak teks sempit.** Di UI Text, lebar kotak biasanya pas dengan teks Inggris. Terjemahan yang lebih panjang
  terlipat ke baris kedua lalu terpotong. Pilihan: (1) cari padanan yang tidak lebih panjang, terutama untuk label
  yang berjajar (ON/OFF, LOW/MED/HIGH); (2) beri `"overflow": true` pada entri PETA supaya teks satu baris melebar
  (mengubah `m_HorizontalOverflow` ke Overflow). Ukuran font, lebar kotak (RectTransform `m_SizeDelta`), dan perataan
  bisa dibaca dari data mentah: `m_FontSize` ada 44 byte sebelum teks, overflow 12 byte sebelum teks.
- **TextMeshPro (TextMeshProUGUI).** Teksnya langsung setelah nama tipe `...CullStateChangedEvent...` (tanpa FontData
  di depannya), jadi offset-nya lebih kecil daripada UI Text di file yang sama. `"overflow": true` juga berlaku: alat
  mematikan `m_enableWordWrapping` (letaknya dicari dari pola `m_fontSize == m_fontSizeBase`, bobot font, lalu
  60 byte setelahnya; kalau polanya tidak cocok persis, alat menolak). Teruji di Unity 2018.2 (tingkat berkas).
- **Game tanpa pilihan bahasa:** kalau `scan` tidak menemukan teks menu sama sekali, menunya berupa tekstur (lihat E)
  atau TextMesh. Periksa keduanya sebelum melapor "tidak ada teks".
- Versi lama skrip ini (sebelum v1.3.0) melewatkan SEMUA `m_Text` UI Text karena salah perataan 4 byte. Kalau dulu
  hasil `scan` terasa terlalu sedikit, pindai ulang.

## C2. Halaman web tertanam: ZFBrowser `browser_assets`
Game yang memakai plugin ZFBrowser / Embedded Browser (ada `zf_cef.dll`, `Plugins/ZFEmbedWeb.dll`, `cef.pak`)
menyimpan halaman webnya dalam satu arsip: `<Game>_Data/Resources/browser_assets`, berpenanda `zfbRes_v1`.
Isinya HTML, CSS, JS, gambar, font, video. Teks bisa berupa HTML sungguhan atau satu PNG besar per halaman
(`<img usemap>` dengan `<area coords>` untuk tautan).
```
python3 -I $S/zfb_res.py uji     <Game>_Data/Resources/browser_assets            # HARUS "ROUND-TRIP OK"
python3 -I $S/zfb_res.py list    <Game>_Data/Resources/browser_assets
python3 -I $S/zfb_res.py ekstrak <Game>_Data/Resources/browser_assets kerja/ba
#   edit salinan file yang perlu saja, taruh di kerja/ba_ganti/ dengan path relatif yang sama
python3 -I $S/zfb_res.py bangun  <Game>_Data/Resources/browser_assets kerja/ba_ganti kerja/mod/<Game>_Data/Resources/browser_assets
```
- `bangun` hanya mengganti file yang sudah ada di arsip (nama sama persis, huruf besar/kecil ikut). Urutan entri
  tetap; ukuran dan offset disesuaikan; hasil dibaca ulang dan setiap file dicocokkan (`VERIFIKASI OK`).
- HTML: terjemahkan teks tampil dan `<title>` (kalau bukan nama situs). Jangan ubah `id`, `class`, nama file,
  `onClick`, `coords`, atau teks yang dipakai skrip sebagai kunci. Simpan dengan encoding dan akhir baris aslinya.
- PNG halaman: ukuran piksel harus sama dengan aslinya (HTML menyebut `width`/`height` dan koordinat tautan).
- Kunci/hash yang disisipkan game saat berjalan (lewat JS) tidak ada di file; jangan mencari atau menambahkannya.
- Teruji di tingkat berkas pada dua arsip (130 dan 742 file). Belum teruji di game.

**Halaman HTML sungguhan** (bukan gambar): pakai `html_teks.py` pada folder hasil `ekstrak`.
```
python3 -I $S/html_teks.py uji   kerja/ba                                   # HARUS "ROUND-TRIP OK"
python3 -I $S/html_teks.py dump  kerja/ba kerja/seg.json                    # {file, i, teks, jenis}
#   buat PETA {"teks asli": "terjemahan"} (boleh kunci "situs/file.html::teks asli" untuk satu file saja)
python3 -I $S/html_teks.py apply kerja/ba kerja/peta_html.json kerja/ba_id  # hanya file yang berubah; "VERIFIKASI OK"
python3 -I $S/zfb_res.py   bangun <arsip asli> kerja/ba_id kerja/mod/<Game>_Data/Resources/browser_assets
```
- Segmen = teks di antara tag blok. Tag sebaris (`<b>`, `<a>`, `<span>`, `<em>` kosong, `<img>`) menjadi penanda
  bernomor `<1>…</1>`, `<2/>`. Terjemahan wajib memuat penanda yang sama (urutan boleh berubah). Atribut yang ikut
  diterjemahkan: `value`, `placeholder`, `alt`, `title`. `<pre>`/`<textarea>` dipecah per baris.
- Isi `<script>`, `<style>`, komentar, `id`, `class`, `href`, dan nama file tidak pernah disentuh. `apply` membandingkan
  sidik struktur sebelum dan sesudah; kalau berbeda, tidak ada file yang ditulis.
- Jangan terjemahkan teks yang dibandingkan skrip (nama situs yang dipakai sebagai kunci, hash, alamat, blok PGP).
- Salinan HTML di MonoBehaviour (fitur "lihat kode sumber"): simpan string-nya ke file `.html`, `apply` dengan peta
  yang sama, lalu isi hasilnya sebagai `"baru"` di PETA `unity_string_mb.py`. Penanda bisa bergeser nomor kalau
  salinan itu tidak memuat elemen kosong milik skrip; cocokkan lewat teks tanpa penanda.
- Teruji di tingkat berkas: 175 + 157 dokumen HTML (round-trip identik; 1108 + 933 segmen diterjemahkan).

## D. String hardcode di DLL (Mono)
```
python3 -I $S/dll_string.py dump <Game>_Data/Managed/Assembly-CSharp.dll kerja/us.tsv
```
Cari teks yang tampil ke pemain: nama bahasa ("English"), notifikasi, fallback, nama ending, dan teks kredit. Lalu buat peta:
```json
{"LanguageDropdown": {"English": "Indonesia (ASindo)"},
 "PhoneManager": {"Nova mensagem": "Pesan baru"},
 "__donor__": ["[LanguageDropdown] Initialization failed: ...", "... string debug panjang lain ..."]}
```
```
python3 -I $S/dll_string.py patch <Game>_Data/Managed/Assembly-CSharp.dll kerja/peta_dll.json kerja/mod/<Game>_Data/Managed/Assembly-CSharp.dll
```
- Kunci peta = nama kelas (kolom 2 hasil dump, bagian sebelum `::`).
- Donor = string log/debug panjang yang tidak pernah tampil ke pemain. Jangan memakai teks UI.
- Literal yang dipakai beberapa kelas: tulis terjemahan yang sama di tiap kelas pemakainya. Kalau semua pemakai
  sepakat dan teks baru muat, literal ditimpa sekali di tempat; kalau tidak, satu donor dipakai bersama untuk teks
  baru yang sama (laporan: `di_tempat`, `donor`, `donor_dipakai_ulang`). Literal yang juga dipakai kelas lain tanpa
  diterjemahkan tetap utuh untuk kelas itu.
- Jangan mengubah string yang dipakai sebagai kunci/ID: nama file, path Resources, kode bahasa ("en"), nama PlayerPrefs, dan nama method/animasi.
- IL2CPP tidak didukung.

## E. Tekstur
Lihat `tekstur.md`. Ringkasnya:
```
python3 -I $S/tekstur.py list <Game>_Data --cari sign,poster,paper,note,label,doc,text,menu
python3 -I $S/tekstur.py dump <Game>_Data kerja/png --nama Sign1,Doc1
# edit dengan pustaka tekstur.py -> simpan PNG dengan NAMA YANG SAMA ke kerja/png_edit
python3 -I $S/tekstur.py build <Game>_Data kerja/png_edit kerja/mod/<Game>_Data
```
Tekstur di `.resS` ditulis langsung ke salinan `.resS` (file `.assets` tidak diubah). Tekstur inline (atau di bundle) memakai `--inline`.

## F. Font
- Indonesia memakai huruf Latin dasar, jadi font bawaan game biasanya cukup. Tetap jalankan `cek_karakter.py`.
- Hindari karakter khusus yang tidak ada di teks asli, seperti tanda kutip melengkung, em dash, atau elipsis tunggal (…), kecuali teks asli juga memakainya.
- Kalau game memakai atlas TextMeshPro statis dan butuh glyph baru, itu pekerjaan lanjutan (membuat ulang atlas). Hindari dengan memilih karakter yang sudah ada.

## G. Pemeriksaan setelah build
- Muat ulang file hasil dengan UnityPy: jumlah objek sama dan teks terbaca.
- `patch_rentang.py buat ASLI MOD /tmp/cek.zip`: daftar file yang berubah dan ukuran perubahannya harus masuk akal.
- Bahasa lain tetap utuh. Hanya slot bahasa Inggris yang berubah.
