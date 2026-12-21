# -*- coding: utf-8 -*-
"""Cek karakter baru di terjemahan yang TIDAK ada di teks asli game.

Pemakaian:
  python3 -I cek_karakter.py ASLI(.json/.txt/.tsv) TERJEMAHAN(.json/.txt/.tsv)

Font game (terutama atlas TextMeshPro statis) sering hanya berisi karakter yang dipakai teks asli.
Karakter di luar itu bisa tampil sebagai kotak/kosong. Hasil kosong = aman.
Untuk JSON hasil unity_lokalisasi.py dump: kolom "asli" vs "teks" dibandingkan otomatis
bila file yang sama diberikan dua kali.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import die, run  # noqa: E402


def chars(path, field=None):
    raw = open(path, 'r', encoding='utf-8').read()
    if path.lower().endswith('.json'):
        out = []

        def walk(x, key=None):
            if isinstance(x, dict):
                for k, v in x.items():
                    walk(v, k)
            elif isinstance(x, list):
                for v in x:
                    walk(v, key)
            elif isinstance(x, str) and (field is None or key == field):
                out.append(x)
        walk(json.loads(raw))
        return set(''.join(out))
    return set(raw)


def main():
    if len(sys.argv) != 3:
        die(__doc__)
    a, b = sys.argv[1:]
    if os.path.abspath(a) == os.path.abspath(b) and a.endswith('.json'):
        old, new = chars(a, 'asli'), chars(b, 'teks')
    else:
        old, new = chars(a), chars(b)
    extra = sorted(c for c in new - old if c not in '\r\n\t')
    if not extra:
        print('Aman: semua karakter terjemahan sudah ada di teks asli.')
    else:
        print('Karakter BARU (cek apakah font game punya glyph-nya, atau ganti dengan yang ada):')
        for c in extra:
            print(f'  U+{ord(c):04X}  {c!r}')


if __name__ == '__main__':
    run(main)
