# -*- coding: utf-8 -*-
"""Cek apakah semua karakter terjemahan punya glyph di berkas font game (TTF/OTF).

Pemakaian:
  python3 -I cek_font.py FONT.ttf[,FONT2.otf,...] TERJEMAHAN(.json/.txt/...) [TERJEMAHAN2 ...]

Lebih pasti daripada cek_karakter.py bila game menyimpan font vektor utuh (bukan atlas statis):
karakter yang tidak dipakai teks asli (mis. huruf "J") tetap aman selama font punya glyph-nya.
Untuk JSON hasil dump, hanya kolom "teks"/"baru" yang diperiksa. Butuh paket fontTools.
Hasil kosong = aman. Font dari game hanya untuk pemeriksaan lokal, jangan dibagikan.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import die, run  # noqa: E402


def chars(path):
    raw = open(path, 'r', encoding='utf-8-sig').read()
    if path.lower().endswith('.json'):
        out = []

        def walk(x, key=None):
            if isinstance(x, dict):
                for k, v in x.items():
                    walk(v, k)
            elif isinstance(x, list):
                for v in x:
                    walk(v, key)
            elif isinstance(x, str) and key in ('teks', 'baru'):
                out.append(x)
        walk(json.loads(raw))
        raw = ''.join(out)
    return {c for c in raw if c not in '\r\n\t'}


def main():
    if len(sys.argv) < 3:
        die(__doc__)
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        die('butuh fontTools: pip install fonttools')
    perlu = set()
    for p in sys.argv[2:]:
        perlu |= chars(p)
    aman = True
    for f in sys.argv[1].split(','):
        cm = TTFont(f, lazy=True).getBestCmap()
        kurang = sorted(c for c in perlu if ord(c) not in cm)
        if kurang:
            aman = False
            print(f'{os.path.basename(f)}: TIDAK punya glyph untuk ' + ' '.join(f'U+{ord(c):04X}({c})' for c in kurang))
        else:
            print(f'{os.path.basename(f)}: semua {len(perlu)} karakter tersedia')
    if not aman:
        sys.exit(1)


if __name__ == '__main__':
    run(main)
