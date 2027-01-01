# Mengganti tulisan di tekstur

## Alur
1. **Cari kandidat**: `tekstur.py list DATA --cari sign,poster,paper,note,label,doc,text,menu,logo,board,letter,map`. Cari juga nama yang tidak jelas (angka, kode) dengan melihat thumbnail-nya.
2. **Dump & lihat**: `tekstur.py dump DATA kerja/png --nama A,B,C`, lalu buka gambarnya. Tentukan apakah teksnya bisa dibaca di dalam game. Kalau tidak bisa dibaca (noise, terlalu kecil), lewati dan laporkan.
3. **Tentukan koordinat**: `pratinjau_grid.py /tmp/g.jpg kerja/png/X.png:x0,y0,x1,y1`. Label grid menunjukkan koordinat asli tekstur.
4. **Edit dengan skrip job** (satu fungsi per tekstur, lihat `templates/contoh_edit_tekstur.py`). Selalu mulai dari PNG asli supaya job bisa diulang.
5. **Pratinjau sebelum/sesudah** dengan `pratinjau_grid.py /tmp/cek.jpg asli.png edit.png`, lalu LIHAT gambarnya. Ulangi sampai bersih.
6. **Build**: `tekstur.py build DATA kerja/png_edit kerja/mod/<Game>_Data`. PSNR < 28 berarti curiga, cek ulang.

## Pustaka (import tekstur as T)
```python
import sys; sys.path.insert(0, 'scripts'); import tekstur as T
T.set_font('anton', '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf')  # contoh font OFL
A = T.load('kerja/png/sharedassets14.assets__55__Sign1.png')
...
T.save(A, 'kerja/png_edit/sharedassets14.assets__55__Sign1.png')   # nama file HARUS sama
```

## Cara cepat untuk banyak gambar: resep JSON
Untuk belasan gambar atau lebih, tulis semua penggantian di satu file dan jalankan sekali. Masukannya PNG biasa, jadi bisa dipakai
untuk Unity, Unreal, Marmalade, dan Stingray.
```
python3 -I scripts/gambar_ulang.py contoh > resep.json
python3 -I scripts/gambar_ulang.py terapkan resep.json kerja/png kerja/png_edit
```
- `putar`: atlas iklan sering menyimpan poster miring 90 derajat. Tulis `"putar": 90` lalu pakai koordinat gambar yang sudah tegak.
- `hapus` cara `halus` (default) hanya menghapus piksel sewarna huruf, jadi foto dan ilustrasi di belakangnya tetap utuh. Kalau huruf
  berdekatan dengan gambar, batasi dengan `poligon`. Untuk latar bergaris tegak atau gradasi mendatar pakai cara `kolom`.
- `tinggi` = tinggi huruf kapital di gambar asli. Huruf mengecil sendiri kalau tidak muat, dan alat memberi tanda [CEK] kalau
  mengecilnya banyak: ringkas kalimatnya.
- `putar` di langkah `tulis` untuk teks miring, `busur` untuk teks melingkar, `bayang` untuk bayangan, `pelat` untuk bingkai tebal di
  sekeliling huruf (sekaligus menutup huruf lama pada judul bergaya kartun).
- `kanal: "alfa"` untuk decal yang hurufnya disimpan di alfa.
- Setelah selesai, LIHAT semua hasilnya. Ulangi dari PNG asli dengan resep yang diperbaiki.

## Resep

### 1. Rambu warna datar (KEEP OUT, DANGER)
```python
YEL, RED = (252, 219, 13), (225, 28, 38)          # ambil dari piksel gambar
T.swap2(A, (20, 515, 386, 645), RED, YEL, 'DILARANG\nMASUK', 'anton', mode='flip')
```
- `mode='flip'` kalau teks asli terlihat terbalik vertikal di PNG, `'rot90'` kalau berjalan dari bawah ke atas.
- Kotak boleh lebar, karena komponen yang menyentuh tepi kotak (bingkai) tidak ikut dihapus.
- Kalau huruf menempel bingkai sehingga ikut terbuang, isi area teks dengan warna latar (`A[y0:y1, x0:x1, :3] = warna`), lalu `T.text_fit(...)`.
- Kalau ada bayangan samar huruf lama di latar putih, isi area dengan median warna di sekitarnya (bukan warna konstan yang ditebak).

### 2. Tulisan di permukaan bertekstur (kayu, kertas, logam)
```python
col = T.col_of(A, box, dark=False)      # warna tinta DULU (dark=True untuk tinta gelap)
T.erase(A, box, tol=55, grow=2)         # piksel yang jauh dari warna latar diisi dari sekitarnya
T.text_fit(A, box_dalam, 'BIR DINGIN. LAMPU HANGAT.', col, 'anton', stretch=1.15, alpha=0.95)
```
- `keycol=` dipakai kalau warna latar bukan mayoritas di kotak (misalnya huruf kuning besar di pita gelap).
- `only=lambda sub: sub.mean(-1) < ...` membatasi yang dihapus (misalnya hanya piksel gelap, atau hanya piksel merah).

### 3. Papan transparan (teks putih + alpha)
```python
A[..., 3] = 0; A[..., :3] = 255
T.text_alpha(A, (4, y0, W - 4, y1), 'AREA BERKEMAH', 'arch', 200)
```
Samakan tinggi huruf dengan aslinya: ukur bbox alpha > 128 di gambar asli.

