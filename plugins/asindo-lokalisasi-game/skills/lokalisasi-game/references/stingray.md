# Stingray / Bitsquid (Autodesk Stingray)

Status: dicoba pada satu game (Helldivers 2, build Desember 2026). **Teks teruji tampil di dalam game**; kamus XAML dan tekstur baru
terverifikasi di tingkat berkas. Sampaikan ini ke pengguna sebelum mulai.

Alat: `stingray_teks.py` (teks), `stingray_tekstur.py` (gambar), `stingray_util.py` (pustaka), dan `zip_pecah.py` untuk mengambil
sebagian isi arsip besar.

## 0. Sebelum mulai: game online dan anti-cheat
Game Stingray yang ramai dimainkan biasanya online. `cek_game.py` memberi tahu kalau ada Easy Anti-Cheat, BattlEye, atau GameGuard.
- Jelaskan ke pengguna sejak awal: mod terjemahan bisa ditolak game atau berisiko pada akun, dan tidak ada jaminan.
- Cari kabar terbaru soal kebijakan mod game itu (kalau alat pencarian tersedia), lalu tulis apa adanya di BACA DULU.
- **Jangan** membuat, mencari, atau menyarankan cara melewati anti-cheat atau pemeriksaan tanda tangan. Kalau game menolak, mod dihapus.
- Jangan pernah mengubah `.exe`/`.dll`. Alat di sini hanya menambah file patch data.
- Teks yang dikirim dari server (berita, perintah harian) tidak ada di file game, jadi tidak bisa diterjemahkan.

## 1. Bentuk data
| Bentuk | Ciri |
|---|---|
| Slim | `data/bundles.nxa` (indeks) + `bundles.00.nxa`, `bundles.01.nxa`, ... (potongan DSAR, LZ4) |
| Biasa | file bernama 16 digit heksa di `data/`, ditambah `.stream` dan `.gpu_resources` |

Alat mengenali keduanya sendiri. Berikan folder game atau folder `data`.

Yang dibutuhkan hanya folder `data` (tanpa subfolder `data/game` dan `bin`). Untuk arsip besar yang dipecah, ambil bagian itu saja:
```
python3 -I scripts/zip_pecah.py list    GAME.zip | head -40
python3 -I scripts/zip_pecah.py ekstrak GAME.zip kerja/asli --cocok "/data/[^/]*$"
```

## 2. Cara kerja mod: file patch
Game memuat `<nama paket>.patch_0`, `.patch_1`, dan seterusnya di atas data asli. Isi yang ID-nya sama menggantikan yang asli.
- Tidak ada file asli yang ditimpa. Cara hapusnya: hapus file patch-nya. **"Verify integrity" di Steam tidak menghapusnya.**
- Satu mod = **3 file**: `.patch_N`, `.patch_N.gpu_resources`, `.patch_N.stream`. Yang berukuran 0 byte tetap dikirim.
- Nomor harus berurutan dari 0 tanpa lompat. Kalau pemain sudah punya mod lain, ketiga file diganti ke nomor berikutnya yang kosong.
- Nama paketnya memakai paket yang pasti dimuat sejak awal. Di Helldivers 2 itu `9ba626afa44a3aa3` (paket teks). Isi patch boleh
  apa saja, termasuk tekstur dari paket lain.

## 3. Teks
```
python3 -I scripts/stingray_teks.py info  GAME                         # bahasa apa saja, berapa string
python3 -I scripts/stingray_teks.py cari  GAME "ENGLISH"               # cari ID label nama bahasa
python3 -I scripts/stingray_teks.py dump  GAME kerja.json --bahasa 0x3f97b57 --kamus us
python3 -I scripts/stingray_teks.py build GAME kerja.json keluar/data --label ID="INDONESIA (ASINDO)"
python3 -I scripts/stingray_teks.py cek   GAME keluar/data/<paket>.patch_0
```
- Teks disimpan per "bank" dan per bahasa. Ganti **English (US)** saja. English (UK) biarkan asli, supaya pemain bisa kembali ke
  bahasa Inggris tanpa menghapus mod.
- Label nama bahasa ada satu salinan di tiap bahasa. `--label` mengubahnya di bahasa yang diganti; `--label-juga 0xHASH` untuk
  bahasa lain. Di bahasa yang tidak diubah, pilihannya tetap tertulis "ENGLISH (US)": jelaskan di BACA DULU.
