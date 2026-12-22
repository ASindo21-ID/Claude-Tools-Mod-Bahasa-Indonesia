# Riwayat versi

## v1.1.0 (Desember 2026)
Dukungan **Unreal Engine**, dari pengalaman melokalisasi Drunken Goddess Reflux (UE 5.8).
- **Teruji di game** (22 Desember 2026, Drunken Goddess Reflux): patch IoStore .utoc/.ucas, tabel teks di paket Zen, dan tekstur.
- **Eksperimental**, belum teruji di game: .pak, .locres, dan Unreal Engine 4.

Baru:
- `unreal_pak.py`: baca .pak v3–v12 tanpa enkripsi (list, ambil, cari teks). Kompresi Zlib/Gzip/Oodle.
- `unreal_iostore.py`: baca IoStore UE5 (.utoc/.ucas v3–v8), cari teks, ambil paket, dan **patch** container.
  Paket pengganti ditambahkan di akhir .ucas, lalu offset, tabel blok, dan hash BLAKE3 diperbarui. Hasil diverifikasi otomatis.
- `unreal_locres.py`: dump/build file .locres (versi lama, 1, 2, 3). Round-trip identik pada 49 file .locres UE5.
- `unreal_tekstur.py`: daftar, ambil PNG, dan encode ulang tekstur di dalam paket (BC7/DXT5/DXT1/RGBA).
- `unreal_util.py`: pustaka bersama (FString, pak, IoStore, paket Zen, tekstur).
- `references/unreal.md`: panduan lengkap Unreal + pelajaran dari Drunken Goddess.
- `templates/contoh_tabel_zen_unreal.py`: contoh parser/builder tabel teks khusus di paket Zen.
- `requirements-unreal.txt`: `pyooz` (Oodle, opsional, pihak ketiga GPL-3.0+), `blake3`.

Diubah:
- `patch_rentang.py`: mode baru `grow` untuk file yang bertambah di ujung (mis. .ucas). Patch mod Unreal 366 MB jadi 1,1 MB.
- `cek_game.py`: mengenali IoStore, versi pak/utoc, enkripsi, file .sig, dan jumlah .locres.
- `SKILL.md`: alur Unreal dan panduan bekerja di Claude Code (langsung di komputer pengguna).
- `.gitignore`: abaikan file Unreal (.utoc, .ucas, .uasset, .uexp, .ubulk, .locres, .ufont, .sig).

Belum didukung: menulis/menyusun ulang .pak, pak/container terenkripsi, tekstur di .ubulk.

## v1.0.0
Rilis pertama: alur lokalisasi Unity (tabel Localization, TextAsset, teks scene, string DLL, tekstur),
ekstrak arsip aman, paket ZIP + BACA DULU, dan patch kecil.
