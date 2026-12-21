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

## C. Teks statis di scene / prefab (MonoBehaviour)
Contohnya teks TextMeshPro yang ditulis langsung di scene, seperti papan tanda 3D atau label yang tidak lewat sistem lokalisasi.
```
python3 -I $S/unity_string_mb.py scan <Game>_Data kerja/mb.json
# isi "baru" HANYA untuk entri yang memang tampil ke pemain
python3 -I $S/unity_string_mb.py apply <Game>_Data kerja/mb.json kerja/mod/<Game>_Data
```
- Banyak string di scene adalah placeholder yang ditimpa sistem lokalisasi saat game berjalan. Cocokkan dengan tabel: kalau sama dengan isi tabel, tidak perlu diubah.
- Panjang sama berarti patch byte langsung (paling aman). Panjang beda: objek diserialisasi ulang dengan padding yang disesuaikan.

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
