# -*- coding: utf-8 -*-
"""Gambar ulang tulisan di PNG memakai resep JSON (semua engine: Unity, Unreal, Stingray, dan lainnya).

Pemakaian:
  python3 -I gambar_ulang.py contoh
      Cetak contoh RESEP.json yang bisa langsung disunting.
  python3 -I gambar_ulang.py terapkan RESEP.json FOLDER_PNG FOLDER_HASIL [--hanya NAMA,NAMA]
      Selalu mulai dari PNG asli di FOLDER_PNG, jadi resep boleh diulang berkali-kali.
      Ukuran gambar dan kanal alfa dijaga. FOLDER_HASIL harus berbeda dari FOLDER_PNG.
  python3 -I gambar_ulang.py relief TOPENG_ASLI.png TOPENG_BARU.png NORMAL_ASLI.png NORMAL_BARU.png [--kotak x0,y0,x1,y1;...]
      Hitung ulang relief huruf di normal map. Arah dan kekuatannya dipelajari dari pasangan asli.

Isi RESEP.json (koordinat = piksel gambar yang SUDAH ditegakkan):
  font    {"nama": "path/font.ttf"}
  gambar  [{"berkas": "x.png", "putar": 0|90|180|270, "kerja": [...]}]
          putar = derajat (berlawanan jarum jam) supaya tulisannya tegak; hasil diputar balik otomatis.
  kerja   dijalankan berurutan. Tiap langkah salah satu dari:
    {"hapus": [[x0,y0,x1,y1], ...], "cara": "halus"|"kolom"|"rata", "tinta": [r,g,b], "latar": [r,g,b],
     "ambang": 0.3, "lebar": 3, "kabur": 10, "tepi": 8, "simpan": "a", "poligon": [[x,y], ...]}
        halus = hanya piksel sewarna tinta, diisi dari sekitarnya (default, untuk foto dan ilustrasi).
        kolom = seluruh kotak diisi dari atas dan bawahnya (latar bergaris tegak, gradasi mendatar).
        rata  = hanya piksel sewarna tinta, diisi satu warna latar.
        tinta/latar dideteksi sendiri kalau tidak ditulis. simpan = ingat warna tinta dengan nama itu.
        poligon = batasi penghapusan di dalam bentuk ini (teks miring yang berdekatan dengan gambar).
    {"tulis": "BARIS 1\\nBARIS 2", "kotak": [x0,y0,x1,y1], "font": "nama", "tinggi": 30, "warna": [r,g,b]|"a",
     "rata": "center", "jarak": 1.5, "tebal": 0, "spasi": 0, "condong": 0, "putar": 0, "padat": 0.8,
     "kanal": "rgb"|"alfa", "bayang": [dx,dy,r,g,b], "pelat": [lebar,r,g,b]}
        tinggi = tinggi huruf KAPITAL dalam piksel; mengecil sendiri kalau tidak muat.
        padat  = batas pemadatan mendatar sebelum hurufnya dikecilkan (1 = tidak boleh dipadatkan).
        tebal/spasi/condong = relatif terhadap tinggi huruf. putar = derajat, positif naik ke kanan.
    {"busur": "TEKS", "pusat": [cx,cy], "jari": r, "sudut": [awal,akhir], "font": ..., "tinggi": ..., "warna": ...}
        teks melingkar, sudut 0 = atas, searah jarum jam. jari negatif = teks melengkung ke bawah (senyum).

Pustaka: import gambar_ulang as G -> G.hapus, G.tulis, G.busur, G.relief (array float32 RGBA).
"""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Bahaya, die, is_inside, run, safe_join  # noqa: E402

