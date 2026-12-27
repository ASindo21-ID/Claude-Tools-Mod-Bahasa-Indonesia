# Unreal Engine 4/5

Status per jalur (sampaikan ke pengguna dengan jujur):

| Jalur | Status |
|---|---|
| IoStore UE5: tabel teks di paket Zen, tekstur di dalam paket, `patch` container | **Teruji di game**, tetapi baru pada satu game: Drunken Goddess Reflux (UE 5.8, 22 Desember 2026) |
| `.locres` (dump/build) | Round-trip identik pada 49 file UE 5.8, belum teruji di game karena `.pak` belum bisa ditulis |
| `.pak` lama (v3-v9) dan paket UE4 | Belum diuji pada game asli |
| Container beberapa partisi (`_s1.ucas`) | Belum diuji |
| Diagnosa `.sig` (`unreal_sig.py info/cek`) + samakan tabel hash chunk (`tabel`) | Parser & round-trip teruji pada sampel; efek di game tergantung apakah signing ditegakkan |
| Edit in-place container **signed** (`patch --signed-eksperimen`) | Struktur & round-trip teruji; **belum diuji pada game signed asli** |

Versi UE5 lain bisa punya header paket yang sedikit berbeda. Kalau skrip menolak, jangan dipaksa: periksa strukturnya dulu.

Pasang dependensi tambahan sekali: `pip install -r scripts/requirements-unreal.txt`.
Paket `pyooz` (dekompresi Oodle) adalah paket pihak ketiga. Minta izin pengguna sebelum memasangnya.

## 1. Kenali dulu

```
python3 -I scripts/cek_game.py FOLDER_GAME
```
Perhatikan hal berikut:
- **Jenis penyimpanan**:
  - Ada `.utoc` + `.ucas`: **IoStore (UE5)**. Aset `.uasset` ada di container ini, sedangkan `.pak` hanya berisi `.locres`, font (`.ufont`), film, dan `.ini`.
  - Hanya ada `.pak`: semua ada di pak. Ini umum di UE4.
- **Enkripsi**: kalau indeks/container terenkripsi, **berhenti**. Alat ini tidak mendukung AES key, dan skill ini tidak membantu mencari key. Jelaskan ke pengguna.
- **Signed / `.sig`**: lihat bagian 1b. Jalankan `unreal_sig.py cek` untuk pohon keputusannya.
- **Kompresi Oodle**: butuh `pyooz`.
- **Versi game**: catat untuk BACA DULU. Mod IoStore hanya cocok untuk versi yang sama persis.

## 1b. Penandatanganan (`.sig`) dan container signed (makin umum di UE5)

Banyak game UE5, termasuk yang offline, kini menandatangani isinya. Dua bentuknya:
- **File `.sig` di samping `.pak`** (FPakSignatureFile): berisi tabel hash tiap chunk 64 KB dari pak, plus satu **tanda tangan master RSA** atas tabel itu.
- **Flag `signed` di dalam `.utoc`** (IoStore): berisi dua tanda tangan RSA (TocSignature, BlockSignature) plus tabel SHA1 per blok kompresi.

Yang penting dipahami (dan disampaikan ke pengguna dengan jujur):
- Tabel hash chunk/blok **bisa dihitung ulang** dari file tanpa kunci apa pun.
- Tanda tangan master **RSA** ditandatangani dengan **private key developer**. Verifikasi di game memakai **public key yang ditanam di exe**. Tanpa private key itu, **tidak ada** cara membuat tanda tangan yang valid.
- Karena itu, **kalau game benar-benar menegakkan signing, konten yang diubah pasti ditolak, dan itu tidak bisa dilewati** selain dengan menambal exe atau mengganti public key — keduanya **membobol proteksi** dan **dilarang** (lihat SKILL.md aturan 8). Skill ini **tidak** melakukannya, dan **tidak** mencari/menebak private key atau AES key.
- Namun, **banyak game offline hanya menghasilkan `.sig` saat cook tetapi tidak menolaknya di runtime**. Untuk game seperti ini, edit in-place tetap termuat.

