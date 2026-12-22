# -*- coding: utf-8 -*-
"""Arsip .pak Unreal Engine 4/5 (tanpa enkripsi): daftar, ambil, dan cari teks.

Perintah:
  list  FILE.pak [--cari kata1,kata2]
        Daftar file: ukuran asli, ukuran terkompresi, metode, path.
  ambil FILE.pak FOLDER_KELUARAN [--cari kata1,kata2]
        Ekstrak file (mis. .locres, .uasset/.uexp, .ufont) ke folder keluaran dengan path aslinya.
  cari  FILE.pak "teks yang terlihat di game" [--cari kata1,kata2]
        Cari teks (UTF-8 & UTF-16) di dalam file-file pak untuk menemukan letaknya.

Di game UE5 yang memakai IoStore, aset (.uasset) ada di .utoc/.ucas (pakai unreal_iostore.py),
sedangkan .pak biasanya berisi .locres, font, film, dan .ini.

Catatan: alat ini hanya MEMBACA .pak. Menulis/menyusun ulang .pak belum didukung
(lihat references/unreal.md). Pak terenkripsi (butuh AES key) tidak didukung.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, die, out_dir, run, safe_join  # noqa: E402
import unreal_util as UU  # noqa: E402


def open_pak(path):
    try:
        return UU.Pak(path)
    except UU.UnrealError as e:
        die(str(e))


def main():
    a, kata = UU.parse_cari(sys.argv[1:])
    try:
        if len(a) == 2 and a[0] == 'list':
            p = open_pak(a[1])
            print(f'pak v{p.ver}, mount {p.mount!r}, {len(p.files)} file, kompresi {[m for m in (p.methods or []) if m]}')
            n = 0
            for name in sorted(p.files):
                if UU.match(name, kata):
                    usz, sz, m, enc = p.info(name)
                    print(f'{usz:>11} {sz:>11} {(m or "-"):7} {"ENC " if enc else ""}{name}')
                    n += 1
            print(f'-- {n} file')
        elif len(a) == 3 and a[0] == 'ambil':
            p = open_pak(a[1])
            od = out_dir(a[2], not_inside=[Path(a[1]).parent])
            n = lewat = 0
            for name in sorted(p.files):
                if not UU.match(name, kata):
                    continue
                if p.files[name]['enc']:
                    lewat += 1
                    continue
                atomic_write(safe_join(od, name), p.read(name))
                n += 1
            print(f'{n} file -> {od}' + (f' ({lewat} file terenkripsi dilewati)' if lewat else ''))
        elif len(a) == 3 and a[0] == 'cari':
            p = open_pak(a[1])
            pats = [('utf8', a[2].encode('utf-8')), ('utf16', a[2].encode('utf-16-le'))]
            hit = 0
            for name in sorted(p.files):
                if not UU.match(name, kata) or p.files[name]['enc']:
                    continue
                d = p.read(name)
                for enc, pat in pats:
                    pos = d.find(pat)
                    if pos >= 0:
                        print(f'{name}  [{enc} @ {pos}]')
                        hit += 1
            print(f'-- {hit} temuan')
        else:
            die(__doc__)
    except UU.UnrealError as e:
        die(str(e))


if __name__ == '__main__':
    run(main)