### 4. Dokumen kertas (memo resmi, voucher)
- Ukur baris teks asli (proyeksi horizontal piksel gelap) untuk mendapatkan posisi `ink_top` setiap baris.
- Hapus semua tinta: `mk = T.dark_mask(A) & ~T.red_mask(A)` di area teks, KECUALI cap merah, tanda tangan, dan blok sensor hitam. Lalu `T.fill_mask(A, mk_dilasi)`.
- Tulis ulang: `T.line` (satu baris), `T.para` (paragraf dengan wrap), `T.hline` (garis bawah). Gunakan font yang mirip: serif atau sans humanis.
- Cap merah: `T.stamp(A, kotak_cap, 'RAHASIA', font_tebal)`.
- Kalau terjemahan lebih panjang, ringkas kalimatnya (tetap setia makna). Jangan mengecilkan huruf sampai tidak terbaca.

### 5. Surat tulisan tangan
- Hapus per baris: `T.erase(A, (60, c-44, 1010, c+44), tol=40, keycol=median_baris, grow=3, only=lambda s: s.mean(-1) < median-25)`.
- Tulis dengan font tulisan tangan (font game sendiri bila ada, atau font OFL seperti Caveat), rata kiri, ukuran seragam. Kecilkan hanya baris yang terlalu panjang.

### 6. Pita berulang / tekstur tiling
- Teks diulang dengan jarak periodik (misalnya 512/3 px). Pertahankan jumlah dan posisi pusat setiap ulangan supaya sambungannya mulus.

### 7. Layar LCD bertitik
- `T.tilefill(A, kotak, kotak_pola_bersih)` mengisi ulang pola titik, lalu tulis teks dengan warna segmen.

### 8. Koran & majalah
- Periksa dulu di resolusi asli (perbesar 4x dengan NEAREST). Kalau isi artikel hanya bintik/garis tanpa huruf, isi artikel dibiarkan. Judul yang terbaca tetap diterjemahkan.
- **Judul utama & subjudul**: `col_of` (dark=True) → `erase` per baris judul → `text_fit` dengan font serif tebal (koran) atau sans tebal (tabloid/majalah). Kalau kalimatnya lebih panjang, ringkas judulnya. Judul koran memang singkat.
- **Isi artikel yang terbaca**: perlakukan seperti dokumen (resep 4). Hapus per kolom (`dark_mask` di dalam kotak kolom), lalu `para()` dengan lebar kolom, font serif kecil, dan jarak baris sama dengan aslinya. Pertahankan foto, garis pemisah kolom, dan nomor halaman.
- **Keterangan foto, tanggal, harga**: terjemahkan, dengan format tanggal/angka Indonesia.
- **Nama surat kabar (masthead)** = nama diri, jadi dibiarkan. Ganti hanya kalau pengguna minta (misalnya dibuatkan nama koran berbahasa Indonesia), dan jelaskan bahwa itu mengganti nama, bukan menerjemahkan.
- Tekstur koran sering berupa atlas (beberapa halaman/potongan dalam satu gambar). Kerjakan per potongan, dan cek orientasinya (sering diputar 90°).

### 9. Peta pendamping (relief, kilap, cahaya)
Tekstur dunia 3D jarang berdiri sendiri. Untuk `X_alb` biasanya ada `X_norm` (relief), `X_metsmo` (kilap), `X_emi` (cahaya).
Kalau hanya `X_alb` yang diganti, huruf lama masih membayang saat terkena cahaya.
- `dump` semua peta dengan awalan nama yang sama, lalu lihat apakah bentuk huruf lama terlihat di sana (tulisan tangan pun
  sering tercetak di peta kilap). Relief DXT5 menyimpan data di kanal alfa dan hijau, jadi periksa kanal itu, bukan warnanya.
- Pakai masker tinta yang sama dengan `X_alb`, lebarkan beberapa piksel, lalu ratakan di semua kanal (termasuk alfa).
- Relief huruf yang rapi: setelah topeng (mask) hurufnya diganti, hitung ulang normal map dengan
  `gambar_ulang.py relief TOPENG_ASLI TOPENG_BARU NORMAL_ASLI NORMAL_BARU`. Arah dan kekuatannya dipelajari dari pasangan aslinya.
- Tanda menyala (`_emi`, misalnya EXIT) harus digambar ulang dengan posisi dan ukuran yang persis sama di `_alb` dan `_emi`.

## Kesalahan umum
- Mengambil warna setelah menghapus (warnanya jadi warna latar).
- Kotak hapus terlalu sempit sehingga ekor huruf (g, y, p) atau tanda baca tersisa. Cek pratinjau di bawah baris.
- Lupa orientasi (`flip`/`rot90`).
- Mengedit PNG hasil edit sebelumnya berulang kali. Selalu mulai dari PNG asli di job.
- Format crunched/ETC/ASTC tidak didukung oleh `build`. Laporkan ke pengguna.
- Nama PNG diubah, padahal `build` membaca file/path_id dari nama `<file>__<path_id>__<nama>.png`.
- Game yang datanya dikemas dalam `data.unity3d`: hasil `build` adalah satu `data.unity3d`. Pakai file yang teksnya sudah diganti
  sebagai sumber, bukan file asli (lihat B4 di `unity.md`).