Alur:
```
python3 -I scripts/unreal_sig.py cek  FOLDER_GAME          # pohon keputusan: ditegakkan atau tidak?
python3 -I scripts/unreal_sig.py info Game-Windows.pak.sig # rincian satu .sig + cek cocok/basi
```
**Cara memastikan apakah signing ditegakkan** (tidak bisa ditebak dari file saja): buat satu mod kecil, pasang, jalankan game sekali.
- **Termuat normal** → tidak ditegakkan. Lanjutkan edit in-place:
  - IoStore: `unreal_iostore.py patch ... --signed-eksperimen` (tabel SHA1 per-blok dihitung ulang; dua tanda tangan RSA dipertahankan apa adanya).
  - `.pak` dengan `.sig`: setelah file pak hasil dibuat, samakan tabel `.sig`-nya: `unreal_sig.py tabel LAMA.sig HASIL.pak BARU.sig --saya-paham-batasnya`.
- **Ditolak** (crash / pesan signature) → ditegakkan. Hentikan jalur ini. Opsi sah: minta dukungan bahasa resmi ke pembuat game, atau terjemahkan hanya bagian yang tidak ditandatangani.

Catatan soal `_P.pak` yang tidak dibaca: di UE5 banyak game memuat konten dari IoStore/`global.utoc` dan **mengabaikan pak patch lepasan**, atau mematikan mekanisme patch. Solusi lokalisasi yang andal adalah **mengedit langsung di container asli** (jalur di bagian 4), bukan menaruh `_P.pak`. Kalau game memang membaca container patch (`_P.utoc/_P.ucas`), itu bisa jadi alternatif, tetapi jalur in-place di bawah sudah cukup dan sudah teruji.

## 2. Cari di mana teksnya

Minta (atau ambil dari screenshot pengguna) beberapa kalimat Inggris yang terlihat di game: menu, dialog, tombol. Lalu cari:
```
python3 -I scripts/unreal_iostore.py cari Game-Windows.utoc "New Game"
python3 -I scripts/unreal_pak.py     cari Game-Windows.pak  "New Game"
```
Hasil pencarian menunjukkan jenis letak teks:

| Temuan | Arti | Alat |
|---|---|---|
| `.../Localization/Game/en/Game.locres` | Sistem lokalisasi standar UE | `unreal_locres.py` |
| `.../DT_*.uasset`, `DA_*.uasset`, `*Text*.uasset` | DataTable/DataAsset buatan game | bagian 4 |
| `WBP_*.uasset` (widget) | Teks langsung di widget Blueprint | bagian 4 (sering juga tercakup .locres) |
| tidak ketemu | Teks ada di tekstur, film, font bitmap, atau string terkompresi/terenkripsi | tekstur: bagian 5 |

Cari juga label pilihan bahasa, misalnya "English". Bisa ada di `Config/DefaultGame.ini` (di dalam .pak) atau di tabel teks game. Di Drunken Goddess, label bahasa adalah satu baris di tabel UI.

Kumpulkan SEMUA sumber teks sebelum menerjemahkan (lihat Langkah 2 di SKILL.md).

## 3. Jalur A: `.locres` (lokalisasi standar UE)

```
python3 -I scripts/unreal_pak.py ambil Game-Windows.pak kerja/pak --cari .locres
python3 -I scripts/unreal_locres.py dump kerja/pak/<Proyek>/Content/Localization/Game/en/Game.locres kerja/en.json
# isi kolom "teks" -> kerja/id.json
python3 -I scripts/unreal_locres.py build kerja/pak/.../en/Game.locres kerja/id.json kerja/mod/Game.locres
```
- Ganti locres **en** supaya terjemahan menggantikan English. Hash sumber dipertahankan, jadi game tetap menerima entri-entrinya.
- `build` menolak kalau ada `(ns, key)` yang hilang, atau tag `<...>`, `</>`, `{Arg}` yang berubah.
- Format `{0}`, `{Arg}|plural(...)`, dan `<RichText>...</>` harus tetap persis.