- Kadang ada versi **gambar** dari label bahasa dan tombol (misalnya layar pertama). Cari lewat OCR tekstur.
- **Cap waktu subtitle** (`{0.00->3.15}`) tampil sebagai tanda `¦` di file kerja. Jumlahnya harus sama, letaknya boleh digeser ke
  jeda yang wajar di kalimat Indonesia. Waktu aslinya dipasang kembali saat `build`.
- **Ada dua sumber teks.** Selain bank, antarmuka NoesisGUI punya kamus XAML sendiri per bahasa (`<sys:String x:Key="nui_...">`).
  Isinya sering kembar dengan bank, tetapi layar tertentu hanya membaca kamus itu. Di Helldivers 2, "ACTIVE CAMPAIGN" dan
  "DISPATCHES" sempat tetap Inggris karena kamus ini terlewat, padahal terjemahannya sudah ada di bank. Lihat daftarnya dengan
  `info`, lalu pakai `--kamus us` (atau ID-nya) saat `dump` dan `build`. `build` memberi tanda [CEK] kalau kamusnya belum disertakan.
- Teks yang ditulis langsung di layout XAML (`Text="..."`) hampir selalu contoh dari pembuat layout yang ditimpa kode. Biarkan,
  kecuali pemain melaporkannya tampil di game.
- Teks yang juga muncul dalam versi HURUF BESAR cukup diterjemahkan sekali.
- Bank gerak bibir (isinya kode fonem, bukan kalimat) dilewati dengan `--lewati ID_BANK`.
- `build` menolak kalau tag, `#NAMA`, `%s`, atau jumlah baris tidak cocok. Perbaiki terjemahannya, jangan dipaksa.

Untuk belasan ribu string: buat glosarium dulu, bagi per kelompok (nama, misi, antarmuka, perlengkapan, subtitle), simpan tiap
bagian ke file terpisah, dan periksa bersama-sama di akhir.

## 4. Gambar
```
python3 -I scripts/stingray_tekstur.py ambil  GAME kerja/kecil --maks 512        # survei cepat
python3 -I scripts/stingray_tekstur.py ambil  GAME kerja/png --id ID,ID,...      # ukuran penuh untuk diedit
python3 -I scripts/gambar_ulang.py     terapkan resep.json kerja/png kerja/png_baru
python3 -I scripts/stingray_tekstur.py pasang GAME kerja/png_baru keluar/data --gabung kerja/teks/<paket>.patch_0
```
- Tekstur tidak punya nama, hanya ID. Dengan belasan ribu tekstur, cara mencarinya: ambil versi kecil, jalankan OCR ke semuanya
  (juga ke kanal alfa), lalu lihat lembar kontak dari yang berisi kata.
- Tulis patch teks ke folder sementara dulu, lalu `pasang --gabung` ke folder keluaran, supaya hasilnya satu patch.
- Format yang didukung: BC1, BC3, BC4, BC5, BC7, RGBA8, BGRA8, R8. Jumlah mip dan header asli dipertahankan.
- Satu label di kapal bisa punya tiga gambar: warna, topeng (BC4), dan normal map. Ketiganya diganti dengan letak huruf yang sama;
  normal map dihitung ulang dengan `gambar_ulang.py relief`.
- Huruf yang ternyata model 3D (terlihat sebagai potongan huruf terpisah di atlas) tidak bisa diubah lewat tekstur. Laporkan.

## 5. Verifikasi dan paket
- `pasang` dan `cek` harus berakhir `VERIFIKASI OK`. Buka ulang semua tekstur dari patch hasil dan lihat lembar kontaknya.
- Isi ZIP: folder `data` berisi 3 file patch, ditambah BACA DULU.txt.
- Isi wajib BACA DULU: risiko anti-cheat dan akun, cara ganti nomor kalau ada mod lain, cara hapus (hapus file patch), teks server
  yang tetap Inggris, dan **mod harus dibuat ulang setiap game di-update** (teks baru akan hilang kalau patch lama dibiarkan).

## Rujukan format
Susunan paket dan patch dicocokkan dengan proyek komunitas `hd2-audio-modder` (lisensi MIT). Kode di repo ini ditulis sendiri.
