# Engine selain Unity

Skrip di repo ini dibuat untuk Unity (Mono) dan Unreal Engine 5 (UE4 masih eksperimental, lihat `unreal.md`). Untuk engine lain, gunakan panduan berikut. Kalau alat yang diperlukan tidak tersedia, katakan terus terang ke pengguna. Jangan memaksa dan jangan mengunduh alat dari sumber yang tidak jelas.

| Engine | Ciri | Letak teks | Catatan |
|---|---|---|---|
| Ren'Py | `game/*.rpy`, `*.rpa`, `*.rpyc` | dialog di `.rpy` | Ren'Py punya sistem terjemahan bawaan (`game/tl/<bahasa>/`). Arsip `.rpa` bisa dibaca dengan pustaka Python. Jangan menjalankan game atau skrip Ren'Py-nya. |
| RPG Maker MV/MZ | `www/data/*.json` atau `data/*.json`, `js/rpg_core.js` | JSON (Map*.json, CommonEvents, System, Items, ...) | Bisa diedit langsung dengan Python (json). Kode event 401/405 = baris teks. Plugin JS bisa berisi teks juga. |
| RPG Maker VX/Ace/XP | `Game.rgss3a` / `.rgss2a` / `.rgssad` | Ruby Marshal di arsip RGSS | Butuh dekripsi arsip + Marshal. Alat ini belum tersedia di repo. |
| Godot | `.pck` | `.csv` / `.translation` / `.tres` | Format PCK terdokumentasi. Butuh ekstraksi dan pengemasan ulang PCK. |
| Unreal | `Content/Paks/*.pak`, `*.utoc`/`*.ucas` | `.locres`, tabel di paket `.uasset` | **IoStore UE5 didukung**, .pak/.locres dan UE4 eksperimental. Lihat `references/unreal.md`. Pak terenkripsi (butuh AES key) tidak didukung. Jangan mencari key. |
| GameMaker | `data.win` | string table di data.win | Butuh alat khusus GameMaker. |
| Unity IL2CPP | `GameAssembly.dll`, `il2cpp_data/` | tabel/TextAsset sama seperti Mono; hardcode di `global-metadata.dat` | Tabel & tekstur tetap bisa dengan skrip di sini. String hardcode tidak. |

Prinsip yang sama berlaku untuk semua engine: file asli tidak ditimpa, tag/placeholder dijaga, semua hasil diverifikasi, dan file game tidak dibagikan ke publik.