**Keterbatasan saat ini:** repo ini belum bisa **menulis/menyusun ulang `.pak`**. Locres hasil terjemahan harus dimasukkan kembali ke pak, dan untuk itu ada dua cara:
1. Pak tambahan `<Nama>_P.pak` berisi locres saja. Cara ini umum di UE4, tetapi di UE5 bisa butuh `.utoc/.ucas` pendamping, dan pak signed akan ditolak.
2. Menyusun ulang pak aslinya.

Kedua cara itu belum ada alatnya dan belum diuji. Katakan ini terus terang ke pengguna. Jangan menulis penulis `.pak` darurat lalu menyebutnya "berhasil" tanpa uji di game. Kalau pengguna setuju bereksperimen, tandai hasilnya sebagai "belum teruji" di BACA DULU.

## 4. Jalur B: tabel teks di paket (IoStore UE5)

```
python3 -I scripts/unreal_iostore.py list  Game-Windows.utoc --cari text,string,dialog,localiz
python3 -I scripts/unreal_iostore.py ambil Game-Windows.utoc kerja/asli --cari NamaTabel
```
Paket Zen (`.uasset` dari IoStore) terdiri dari:
- **Header** (ukuran di offset 4). Export map ada di offset yang tertulis di `0x20`. Tiap entri 72 byte, dengan CookedSerialOffset (u64) dan CookedSerialSize (u64) di depannya.
- **Body export** langsung setelah header. Properti cooked UE5 biasanya *unversioned*: tidak ada nama properti, hanya nilai berurutan.
- **Tag paket** `C1 83 2A 9E` di ujung.

FString: `int32 panjang`. Positif berarti ASCII + NUL. Negatif berarti UTF-16 (jumlah karakter termasuk NUL).

Langkah:
1. Lihat hexdump body dan temukan pola: array bahasa, baris, key, dan teks.
2. Tulis parser + builder. Contoh nyata ada di `templates/contoh_tabel_zen_unreal.py`.
3. **Uji round-trip:** build tanpa perubahan harus identik byte per byte dengan aslinya. Kalau belum identik, jangan lanjut.
4. Ganti kolom/teks bahasa Inggris dengan terjemahan. Perbarui CookedSerialSize, dan geser CookedSerialOffset export berikutnya kalau ada lebih dari satu export.
5. Taruh paket hasil di `kerja/ganti/<path sama persis dengan hasil list>`.
6. Patch container:
```
python3 -I scripts/unreal_iostore.py patch Game-Windows.utoc kerja/ganti kerja/mod
```
Skrip ini menambahkan data baru di ujung salinan `.ucas`, lalu memperbarui offset, tabel blok, dan hash BLAKE3 chunk. Hasilnya diverifikasi otomatis. Data lain tetap identik.
Kalau container **signed**, `patch` berhenti dan menyuruh cek dulu (bagian 1b). Untuk game yang sudah dipastikan tidak menegakkan signing, tambahkan `--signed-eksperimen`: tabel SHA1 per-blok dihitung ulang, dua tanda tangan RSA dipertahankan, dan ada peringatan bahwa hasil wajib diuji di game.

Hasilnya `.utoc` + `.ucas` utuh, yang ditimpa pemain bersamaan. Ukurannya sebesar `.ucas` asli. `buat_paket.py` tidak bisa memecah satu file, jadi kalau `.ucas` sendirian melebihi batas (400 MiB), kirim sebagai patch kecil dengan `patch_rentang.py` (lihat di bawah). Container dengan beberapa partisi (`_s1.ucas`, ...) secara teori didukung tetapi belum diuji: hanya partisi terakhir yang berubah, dan itu saja yang perlu dikirim bersama `.utoc`.