CONTOH = {
    "font": {"judul": "font/Saira-ExtraBold.ttf"},
    "gambar": [{
        "berkas": "poster.png", "putar": 0,
        "kerja": [
            {"hapus": [[118, 191, 393, 240], [31, 285, 478, 333]], "simpan": "putih"},
            {"tulis": "KESETIAAN\nDIBERI IMBALAN", "kotak": [24, 185, 488, 338], "font": "judul",
             "tinggi": 40, "warna": "putih", "jarak": 2.2}
        ]}]
}


def _cv():
    import cv2
    return cv2


# ----------------------------------------------------------------- PNG
def buka(p):
    from PIL import Image
    return np.array(Image.open(p).convert('RGBA')).astype(np.float32)


def simpan(A, p):
    from PIL import Image
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(A + .5, 0, 255).astype(np.uint8), 'RGBA').save(p)


def _kotak(b, A, pad=0):
    H, W = A.shape[:2]
    if len(b) != 4:
        raise ValueError(f'kotak harus 4 angka: {b}')
    x0, y0, x1, y1 = (int(round(v)) for v in b)
    q = (max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad))
    if q[2] <= q[0] or q[3] <= q[1]:
        raise ValueError(f'kotak kosong atau di luar gambar {W}x{H}: {b}')
    return q


# ----------------------------------------------------------------- hapus
def _isi_halus(S, m, kabur):
    """Isi S[m] dari rata-rata berbobot piksel di luar m (dua skala), tepinya dihaluskan."""
    cv2 = _cv()
    k = (~m).astype(np.float32)[..., None]
    if not k.any():
        raise ValueError('seluruh kotak terhapus: perlebar "tepi" atau tentukan "tinta"/"latar"')

    def rata(sig):
        w = cv2.GaussianBlur(k[..., 0], (0, 0), sig)[..., None]
        return cv2.GaussianBlur(S * k, (0, 0), sig) / np.maximum(w, 1e-6), w
    f1, w1 = rata(kabur)
    f2, _ = rata(kabur * 4)
    q = np.clip(w1 * 20, 0, 1)
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1)[..., None]
    S[:] = S * (1 - a) + (f1 * q + f2 * (1 - q)) * a


