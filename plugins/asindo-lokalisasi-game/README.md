# ASindo - Lokalisasi Game Bahasa Indonesia

Plugin Claude untuk membuat **mod Bahasa Indonesia** untuk game PC. Isinya satu skill
(`lokalisasi-game`) beserta alat Python untuk:
- membongkar file game Unity, Unreal Engine 5, Marmalade SDK, dan Stingray/Bitsquid (Unreal Engine 4 masih eksperimental)
- menerjemahkan semua teks dengan gaya bahasa ASindo
- mengganti tulisan di tekstur
- memverifikasi hasilnya
- membuat paket ZIP atau patch kecil yang siap dipasang

Cara pakai: minta Claude "lokalisasi game ini ke Bahasa Indonesia" lalu berikan file gamenya
(di aplikasi Claude), atau buka folder salinan game di Claude Code. Dependensi Python dipasang dari
`skills/lokalisasi-game/scripts/requirements.txt`, ditambah `requirements-unreal.txt` untuk game Unreal.

Proyek komunitas, bukan produk resmi Anthropic. Panduan lengkap, keamanan, dan lisensi ada di
https://github.com/ASindo21-ID/Claude-Tools-Mod-Bahasa-Indonesia