Untuk dibagikan ke pemain lain, buat patch kecil. `.ucas` hasil patch = `.ucas` asli + ekor tambahan, jadi `patch_rentang.py buat` hanya menyimpan ekornya. Di Drunken Goddess, patchnya cuma 1,1 MB, bukan 366 MB:
```
python3 -I scripts/patch_rentang.py buat FOLDER_GAME_ASLI FOLDER_MOD patch.zip
```

Jangan mengubah `global.utoc/.ucas`.

## 5. Tekstur

```
python3 -I scripts/unreal_tekstur.py list  Game-Windows.utoc --cari /ui/,button,title,logo,menu,sign
python3 -I scripts/unreal_tekstur.py ambil Game-Windows.utoc kerja/png --cari /ui/
# lihat PNG-nya (buat lembar kontak dengan pratinjau_grid.py), cari yang bertulisan Inggris
python3 -I scripts/unreal_tekstur.py ganti kerja/asli/<path>.uasset kerja/edit.png kerja/ganti/<path>.uasset
```
Lalu sertakan dalam `unreal_iostore.py patch` yang sama.
- Font asli game ada di pak sebagai `.ufont` (TTF/OTF, kadang diawali 4 byte). Ambil dengan `unreal_pak.py ambil ... --cari .ufont`, lalu buang 4 byte pertama kalau file tidak diawali `00 01 00 00` atau `OTTO`. Pakai font ini untuk menulis teks di tekstur supaya gayanya sama persis. Font tetap hanya dipakai lokal.
- Tekstur sering dipakai bersama untuk semua bahasa. Kalau tombol "NEW GAME" diubah, semua bahasa ikut berubah. Tulis ini di BACA DULU.
- Tekstur yang datanya di `.ubulk` atau chunk bulk belum didukung. Laporkan ke pengguna.
- Logo judul game dan tulisan bahasa karangan (fiksi) dibiarkan.
- Resep menghapus dan menulis teks: `references/tekstur.md`.

## 6. Verifikasi sebelum menyerahkan

- `unreal_iostore.py patch` harus berakhir dengan `VERIFIKASI OK`.
- Ambil ulang paket dari container hasil, lalu parse semua tabel. Jumlah baris harus sama, kolom bahasa lain tidak berubah, dan setiap key berisi terjemahan.
- Semua karakter terjemahan harus ada di teks asli game (`cek_karakter.py`). Kalau tidak, font game bisa menampilkan kotak.
- Ukuran `.ucas` hasil harus kelipatan 16 byte. Skrip sudah mengurusnya, karena pembaca UE membaca blok dengan ukuran dibulatkan ke 16.
- Minta pengguna mengetes di game. Cek: pilihan bahasa, teks yang terpotong atau keluar kotak, dan layar judul.

## 7. Pelajaran dari Drunken Goddess Reflux (UE 5.8)

- Pak v12 menyimpan nama di indeks direktori sebagai UTF-8 tanpa NUL. Kalau tidak ditangani, huruf terakhir nama file hilang.
- Teks ada di 17 DataAsset `DA_LocalizeTextData_*` dari plugin LocalizeSystem: 15 kolom bahasa per baris, tanpa `.locres` game. Kolom `en` diganti, dan baris label bahasa diisi `Indonesia (ASindo)` di semua kolom.
- Hash chunk di utoc v8 adalah BLAKE3 dipotong 20 byte. `patch` mendeteksi dan menghitung ulang otomatis.
- Blok baru disimpan tanpa kompresi (metode 0). Ini sah di IoStore dan tidak perlu encoder Oodle.
- Kalimat Indonesia biasanya 10–30% lebih panjang. Pendekkan teks UI dan minta screenshot dari pengguna.
