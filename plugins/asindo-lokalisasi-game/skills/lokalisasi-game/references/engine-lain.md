# Engine selain Unity

Skrip di repo ini dibuat untuk Unity (Mono), Unreal Engine 5 (UE4 masih eksperimental, lihat `unreal.md`), Marmalade SDK (lihat `marmalade.md`), dan Stingray/Bitsquid (lihat `stingray.md`). Untuk engine lain, gunakan panduan berikut. Kalau alat yang diperlukan tidak tersedia, katakan terus terang ke pengguna. Jangan memaksa dan jangan mengunduh alat dari sumber yang tidak jelas.

| Engine | Ciri | Letak teks | Catatan |
|---|---|---|---|
| Ren'Py | `game/*.rpy`, `*.rpa`, `*.rpyc` | dialog di `.rpy` | Ren'Py punya sistem terjemahan bawaan (`game/tl/<bahasa>/`). Arsip `.rpa` bisa dibaca dengan pustaka Python. Jangan menjalankan game atau skrip Ren'Py-nya. |
| RPG Maker MV/MZ | `www/data/*.json` atau `data/*.json`, `js/rpg_core.js` | JSON (Map*.json, CommonEvents, System, Items, ...) | Bisa diedit langsung dengan Python (json). Kode event 401/405 = baris teks. Plugin JS bisa berisi teks juga. |
| RPG Maker VX/Ace/XP | `Game.rgss3a` / `.rgss2a` / `.rgssad` | Ruby Marshal di arsip RGSS | Butuh dekripsi arsip + Marshal. Alat ini belum tersedia di repo. |
| Godot | `.pck` | `.csv` / `.translation` / `.tres` | Format PCK terdokumentasi. Butuh ekstraksi dan pengemasan ulang PCK. |
| Marmalade SDK | `<Game>.dz`, `<Game>.s86`, `app.icf`, `s3e.icf` | `*.mofloloca` + `TagText.id`, `GUI/*.mogui`, tekstur di `*.group.bin` | **Didukung** (`marmalade_dz.py`, `marmalade_teks.py`, `marmalade_grup.py`). Lihat `references/marmalade.md`. Binary `.s86` dikunci checksum oleh loader: jangan diubah. |
| Stingray / Bitsquid | `data/bundles.nxa` + `bundles.NN.nxa`, atau file bernama 16 digit heksa + `.stream`/`.gpu_resources` | bank teks per bahasa di dalam paket, tekstur tanpa nama | **Didukung** (`stingray_teks.py`, `stingray_tekstur.py`), terverifikasi di tingkat berkas pada satu game. Mod berupa file `.patch_N`. Lihat `references/stingray.md`. |
| Unreal | `Content/Paks/*.pak`, `*.utoc`/`*.ucas` | `.locres`, tabel di paket `.uasset` | **IoStore UE5 didukung**, .pak/.locres dan UE4 eksperimental. Lihat `references/unreal.md`. Pak terenkripsi (butuh AES key) tidak didukung. Jangan mencari key. |
| GameMaker | `data.win` | string table di data.win | Butuh alat khusus GameMaker. |
| Unity IL2CPP | `GameAssembly.dll`, `il2cpp_data/` | tabel/TextAsset sama seperti Mono; hardcode di `global-metadata.dat` | Tabel & tekstur tetap bisa dengan skrip di sini. String hardcode tidak. |

Prinsip yang sama berlaku untuk semua engine: file asli tidak ditimpa, tag/placeholder dijaga, semua hasil diverifikasi, dan file game tidak dibagikan ke publik.

## Engine yang benar-benar belum dikenal
Kalau `cek_game.py` menjawab "Engine belum dikenali", jangan langsung menyerah dan jangan menebak. Urutannya:
1. Baca file teks kecil di folder game (`README`, `.ini`, `.icf`, `.cfg`): sering menyebut nama SDK/engine dan nama arsip data.
2. Lihat 16 byte pertama file terbesar (magic) dan jalankan `strings` pada binary game untuk mencari ekstensi file bahasa (`.loc`, `.lang`, `.csv`, `.json`) dan nama arsip.
3. Kalau formatnya sederhana dan bisa dibuktikan (tabel offset + kompresi standar zlib/LZMA), tulis pembaca kecil, lalu **buktikan** dengan round-trip: bangun ulang tanpa perubahan harus menghasilkan byte identik, atau setidaknya semua file terbaca kembali sama. `marmalade_dz.py` adalah contoh pola ini (perintah `uji`).
4. Cari pemeriksaan integritas SEBELUM mengubah apa pun: `strings` pada `.exe` untuk kata `checksum`, `signature`, `corrupt`, `locked`. Kalau binary dikunci, jangan dibobol; kerjakan hanya file data.
5. Kalau arsipnya terenkripsi atau formatnya tidak bisa dibuktikan, katakan terus terang ke pengguna.
Setelah berhasil, tambahkan alat dan catatannya ke skill ini (skrip + `references/<engine>.md` + deteksi di `cek_game.py`).
