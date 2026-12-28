# Game Unity: letak teks & cara mengubahnya

Folder data Unity: `<Game>_Data/`. Isinya antara lain:
- `globalgamemanagers`, `level0..N` (scene), `sharedassets*.assets`, `resources.assets`
- `*.resS` / `*.resource`: data besar (tekstur, audio) milik file `.assets` di sampingnya
- `Managed/Assembly-CSharp.dll`: kode game (Mono). Kalau yang ada `GameAssembly.dll` + `il2cpp_data`, berarti IL2CPP.
- `StreamingAssets/aa/`: Addressables (bundle + `catalog.json`)
- `data.unity3d`: di sebagian game, semua `globalgamemanagers`, `level*`, `*.assets`, dan `*.resS` dikemas dalam satu file
  terkompresi ini, jadi file lepasnya tidak ada. Caranya di bagian B4.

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

## B4. Semua data dalam satu `data.unity3d`
Perintahnya sama. Yang menerima folder tetap diberi folder `<Game>_Data`; yang menerima file diberi `data.unity3d`-nya.
```
python3 -I $S/unity_string_mb.py scan  <Game>_Data kerja/mb.json
python3 -I $S/unity_string_mb.py apply <Game>_Data kerja/mb.json kerja/1/<Game>_Data          # hasil: data.unity3d
python3 -I $S/unity_teks.py list  <Game>_Data/data.unity3d                                    # kunci: "resources.assets:123"
python3 -I $S/unity_teks.py build kerja/1/<Game>_Data/data.unity3d kerja/peta.json kerja/2/<Game>_Data/data.unity3d
python3 -I $S/tekstur.py   build kerja/2/<Game>_Data kerja/png_edit kerja/mod/<Game>_Data
```
- **Jalankan berantai.** Semua langkah menulis file yang sama, jadi hasil satu langkah menjadi sumber langkah berikutnya
  (folder `1`, `2`, lalu `mod` di atas). Kalau tiap langkah mulai lagi dari file asli, yang tersisa cuma perubahan langkah
  terakhir. PETA untuk `apply` lebih baik digabung jadi satu. Alat memberi tanda [CEK] saat menimpa `data.unity3d` lama.
- `path_id` hanya unik di dalam satu bagian. Karena itu PETA memakai `"file": "level1"`, TextAsset memakai
  `resources.assets:123`, I2 memakai `--path-id resources.assets:123`, dan nama PNG diawali `data.unity3d%resources.assets__`.
- Bagian yang tidak diubah ditulis kembali byte demi byte, dan blok terkompresi yang isinya sama disalin dari file asli. Objek
  yang membesar ditaruh di ujung bagiannya, jadi objek lain tidak bergeser. Setiap hasil dimuat ulang dan dicocokkan.
- `*.resS` (gambar dan model) dibaca seperlunya saja. File 1 GB berisi 2,6 GB data selesai di bawah 30 detik per langkah dengan
  memori sekitar 650 MB.
- Untuk dibagikan, pakai `patch_rentang.py`. Hanya blok yang berubah yang disimpan: `data.unity3d` 1 GB dengan perubahan teks
  dan tiga gambar menjadi patch 0,8 MB. Jangan mengunggah `data.unity3d` utuh ke publik: isinya seluruh data game.
- `Managed/*.dll`, `StreamingAssets`, dan `*.resource` (suara) tetap file lepas dan digarap seperti biasa.
- Teruji di tingkat berkas dengan `data.unity3d` yang dirakit dari delapan set file lepas (Unity 2019.2 sampai 6000.0): objek
  hasilnya sama persis dengan hasil di file lepas. Belum dicoba di game yang memang memakai `data.unity3d`, jadi minta
  pengguna mencobanya dulu sebelum mod dibagikan.

## B5. Unity 6 (6000.x)
Di file game Unity 6 yang sudah diperiksa (6000.0.26f1), setiap objek ada di kelipatan 16 byte; di Unity 2019 sampai 2022
kelipatan 8. Penyimpan bawaan UnityPy selalu memakai 8, jadi letak semua objek ikut bergeser. Skrip di sini menjaga letak
aslinya: objek yang membesar ditaruh di ujung file (rata 16), yang lain tidak dipindah. Cara yang sama dipakai mod Volcano
Princess dan jalan di game. Kalau menulis skrip sendiri, simpan lewat `unity_util.save()`, jangan `env.file.save()`.

