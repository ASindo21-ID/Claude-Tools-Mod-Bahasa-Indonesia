# -*- coding: utf-8 -*-
"""Tekstur (Texture2D) di paket Unreal: daftar, ambil jadi PNG, dan ganti dari PNG.

Perintah:
  list  SUMBER [--cari kata1,kata2]
        SUMBER = file .utoc (IoStore UE5) atau folder hasil ekstrak (unreal_iostore/unreal_pak ambil).
        Tampilkan tekstur yang datanya ada di dalam paket: format, ukuran, jumlah mip, path.
  ambil SUMBER FOLDER_KELUARAN [--cari kata1,kata2]
        Simpan mip terbesar tiap tekstur sebagai PNG (path asli + .png) dan daftar_tekstur.json.
  ganti PAKET.uasset GAMBAR.png KELUARAN.uasset
        Encode ulang tekstur dari PNG (ukuran harus sama dengan aslinya). Mip yang lebih kecil
        dibuat ulang otomatis. Ukuran paket tidak berubah. Menampilkan PSNR hasil encode.
        Untuk IoStore: taruh KELUARAN.uasset di FOLDER_GANTI (path sama) lalu unreal_iostore.py patch.

Didukung: BC7, DXT5, DXT1, B8G8R8A8, R8G8B8A8 dengan data mip di dalam paket (tekstur UI
biasanya begini). Tekstur yang datanya di .ubulk / chunk bulk belum didukung (akan dilaporkan).
Diuji pada paket Zen UE 5.8. Paket .uasset/.uexp UE4 lama belum diuji.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, die, guard_not_same, out_dir, run, safe_join, write_json  # noqa: E402
import unreal_util as UU  # noqa: E402


def sources(src, kata):
    """Hasilkan (path, bytes) paket kandidat tekstur dari .utoc atau folder."""
    if os.path.isdir(src):
        root = Path(src)
        for p in sorted(root.rglob('*')):
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in ('.uasset', '.uexp'):
                rel = p.relative_to(root).as_posix()
                if UU.match(rel, kata):
                    yield rel, p.read_bytes()
    else:
        t = UU.Toc(src)
        for path, i in sorted(t.files.items()):
            if path.endswith('.uasset') and t.chunk_type(i) == 1 and UU.match(path, kata):
                yield path, t.read(i)
        t.close()


def textures(src, kata):
    for path, d in sources(src, kata):
        if b'PF_' not in d:
            continue
        try:
            yield path, UU.ZTexture(d), None
        except UU.UnrealError as e:
            yield path, None, str(e)


def main():
    a, kata = UU.parse_cari(sys.argv[1:])
    try:
        if len(a) == 2 and a[0] == 'list':
            n = 0
            for path, z, err in textures(a[1], kata):
                if z:
                    print(f'{z.fmt:<12} {z.w:>5}x{z.h:<5} mip={len(z.mips):<2} {path}')
                    n += 1
                else:
                    print(f'{"(lewat)":<12} {err}: {path}')
            print(f'-- {n} tekstur bisa diedit')
        elif len(a) == 3 and a[0] == 'ambil':
            from PIL import Image
            src = a[1]
            od = out_dir(a[2], not_inside=[src if os.path.isdir(src) else Path(src).parent])
            daftar = {}
            for path, z, err in textures(src, kata):
                if not z:
                    continue
                rel = path + '.png'
                dst = safe_join(od, rel)
                dst.parent.mkdir(parents=True, exist_ok=True)
                Image.fromarray(z.rgba()).save(dst)
                daftar[rel] = {'paket': path, 'format': z.fmt, 'ukuran': [z.w, z.h], 'mip': len(z.mips)}
            write_json(od / 'daftar_tekstur.json', daftar)
            print(f'{len(daftar)} tekstur -> {od} (lihat daftar_tekstur.json)')
        elif len(a) == 4 and a[0] == 'ganti':
            import numpy as np
            from PIL import Image
            pkg, png, out = a[1], a[2], a[3]
            guard_not_same(pkg, out)
            d = open(pkg, 'rb').read()
            z = UU.ZTexture(d)
            img = np.array(Image.open(png).convert('RGBA'))
            if img.shape[:2] != (z.h, z.w):
                die(f'ukuran PNG {img.shape[1]}x{img.shape[0]} harus sama dengan tekstur {z.w}x{z.h}')
            z.set_rgba(img, 0)
            for k in range(1, len(z.mips)):
                _, w, h = z.mips[k]
                z.set_rgba(np.array(Image.fromarray(img).resize((w, h), Image.LANCZOS)), k)
            new = bytes(z.d)
            if len(new) != len(d):
                die('ukuran paket berubah (seharusnya tidak). Dibatalkan.')
            z2 = UU.ZTexture(new)
            q = UU.psnr(z2.rgba(0), img)
            atomic_write(out, new)
            print(f'{z.fmt} {z.w}x{z.h}, {len(z.mips)} mip -> {out}. PSNR encode = {q:.1f} dB'
                  + ('  [PERIKSA: < 28 dB, kemungkinan ada yang salah]' if q < 28 else ''))
        else:
            die(__doc__)
    except UU.UnrealError as e:
        die(str(e))


if __name__ == '__main__':
    run(main)