def hapus(A, kotak, cara='halus', tinta=None, latar=None, ambang=.3, lebar=3, kabur=10, tepi=8, poligon=None):
    """Hapus tulisan di kotak. Kembalikan warna tintanya (diambil SEBELUM dihapus)."""
    cv2 = _cv()
    if cara == 'kolom':
        x0, y0, x1, y1 = _kotak(kotak, A)
        n = min(6, y0, A.shape[0] - y1)
        if n < 1:
            raise ValueError(f'cara "kolom" butuh minimal 1 baris latar di atas dan di bawah kotak: {kotak}')
        S = A[y0:y1, x0:x1, :3].copy()
        a = np.median(A[y0 - n:y0, x0:x1, :3], 0)
        z = np.median(A[y1:y1 + n, x0:x1, :3], 0)
        d = np.sqrt(((S - a) ** 2).sum(-1))
        warna = np.median(S[d >= np.percentile(d, 90)], 0)
        t = np.linspace(0, 1, y1 - y0)[:, None, None]
        bintik = A[y0 - n:y0, x0:x1, :3] - a
        ulang = np.concatenate([bintik[::-1] if k % 2 else bintik for k in range((y1 - y0) // n + 1)])[:y1 - y0]
        A[y0:y1, x0:x1, :3] = a * (1 - t) + z * t + ulang
        return warna if tinta is None else np.array(tinta, np.float32)
    if cara not in ('halus', 'rata'):
        raise ValueError(f'cara hapus tidak dikenal: {cara}')
    q = _kotak(kotak, A, tepi)
    S = A[q[1]:q[3], q[0]:q[2], :3]
    n = min(4, S.shape[0], S.shape[1])
    if latar is None:
        latar = np.median(np.concatenate([S[:n].reshape(-1, 3), S[-n:].reshape(-1, 3),
                                          S[:, :n].reshape(-1, 3), S[:, -n:].reshape(-1, 3)]), 0)
    latar = np.array(latar, np.float32)
    if tinta is None:
        d = ((S - latar) ** 2).sum(-1)
        tinta = np.median(S[d >= np.percentile(d, 88)], 0)
    tinta = np.array(tinta, np.float32)
    v = tinta - latar
    if (v @ v) < 25:
        raise ValueError(f'warna tinta dan latar hampir sama di kotak {kotak}: tulis "tinta" dan "latar" sendiri')
    m = (((S - latar) @ v) / (v @ v) > ambang)
    if poligon:
        P = np.zeros(m.shape, np.uint8)
        cv2.fillPoly(P, [np.array([[x - q[0], y - q[1]] for x, y in poligon], np.int32)], 1)
        m &= P > 0
    if not m.any():
        return tinta
    if lebar:
        m = cv2.dilate(m.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * lebar + 1,) * 2)) > 0
    if cara == 'rata':
        S[m] = latar
    else:
        _isi_halus(S, m, kabur)
    return tinta


# ----------------------------------------------------------------- tulis
def _huruf(font, tinggi):
    """Font dengan tinggi huruf kapital = tinggi (px)."""
    from PIL import ImageFont
    f = ImageFont.truetype(str(font), 200)
    b = f.getbbox('H')
    f = ImageFont.truetype(str(font), max(4, round(200 * tinggi / max(1, b[3] - b[1]))))
    return f, f.getbbox('H')


def _topeng(teks, font, cap, tebal, jarak, rata, spasi, condong):
    from PIL import Image, ImageDraw
    f, hb = _huruf(font, cap)
    st = round(tebal * cap)
    spasi = spasi or (tebal * 1.5 if tebal > .055 else 0)       # huruf ditebalkan -> beri jarak supaya tidak menempel
    baris = teks.split('\n')
    lebar = [(sum(f.getlength(c) for c in x) + spasi * cap * max(0, len(x) - 1)) if spasi else f.getlength(x) for x in baris]
    mg = round(cap * .35)
    W = int(max(lebar) + 2 * st + 8 + 2 * mg)
    H = int(cap * jarak * (len(baris) - 1) + cap * 1.9 + 2 * st + 8)
    im = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(im)
    for n, x in enumerate(baris):
        X = {'left': st + 4 + mg, 'center': (W - lebar[n]) / 2, 'right': W - lebar[n] - st - 4 - mg}[rata]
        Y = st + 4 + n * cap * jarak - hb[1] + cap * .35
        if spasi:
            for c in x:
                d.text((X, Y), c, font=f, fill=255, stroke_width=st)
                X += f.getlength(c) + spasi * cap
        else:
            d.text((X, Y), x, font=f, fill=255, stroke_width=st)
    if condong:
        im = im.transform((W + int(abs(condong) * H), H), Image.AFFINE,
                          (1, condong, -condong * H if condong > 0 else 0, 0, 1, 0), Image.BICUBIC)
    bb = im.getbbox()
    if not bb:
        raise ValueError(f'teks tidak menghasilkan huruf: {teks!r}')
    return im.crop(bb)


def _tempel(A, a, warna, kanal):
    """a = topeng 0..1 seukuran gambar."""
    if kanal == 'alfa':
        A[..., 3] = A[..., 3] * (1 - a) + 255 * a
    else:
        A[..., :3] = A[..., :3] * (1 - a[..., None]) + np.array(warna, np.float32) * a[..., None]


def tulis(A, kotak, teks, font, tinggi, warna=(255, 255, 255), rata='center', jarak=1.5, tebal=0, spasi=0, condong=0,
          putar=0, padat=.8, kanal='rgb', bayang=None, pelat=None):
    """Tulis teks di kotak. Kembalikan skala akhir (1 = tinggi sesuai permintaan)."""
    from PIL import Image
    cv2 = _cv()
    if rata not in ('left', 'center', 'right'):
        raise ValueError(f'rata harus left/center/right: {rata}')
    x0, y0, x1, y1 = _kotak(kotak, A)
    bw, bh = x1 - x0, y1 - y0
    m = _topeng(teks, font, tinggi * 4, tebal, jarak, rata, spasi, condong)     # digambar 4x lebih besar
    w, h = m.size
    s = min(1, bh * 4 / h)
    sx = s
    if w * s > bw * 4:
        q = bw * 4 / (w * s)
        r = max(q, padat)
        s *= q / r
        sx = s * r
    m = m.resize((max(1, round(w * sx / 4)), max(1, round(h * s / 4))), Image.LANCZOS)
    if putar:
        m = m.rotate(putar, Image.BICUBIC, expand=True)
    tw, th = m.size
    ox = {'left': 0, 'center': (bw - tw) // 2, 'right': bw - tw}[rata]
    L = Image.new('L', (A.shape[1], A.shape[0]), 0)
    L.paste(m, (x0 + ox, y0 + (bh - th) // 2))
    a = np.asarray(L).astype(np.float32) / 255
    if pelat:
        r, *c = pelat
        p = cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(r) + 1,) * 2))
        _tempel(A, cv2.GaussianBlur(p, (0, 0), .7), c, kanal)
    if bayang:
        dx, dy, *c = bayang
        _tempel(A, np.roll(np.roll(a, int(dy), 0), int(dx), 1), c, kanal)
    _tempel(A, a, warna, kanal)
    return s


def busur(A, teks, font, tinggi, warna, pusat, jari, sudut, kanal='rgb', pelat=None):
    """Teks melingkar. jari > 0: huruf berdiri di luar lingkaran (melengkung ke atas); jari < 0: ke bawah."""
    from PIL import Image, ImageDraw
    cv2 = _cv()
    f, hb = _huruf(font, tinggi * 4)
    lebar = [f.getlength(c) / 4 for c in teks]
    r = abs(jari)
    turun = jari < 0
    a0, a1 = (math.radians(v) for v in sudut)
    sela = (abs(a1 - a0) * r - sum(lebar)) / max(1, len(teks) - 1)
    H, W = A.shape[:2]
    L = np.zeros((H, W), np.float32)
    T = int(tinggi * 4 * 4) // 8 * 8 + 64
    x = 0
    for c, l in zip(teks, lebar):
        t = a0 + (x + l / 2) / r * (1 if a1 >= a0 else -1)
        x += l + sela
        if c == ' ':
            continue
        im = Image.new('L', (T, T), 0)
        ImageDraw.Draw(im).text((T / 2 - l * 2, T / 2 - hb[3]), c, font=f, fill=255)
        im = im.rotate(-math.degrees(t) + (180 if turun else 0), Image.BICUBIC).resize((T // 4, T // 4), Image.LANCZOS)
        X = round(pusat[0] + r * math.sin(t) - T / 8)
        Y = round(pusat[1] - r * math.cos(t) - T / 8)
        x0, y0, x1, y1 = max(0, X), max(0, Y), min(W, X + T // 4), min(H, Y + T // 4)
        if x1 > x0 and y1 > y0:
            g = np.asarray(im, np.float32)[y0 - Y:y1 - Y, x0 - X:x1 - X] / 255
            L[y0:y1, x0:x1] = np.maximum(L[y0:y1, x0:x1], g)
    if pelat:
        rr, *cc = pelat
        p = cv2.dilate(L, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(rr) + 1,) * 2))
        _tempel(A, cv2.GaussianBlur(p, (0, 0), .7), cc, kanal)
    _tempel(A, L, warna, kanal)


# ----------------------------------------------------------------- normal map
def relief(topeng_asli, topeng_baru, normal, kotak=None):
    """Tulis ulang relief huruf di normal map (RGBA float32, diubah di tempat). topeng = array 2D 0..255."""
    cv2 = _cv()

    def g(m):
        b = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 1.0)
        return cv2.Sobel(b, cv2.CV_32F, 1, 0), cv2.Sobel(b, cv2.CV_32F, 0, 1)
    if topeng_asli.shape != normal.shape[:2] or topeng_baru.shape != normal.shape[:2]:
        raise ValueError('ukuran topeng dan normal map harus sama')
    gx, gy = g(topeng_asli)
    if (gx * gx).sum() < 1e-6 or (gy * gy).sum() < 1e-6:
        raise ValueError('topeng asli tidak berisi huruf')
    kx = float((gx * (normal[..., 0] - 128)).sum() / (gx * gx).sum())
    ky = float((gy * (normal[..., 1] - 128)).sum() / (gy * gy).sum())
    if max(abs(kx), abs(ky)) < 2:
        raise ValueError(f'relief huruf tidak terdeteksi di normal map (kekuatan {kx:.1f}/{ky:.1f}); topengnya cocok?')
    hx, hy = g(topeng_baru)
    if not kotak:
        ys, xs = np.where((topeng_asli > 16) | (topeng_baru > 16))
        kotak = [(max(0, xs.min() - 8), max(0, ys.min() - 8), xs.max() + 9, ys.max() + 9)]
    for b in kotak:
        x0, y0, x1, y1 = _kotak(b, normal)
        S = normal[y0:y1, x0:x1]
        S[..., 0] = np.clip(128 + kx * hx[y0:y1, x0:x1], 0, 255)
        S[..., 1] = np.clip(128 + ky * hy[y0:y1, x0:x1], 0, 255)
        S[..., 2] = 255
    return kx, ky


# ----------------------------------------------------------------- resep
KUNCI = {
    'hapus': {'hapus', 'cara', 'tinta', 'latar', 'ambang', 'lebar', 'kabur', 'tepi', 'simpan', 'poligon'},
    'tulis': {'tulis', 'kotak', 'font', 'tinggi', 'warna', 'rata', 'jarak', 'tebal', 'spasi', 'condong', 'putar',
              'padat', 'kanal', 'bayang', 'pelat'},
    'busur': {'busur', 'pusat', 'jari', 'sudut', 'font', 'tinggi', 'warna', 'kanal', 'pelat'},
}


def _satu(g, fonts, src, dst):
    nama = g['berkas']
    p = safe_join(src, nama)
    if not p.is_file():
        raise FileNotFoundError(f'tidak ada: {p}')
    A = buka(p)
    k = g.get('putar', 0)
    if k not in (0, 90, 180, 270):
        raise ValueError(f'putar harus 0/90/180/270: {k}')
    A = np.ascontiguousarray(np.rot90(A, k // 90))
    warna = {}
    kecil = []

    def w(v):
        if isinstance(v, str):
            if v not in warna:
                raise ValueError(f'warna "{v}" belum disimpan oleh langkah hapus sebelumnya')
            return warna[v]
        return (255, 255, 255) if v is None else v

    def fnt(o):
        n = o.get('font')
        if n not in fonts:
            raise ValueError(f'font "{n}" tidak ada di bagian "font"')
        return fonts[n]
    for no, o in enumerate(g.get('kerja', []), 1):
        jenis = next((x for x in KUNCI if x in o), None)
        if not jenis:
            raise ValueError(f'langkah {no}: harus berisi hapus, tulis, atau busur')
        asing = set(o) - KUNCI[jenis]
        if asing:
            raise ValueError(f'langkah {no}: kunci tidak dikenal {sorted(asing)}')
        try:
            if jenis == 'hapus':
                opsi = {x: o[x] for x in ('cara', 'tinta', 'latar', 'ambang', 'lebar', 'kabur', 'tepi', 'poligon') if x in o}
                K = o['hapus']
                K = [K] if K and not isinstance(K[0], (list, tuple)) else K
                c = [hapus(A, b, **opsi) for b in K]
                if o.get('simpan') and c:
                    warna[o['simpan']] = c[0]
            elif jenis == 'tulis':
                opsi = {x: o[x] for x in KUNCI['tulis'] - {'tulis', 'kotak', 'font', 'tinggi', 'warna'} if x in o}
                s = tulis(A, o['kotak'], o['tulis'], fnt(o), o['tinggi'], w(o.get('warna')), **opsi)
                if s < .6:
                    kecil.append(f'{o["tulis"][:30]!r} mengecil jadi {s:.0%}')
            else:
                busur(A, o['busur'], fnt(o), o['tinggi'], w(o.get('warna')), o['pusat'], o['jari'], o['sudut'],
                      o.get('kanal', 'rgb'), o.get('pelat'))
        except (KeyError, TypeError) as e:
            raise ValueError(f'langkah {no}: isian kurang atau salah ({e})')
        except ValueError as e:
            raise ValueError(f'langkah {no}: {e}')
    simpan(np.ascontiguousarray(np.rot90(A, -(k // 90))), safe_join(dst, nama))
    return kecil


def terapkan(resep, src, dst, hanya=None):
    try:
        R = json.loads(Path(resep).read_text(encoding='utf-8'))
    except ValueError as e:
        die(f'RESEP.json tidak sah: {e}')
    src, dst = Path(src), Path(dst)
    if not src.is_dir():
        die(f'bukan folder: {src}')
    if is_inside(dst, src) and is_inside(src, dst):
        raise Bahaya('FOLDER_HASIL sama dengan FOLDER_PNG; PNG asli tidak boleh ditimpa')
    fonts = {}
    for n, p in R.get('font', {}).items():
        q = Path(p) if Path(p).is_absolute() else Path(resep).resolve().parent / p
        if not q.is_file():
            die(f'font "{n}" tidak ada: {q}')
        fonts[n] = q
    ok = gagal = 0
    for g in R.get('gambar', []):
        n = g.get('berkas', '?')
        if hanya and n not in hanya and Path(n).stem not in hanya:
            continue
        try:
            for c in _satu(g, fonts, src, dst):
                print(f'  [CEK] {n}: {c}')
            print(f'{n}: OK')
            ok += 1
        except (ValueError, FileNotFoundError, OSError) as e:
            print(f'[GAGAL] {n}: {e}')
            gagal += 1
    print(f'Selesai: {ok} gambar, {gagal} gagal. LIHAT hasilnya dengan pratinjau_grid.py sebelum dipasang.')
    if gagal or not ok:
        sys.exit(1)


def main():
    a = sys.argv[1:]
    if a[:1] == ['contoh'] and len(a) == 1:
        print(json.dumps(CONTOH, ensure_ascii=False, indent=2))
    elif a[:1] == ['terapkan'] and len(a) in (4, 6):
        hanya = None
        if len(a) == 6:
            if a[4] != '--hanya':
                die(__doc__)
            hanya = set(a[5].split(','))
        terapkan(a[1], a[2], a[3], hanya)
    elif a[:1] == ['relief'] and len(a) in (5, 7):
        if Path(a[4]).exists() and any(os.path.samefile(a[4], x) for x in a[1:4]):
            raise Bahaya('NORMAL_BARU sama dengan salah satu berkas sumber')
        kotak = None
        if len(a) == 7:
            if a[5] != '--kotak':
                die(__doc__)
            kotak = [tuple(int(v) for v in b.split(',')) for b in a[6].split(';')]
        N = buka(a[3])
        try:
            kx, ky = relief(buka(a[1])[..., 0], buka(a[2])[..., 0], N, kotak)
        except ValueError as e:
            die(str(e))
        simpan(N, a[4])
        print(f'OK: relief ditulis (kekuatan {kx:.1f} / {ky:.1f}) -> {a[4]}')
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