## C0. Label antarmuka: daftar, cek muat, dan atur ukuran (`teks_ui.py`)
Membaca komponen UI Text, TextMeshPro, dan TextMesh langsung (tanpa typetree), termasuk kotak dan font-nya.
```
python3 -I $S/teks_ui.py daftar <Game>_Data kerja/label.json
#   isi "baru" untuk label yang perlu, lalu:
python3 -I $S/unity_string_mb.py apply <Game>_Data kerja/label.json kerja/mod/<Game>_Data
python3 -I $S/teks_ui.py cek <Game>_Data --mod kerja/mod/<Game>_Data --teks kerja/en.json --out kerja/laporan.json
python3 -I $S/teks_ui.py uji <Game>_Data "Shop/.*/price$" "Harga: 9.999.999 emas"
python3 -I $S/teks_ui.py atur kerja/mod/<Game>_Data kerja/laporan.json kerja/atur/<Game>_Data --asli <Game>_Data --pakai-saran
#   salin hasil di kerja/atur ke folder mod, lalu jalankan cek sekali lagi
```
- `DATA` boleh folder `<Game>_Data`, folder yang isinya cuma `data.unity3d`, satu file, atau bundle. Folder yang salah ditolak,
  tidak dilaporkan sebagai "0 temuan".
- `daftar`: kolom `kunci` terisi = label diatur sistem lokalisasi (cek di tabelnya). Kolom itu kosong = periksa satu per
  satu. Sebagian adalah contoh yang ditimpa kode (nama tokoh, angka, "New Text"), sisanya tampil apa adanya di game.
  Untuk memastikan, cari siapa yang menunjuk komponen itu, atau tanyakan ke pengguna dengan menyebut letak labelnya.
- `cek`: hanya melaporkan masalah yang TIDAK ada di teks aslinya. `--teks` menerima hasil `unity_lokalisasi.py dump`,
  PETA `{"kunci atau teks asli": "terjemahan"}`, dan hasil `daftar`/`scan` yang sudah diisi. Untuk I2, beri PETA term dan
  hasil `unity_i2.py dump` sekaligus.
- Jenis temuan: TERPOTONG (baris hilang), MENIMPA (menabrak teks lain), KELUAR LATAR (lewat dari gambar tombol/panel),
  KELUAR KOTAK, KATA TERPENGGAL, JADI KECIL (Auto Size mengecil di bawah 60%).
- Urutan memperbaiki: (1) persingkat terjemahan, (2) kecilkan sedikit (`ukuran`, atau `auto: [min, maks]`),
  (3) lebarkan kotak (`lebar`; sisi perataannya tetap di tempat). Label yang berjajar dibuat seukuran.
- `atur` dijalankan paling akhir, dengan folder mod sebagai sumber. `--asli` dipakai untuk file yang belum ada di folder mod
  (labelnya diisi tabel bahasa, jadi level-nya belum pernah diubah). Byte diganti di tempat, ukuran file tetap.
- Best Fit milik UI Text hanya membatasi lebar kalau teksnya membungkus. Label Best Fit yang "boleh luber" tetap besar dan
  keluar dari tombolnya; pakai `auto` supaya ikut membungkus.
- Kalau game mengatur ukuran label dari tabel bahasanya, ukuran di komponen tidak berpengaruh. Ubah di tabel itu.
- Lebar huruf diambil dari font game. Kalau font-nya tidak terbaca, lebarnya diperkirakan dan temuannya ditandai
  `[lebar huruf perkiraan]`.
- Batasnya: posisi dari kode, animasi, dan LayoutGroup tidak ditiru, dan bagian transparan gambar tidak dilihat. Hasil
  "0 temuan" bukan jaminan; tetap minta pengguna mengirim screenshot kalau ada yang masih ketimpa.
