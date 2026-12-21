# -*- coding: utf-8 -*-
"""Contoh skrip job edit tekstur (salin ke folder kerja, sesuaikan nama, koordinat, dan teks).

Jalankan:  python3 -I contoh_edit_tekstur.py [nama_job ...]
Setiap job membaca PNG ASLI dari SRC dan menulis hasil ke OUT dengan NAMA FILE YANG SAMA,
lalu bangun dengan:  python3 -I scripts/tekstur.py build DATA OUT kerja/mod/<Game>_Data
"""
import os
import sys

SKRIP = '/path/ke/skills/lokalisasi-game/scripts'   # ganti dengan lokasi folder scripts
sys.path.insert(0, SKRIP)
import numpy as np  # noqa: E402
import tekstur as T  # noqa: E402

SRC = 'kerja/png'        # hasil: tekstur.py dump
OUT = 'kerja/png_edit'

# Font berlisensi terbuka (OFL). Ganti path sesuai sistem; font dari game hanya untuk pemakaian lokal.
T.set_font('tebal', '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf')
T.set_font('biasa', '/usr/share/fonts/truetype/google-fonts/ofl/opensans/OpenSans[wdth,wght].ttf')

JOBS = {}


def job(f):
    JOBS[f.__name__] = f
    return f


@job
def rambu():
    n = 'sharedassets14.assets__55__Sign1.png'          # nama persis dari hasil dump
    A = T.load(os.path.join(SRC, n))
    KUNING, MERAH = (252, 219, 13), (225, 28, 38)      # ambil dari piksel gambar
    T.swap2(A, (20, 515, 386, 645), MERAH, KUNING, 'DILARANG\nMASUK', 'tebal', mode='flip')
    T.save(A, os.path.join(OUT, n))


@job
def poster_kayu():
    n = 'sharedassets3.assets__99__poster.png'
    A = T.load(os.path.join(SRC, n))
    kotak = (76, 312, 990, 368)
    warna = T.col_of(A, kotak, dark=False)           # ambil warna DULU
    T.erase(A, kotak, tol=55, grow=2)
    T.text_fit(A, (84, 318, 982, 362), 'BIR DINGIN. LAMPU HANGAT.', warna, 'tebal', stretch=1.15)
    T.save(A, os.path.join(OUT, n))


@job
def papan_transparan():
    n = 'sharedassets10.assets__133__CampArea-text.png'
    A = T.load(os.path.join(SRC, n))
    ys, xs = np.where(A[..., 3] > 128)
    h, cy = ys.max() - ys.min(), (ys.max() + ys.min()) / 2
    A[..., 3] = 0
    A[..., :3] = 255
    T.text_alpha(A, (4, int(cy - 0.86 * h), A.shape[1] - 4, int(cy + 0.86 * h)), 'AREA BERKEMAH', 'tebal', 200)
    T.save(A, os.path.join(OUT, n))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for name in (sys.argv[1:] or list(JOBS)):
        JOBS[name]()
        print('selesai:', name)
