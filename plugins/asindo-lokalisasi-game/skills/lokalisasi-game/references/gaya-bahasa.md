# Gaya Bahasa ASindo

Prinsip utama:

> Gunakan bahasa yang santai namun tidak kasar. Jangan terlalu kaku/baku, tapi jangan gaul (gw/lu).
> Pahami konteksnya: kalau perlu formal, gunakan bahasa formal. Kalau ada bahasa kasar, terjemahkan
> sebaik dan sehalus mungkin.

## Kata ganti & sapaan

| Situasi | Pilihan |
|---|---|
| Narasi / monolog tokoh utama | `aku` |
| Teman dekat, keluarga, sebaya | `aku` / `kamu` (chat boleh sedikit lebih santai: "nggak", "makasih") |
| Orang asing, pelayan toko, petugas | tokoh utama pakai `saya`; lawan bicara pakai `kamu` / `Anda` sesuai karakternya |
| Orang yang lebih tua / berwenang | `Pak` / `Bu` (`Bapak` hanya di kalimat formal); orang tua ke anak muda: "Nak" |
| Dokumen resmi, surat dinas, UI sistem | formal: `Anda`, kalimat baku, tanpa singkatan |
| Menu & tombol | kata kerja singkat: "Lanjut", "Keluar", "Terapkan", "Kembali ke menu" |

Konsisten per tokoh. Kalau sebuah tokoh memakai `saya` ke tokoh lain, pertahankan sepanjang game, kecuali hubungan mereka memang berubah dalam cerita.

## Larangan
- `gw`, `lu`, `elo`, `anjir`, `bro` (kecuali nama panggilan resmi), dan singkatan chat berlebihan ("yg", "gmn", "bgt").
- Umpatan kasar ditulis apa adanya. Haluskan: "sialan", "brengsek" (seperlunya), "ya ampun", "astaga", "keterlaluan". Makna dan emosinya tetap terasa.
- Terjemahan kata per kata yang kaku. Pahami maksudnya, lalu tulis seperti orang Indonesia bicara.

## Yang TIDAK diterjemahkan
- Nama orang, nama tempat yang merupakan nama diri (Pinebark, Road Bar), merek, dan nama perangkat lunak/sistem di dalam cerita.
- Gelar Jepang (`-san`, `-kun`) boleh dipertahankan bila game memang bernuansa Jepang. Kalau tidak, pakai "Pak/Bu/Kak".
- Judul lagu (komentar di sekitarnya tetap diterjemahkan).
- Isi tag/placeholder: `<color=#A10008>`, `{0}`, `%d`, `[E]`, `\n`.

Yang **diterjemahkan**: nama tempat yang deskriptif ("Ranger Station" menjadi "Pos Jagawana", "Camping Area" menjadi "Area Berkemah", "Trail" menjadi "Jalur"), nama bab, nama ending, dan nama item umum.

## Angka, satuan, tanggal
- Pemisah ribuan memakai titik, desimal memakai koma: `18.500,00`, `3.800 yen`.
- Tanggal: `13 April 2016`, `6 Maret`. Hari: `Sen, Sel, Rab, Kam, Jum, Sab, Min` (bila perlu singkat).
- Mata uang dibiarkan sesuai setting cerita (`$`, `yen`). Jangan dikonversi.
- Satuan: `km`, `cm`, `kg`. Jam: `10.00` atau `10:00` (ikuti tampilan asli bila jam digital).

## Kontrol & tombol
`[E] Keluar mobil`, `Tahan [Klik Kanan] untuk melempar kail`, `[Spasi] Berdiri`. Nama tombol fisik: `Spasi`, `Klik Kiri`, `Klik Kanan`, `Shift`, `Tab`, `Esc`.

## Glosarium contoh (perluas per game)
| Inggris | Indonesia |
|---|---|
| Settings / Options | Pengaturan |
| Apply / Reset to default | Terapkan / Kembalikan ke awal |
| Brightness / Sensitivity | Kecerahan / Sensitivitas |
| Fullscreen / Windowed / Borderless | Layar penuh / Jendela / Jendela tanpa bingkai |
| Save & Quit / Quit without saving | Simpan dan keluar / Keluar tanpa menyimpan |
| Chapter / New Game / Continue | Bab / Mulai Baru / Lanjutkan |
| Credits / Special thanks | Kredit / Terima kasih khusus |
| Press any key | Tekan tombol apa saja |
| Ranger / Ranger station | Jagawana / Pos jagawana |
| Keep out / Danger / Warning / Caution | Dilarang masuk / Bahaya / Peringatan / Awas |
| Restricted / Confidential | Terbatas / Rahasia |

## Pemeriksaan akhir terjemahan
1. Jumlah entri sama dan urutannya sama.
2. Semua tag/placeholder utuh (skrip build memberi peringatan bila beda).
3. Baca ulang dialog berurutan dalam konteks: apakah nadanya konsisten, sapaan benar, dan tidak ada yang tertukar urutannya?
4. Teks UI tidak jauh lebih panjang dari aslinya (maksimal ~130%, kecuali kotaknya memang lebar).
5. `cek_karakter.py`: tidak ada karakter baru yang tidak dimiliki font.