- Komponen yang susunannya belum dikenal tidak dilewatkan diam-diam: `daftar` dan `cek` menyebut jumlah dan filenya.
- UI Text dengan ukuran 0 memakai ukuran bawaan font-nya; alat sudah memperhitungkannya.
- Kelas buatan game yang mewarisi Text/TextMeshProUGUI (contoh nyata: `TMP_EmojiTextUGUI`) ikut didaftar, asalkan
  penunjuk font-nya terbukti benar.
- `--pakai-saran` melewati saran yang dihitung dari lebar huruf perkiraan. Isi sendiri `ukuran`-nya kalau memang perlu.
- Teruji di tingkat berkas pada 13 set file game (Unity 2019.2 sampai 6000.0), lalu pada tiga game Unity 2017-2018 dan
  bundle Unity 2022.3 (termasuk bundle scene yang berisi dua bagian). Font TextMeshPro 1.x belum bisa dibaca, jadi lebar
  hurufnya masih perkiraan. Bundle Addressables belum teruji di game.

## C. Teks statis di scene / prefab (MonoBehaviour)
Contohnya teks TextMeshPro yang ditulis langsung di scene, seperti papan tanda 3D atau label yang tidak lewat sistem lokalisasi.
Untuk label, `teks_ui.py daftar` (C0) lebih lengkap dan tanpa noise. `scan` di bawah ini memindai SEMUA string, jadi dipakai
untuk teks di komponen data (dialog, dokumen, daftar barang), dan sebagai pelengkap kalau `daftar` melaporkan ada komponen
yang tidak terbaca.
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
  di depannya; di Unity yang lebih baru nama tipe itu tidak disimpan), jadi offset-nya lebih kecil daripada UI Text di file
  yang sama. `"overflow": true` juga berlaku: alat mematikan `m_enableWordWrapping` dan mode potongnya. Letaknya dicari dari
  blok `m_fontSize`, `m_fontSizeBase`, dan bobot font, lalu dihitung dari `m_fontSize`: +60 byte di TMP 1.x, +56 di TMP 2.0
  (Unity 2019.2-2019.3), +64 di TMP 2.1 ke atas (Unity 2020.3, 2022.3). Kalau polanya tidak cocok, alat menolak.
  Teruji di tingkat berkas di Unity 2018.2 (v1.3.0) dan 2019.2 sampai 2022.3 (v1.3.1).
- **Game tanpa pilihan bahasa:** kalau `scan` tidak menemukan teks menu sama sekali, menunya berupa tekstur (lihat E)
  atau TextMesh. Periksa keduanya sebelum melapor "tidak ada teks".
- Versi lama skrip ini (sebelum v1.3.0) melewatkan SEMUA `m_Text` UI Text karena salah perataan 4 byte. Kalau dulu
  hasil `scan` terasa terlalu sedikit, pindai ulang. Sebelum v1.3.1, label satu aksara (Mandarin/Jepang/Korea) serta
  "OK"/"No" juga terlewat. Mod yang dulu dibuat dengan versi itu sebaiknya diperiksa ulang dengan `teks_ui.py daftar`: satu
  mod ternyata masih menyisakan tiga label berbahasa Inggris.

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
- Setelah `patch`, periksa hasilnya: `python3 -I $S/cek_dll.py cek ASLI.dll HASIL.dll`. Teks yang kehilangan `{0}`, tag, atau
  spasi ujung, dan string yang mirip nama kunci, ditandai [CEK]. `dll_string.py` hanya mengganti teks, jadi harapannya
  "0 kodenya berubah".
- Mengubah instruksi (bukan teks) adalah pilihan terakhir. Kalau terpaksa, `cek_dll.py` wajib tidak melaporkan BAHAYA:
  Mono menolak method yang butuh stack lebih dari MaxStack, dan layar pemanggilnya berhenti di isi contohnya.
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
- `teks_ui.py cek` (C0) untuk teks yang terpotong/ketimpa, dan `cek_dll.py cek` (D) kalau DLL diubah.
- Bahasa lain tetap utuh. Hanya slot bahasa Inggris yang berubah.
