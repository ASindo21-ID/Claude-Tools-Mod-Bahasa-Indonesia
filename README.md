# Claude Tools Mod Bahasa Indonesia (ASindo)

Plugin dan skill untuk **Claude** yang membantu membuat **mod Bahasa Indonesia** untuk game PC. Mulai dari membongkar file game, menerjemahkan semua teks dengan gaya bahasa yang enak dibaca, mengganti tulisan di gambar (rambu, dokumen, surat, poster), sampai membuat paket mod siap pasang.

Dikembangkan dari pengalaman **ASindo** melokalisasi game-game Unity, misalnya Capsule Hotel dan No One to See: Pinebark Camp.

> Proyek komunitas. **Bukan** produk resmi Anthropic.

---

## Isi

| Bagian | Fungsi |
|---|---|
| **Skill `lokalisasi-game`** | Instruksi kerja untuk Claude: aturan keamanan, alur kerja langkah demi langkah, gaya bahasa ASindo, resep tekstur, dan cara membuat paket |
| `ekstrak_aman.py` | Ekstrak .zip/.7z/.7z multi-part dengan aman (menolak path berbahaya, cek bagian lengkap) |
| `cek_game.py` | Kenali engine dan letak teks |
| `unity_lokalisasi.py` | Tabel Unity Localization (Addressables): dump, build, dan perbaikan CRC katalog |
| `unity_teks.py` | TextAsset (tabel JSON/CSV/XML) |
| `unity_string_mb.py` | Teks statis di scene/prefab (TextMeshPro, dll.) |
| `dll_string.py` | String hardcode di `Assembly-CSharp.dll` (Mono) |
| `tekstur.py` | Daftar/ambil/encode ulang tekstur (DXT1/DXT5/BC7/RGBA/RGB) dan pustaka edit gambar (hapus tulisan, tulis teks, rambu, dokumen, cap) |
| `pratinjau_grid.py` | Pratinjau gambar dengan grid koordinat |
| `cek_karakter.py` | Cek karakter terjemahan yang tidak ada di font game |
| `buat_paket.py` | ZIP + BACA DULU.txt, dipecah otomatis per 400 MiB |
| `patch_rentang.py` | Patch kecil (hanya byte yang berubah) + pemasang dengan backup & cek versi |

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

### Di Claude Code (terminal)
```bash
claude plugin marketplace add ASindo21-ID/Claude-Tools-Mod-Bahasa-Indonesia
claude plugin install asindo-lokalisasi-game@asindo-lokalisasi
pip install -r <folder plugin>/skills/lokalisasi-game/scripts/requirements.txt
```

## Cara pakai
Buka chat baru, ketik `/` lalu pilih **lokalisasi-game** (atau cukup minta langsung), kirim file game Anda, lalu tulis misalnya:

> Tolong lokalisasi game ini ke Bahasa Indonesia, termasuk tulisan di gambar. Gantikan bahasa Inggris, label bahasanya "Indonesia (ASindo)".

Tips:
- Game besar: kompres jadi 7z multi-part (mis. 500 MB per bagian), kirim bertahap, dan bilang ke Claude untuk **menunggu sampai semua bagian lengkap**.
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
- **Jangan unggah file game** (asli maupun hasil mod) ke repo ini atau ke situs publik. Untuk berbagi, pakai patch kecil (`patch_rentang.py`) yang hanya berisi perubahan.
- Game, aset, dan font bawaan game adalah milik developernya. Lisensi MIT repo ini hanya untuk **alat dan dokumentasi** di sini.
- Hormati developer: kalau mereka melarang mod, jangan disebarkan. Banyak developer indie justru senang kalau dihubungi.

## Struktur repo
```
.claude-plugin/marketplace.json            katalog marketplace
plugins/asindo-lokalisasi-game/
  .claude-plugin/plugin.json               manifest plugin
  skills/lokalisasi-game/
    SKILL.md                               instruksi utama untuk Claude
    references/                            gaya bahasa, Unity, tekstur, distribusi, engine lain
    scripts/                               alat Python
    templates/                             BACA DULU, contoh peta DLL, contoh job tekstur
```

## Kontribusi
Laporan bug, perbaikan, dan dukungan engine baru dipersilakan lewat Issue / Pull Request. Lihat [CONTRIBUTING.md](CONTRIBUTING.md).

## Lisensi
[MIT](LICENSE) © ASindo21-ID
