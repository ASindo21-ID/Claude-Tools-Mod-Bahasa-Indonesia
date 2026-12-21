# -*- coding: utf-8 -*-
"""Pratinjau PNG dengan grid koordinat (untuk menentukan kotak x0,y0,x1,y1 saat edit tekstur).

Pemakaian:
  python3 -I pratinjau_grid.py KELUARAN.jpg GAMBAR.png[:x0,y0,x1,y1] [GAMBAR2.png[:...]] ...
Beberapa gambar disusun berdampingan (mis. asli vs hasil). Garis tiap 32 px, label tiap 128 px,
angka label = koordinat ASLI di tekstur.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import die, run  # noqa: E402


def main():
    from PIL import Image, ImageDraw
    if len(sys.argv) < 3:
        die(__doc__)
    out, specs = sys.argv[1], sys.argv[2:]
    tiles = []
    per = 1000 if len(specs) == 1 else 700
    for sp in specs:
        path, _, box = sp.rpartition(':') if sp.count(':') and ',' in sp.rsplit(':', 1)[1] else (sp, '', '')
        im = Image.open(path).convert('RGBA')
        bg = Image.new('RGBA', im.size, (128, 128, 128, 255))
        bg.alpha_composite(im)
        im = bg.convert('RGB')
        x0, y0, x1, y1 = [int(v) for v in box.split(',')] if box else (0, 0, im.width, im.height)
        im = im.crop((x0, y0, x1, y1))
        sc = min(per / im.width, 1000 / im.height)
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        for gx in range((x0 // 32) * 32, x1 + 1, 32):
            X = (gx - x0) * sc
            if 0 <= X < im.width:
                d.line([(X, 0), (X, im.height)], fill=(255, 0, 255) if gx % 128 == 0 else (90, 160, 255), width=1)
                if gx % 128 == 0:
                    d.text((X + 2, 2), str(gx), fill=(255, 0, 255))
        for gy in range((y0 // 32) * 32, y1 + 1, 32):
            Y = (gy - y0) * sc
            if 0 <= Y < im.height:
                d.line([(0, Y), (im.width, Y)], fill=(255, 0, 255) if gy % 128 == 0 else (90, 160, 255), width=1)
                if gy % 128 == 0:
                    d.text((2, Y + 2), str(gy), fill=(0, 140, 255))
        tiles.append(im)
    W = sum(t.width for t in tiles) + 8 * (len(tiles) - 1)
    H = max(t.height for t in tiles)
    S = Image.new('RGB', (W, H), (30, 30, 30))
    x = 0
    for t in tiles:
        S.paste(t, (x, 0))
        x += t.width + 8
    S.save(out, quality=88)
    print(out)


if __name__ == '__main__':
    run(main)
