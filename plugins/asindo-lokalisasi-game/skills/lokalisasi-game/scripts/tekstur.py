# -*- coding: utf-8 -*-
"""Tekstur Unity bertulisan: daftar, ambil (PNG), edit (pustaka Python), lalu tulis kembali.

Perintah CLI:
  list  FOLDER_DATA [--cari kata1,kata2]
        Daftar Texture2D di level*/sharedassets*/resources.assets (+ bundle di StreamingAssets).
  dump  FOLDER_DATA FOLDER_PNG --nama nama1,nama2 | --path FILE:path_id
        Simpan tekstur sebagai PNG bernama  <file>__<path_id>__<nama>.png
  build FOLDER_DATA FOLDER_PNG_EDIT FOLDER_KELUARAN [--inline]
        Encode ulang setiap PNG hasil edit (format & jumlah mip sama persis dengan aslinya) dan tulis:
        - default: di tempat ke SALINAN file .resS (offset & ukuran sama, file .assets tidak diubah)
        - --inline: data gambar disimpan di dalam file .assets/.bundle (dipakai bila tekstur tidak di .resS)
        Setelah itu hasil di-decode ulang dan dibandingkan dengan PNG (PSNR).
  Game yang semua datanya dikemas dalam satu data.unity3d juga didukung (tanpa --inline): <file> di nama PNG menjadi
  "data.unity3d%<bagian>", dan gambarnya diganti di tempat di dalam data.unity3d.

Pustaka (import tekstur as T) untuk skrip edit per game:
  A = T.load(png)                 -> array float32 RGBA
  T.save(A, png)
  T.erase(A, box, ...)            hapus tulisan, isi dari latar sekitar (tekstur kertas/kayu tetap natural)
  T.col_of(A, box, dark=True)     ambil warna tinta (gelap/terang) SEBELUM menghapus
  T.text(A, box, s, col, font)    tulis teks (multi-baris \\n) sebesar mungkin di kotak
  T.text_fit(A, box, s, col, font, mode='flip'|'rot90'|...)  teks dipas ke tinta (untuk rambu)
  T.swap2(A, box, warna_teks, warna_latar, baru, font)       ganti teks warna datar di latar datar
  T.fill_mask, T.dark_mask, T.red_mask, T.tilefill, T.para, T.line, T.hline, T.stamp
  T.set_font('kunci', 'path/font.ttf')  daftarkan font (atau berikan path langsung)
Koordinat kotak: (x0, y0, x1, y1) dalam piksel PNG (y ke bawah, seperti di editor gambar).
"""
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Bahaya, check_rel, copy_file, die, out_dir, run  # noqa: E402
import data_unity3d as D3  # noqa: E402
import unity_util as U  # noqa: E402

FONTS = {}
SUPPORTED = {1: 'Alpha8', 3: 'RGB24', 4: 'RGBA32', 5: 'ARGB32', 10: 'DXT1', 12: 'DXT5', 25: 'BC7'}


# ----------------------------------------------------------------- berkas PNG
def load(png):
    from PIL import Image
    return np.array(Image.open(png).convert('RGBA')).astype(np.float32)


def save(A, png):
    from PIL import Image
    Path(png).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(A, 0, 255).astype(np.uint8), 'RGBA').save(png)


# ----------------------------------------------------------------- font
def set_font(key, path):
    if not Path(path).is_file():
        raise FileNotFoundError(path)
    FONTS[key] = str(path)


def _font(f, px):
    from PIL import ImageFont
    path = FONTS.get(f, f)
    if not Path(path).is_file():
        raise FileNotFoundError(f'font tidak ada: {f} (daftarkan dengan set_font atau beri path .ttf/.otf)')
    return ImageFont.truetype(path, max(1, int(round(px))))


# ----------------------------------------------------------------- hapus tulisan
def _fill(A, mk, v, sig, noise, seed):
    """Isi A[mk] dari piksel sumber berbobot v (normalized convolution + noise sesuai tekstur sekitar)."""
    import cv2
    sub = A[..., :3]
    den = cv2.GaussianBlur(v, (0, 0), sig)
    den2 = cv2.GaussianBlur(v, (0, 0), sig * 4)
    bg = np.zeros_like(sub)
    for c in range(3):
        n1 = cv2.GaussianBlur(sub[..., c] * v, (0, 0), sig)
        n2 = cv2.GaussianBlur(sub[..., c] * v, (0, 0), sig * 4)
        w = np.clip(den / 0.2, 0, 1)
        bg[..., c] = n1 / np.maximum(den, 1e-4) * w + n2 / np.maximum(den2, 1e-4) * (1 - w)
    r = (sub - cv2.GaussianBlur(sub, (0, 0), 1.5))[v > 0]
    sd = 1.4826 * np.median(np.abs(r - np.median(r, 0)), 0) if len(r) > 50 else np.array([2, 2, 2], np.float32)
    rng = np.random.RandomState(seed)
    nz = cv2.GaussianBlur(rng.randn(*mk.shape).astype(np.float32), (0, 0), 0.7)
    nz /= nz.std() + 1e-6
    fill = bg + nz[..., None] * sd[None, None] * noise
    sub[mk] = fill[mk]
    A[..., :3] = sub


def fill_mask(A, mk, sig=3.0, noise=0.7, seed=0):
    """Isi piksel ber-mask dari semua piksel di luar mask (dipakai untuk dokumen/cap)."""
    _fill(A, mk, (~mk).astype(np.float32), sig, noise, seed)


def erase(A, box, tol=40, keycol=None, grow=1, sig=4.0, noise=0.6, only=None, seed=0):
    """Hapus tulisan di kotak: piksel yang jauh (> tol) dari warna latar (median kotak, atau keycol)
    diisi dari latar sekitarnya. only(sub)->mask bool untuk membatasi (mis. hanya piksel gelap)."""
    import cv2
    H, W = A.shape[:2]
    pad = 24
    x0, y0, x1, y1 = box
    xa, ya, xb, yb = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
    sub = A[ya:yb, xa:xb].copy()
    inb = np.zeros(sub.shape[:2], bool)
    inb[y0 - ya:y1 - ya, x0 - xa:x1 - xa] = True
    med = np.median(sub[..., :3][inb], 0) if keycol is None else np.array(keycol, np.float32)
    valid = np.sqrt(((sub[..., :3] - med) ** 2).sum(-1)) < tol
    mk = inb & ~valid
    if only is not None:
        mk &= only(sub[..., :3])
    if grow:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1,) * 2)
        mk = cv2.dilate(mk.astype(np.uint8), k).astype(bool) & inb
    _fill(sub, mk, (valid & ~mk).astype(np.float32), sig, noise, seed)
    A[ya:yb, xa:xb] = sub


def dark_mask(A, thr=45, k=31):
    """Piksel yang lebih gelap dari latar lokal (median blur) sebesar thr -> tinta di kertas."""
    import cv2
    L = A[..., :3].mean(-1)
    bg = cv2.medianBlur(np.clip(L, 0, 255).astype(np.uint8), k).astype(np.float32)
    return (bg - L) > thr


def red_mask(A):
    return (A[..., 0] - A[..., 2] > 50) & (A[..., 0] - A[..., 1] > 40)


def tilefill(A, box, src_box, mask=None):
    """Isi kotak dengan pola dari src_box (diulang), mis. pita LCD bertitik."""
    x0, y0, x1, y1 = box
    sx0, sy0, sx1, sy1 = src_box
    P = A[sy0:sy1, sx0:sx1].copy()
    ph, pw = P.shape[:2]
    reps = np.tile(P, ((y1 - y0) // ph + 2, (x1 - x0) // pw + 2, 1))
    oy, ox = (y0 - sy0) % ph, (x0 - sx0) % pw
    T = reps[oy:oy + y1 - y0, ox:ox + x1 - x0]
    if mask is None:
        A[y0:y1, x0:x1] = T
    else:
        A[y0:y1, x0:x1][mask] = T[mask]


def col_of(A, box, dark=True, pct=6):
    """Warna tinta: median piksel tergelap (dark=True) / terterang pct persen di kotak."""
    x0, y0, x1, y1 = box
    s = A[y0:y1, x0:x1, :3].reshape(-1, 3)
    L = s @ np.array([.299, .587, .114])
    sel = s[L <= np.percentile(L, pct)] if dark else s[L >= np.percentile(L, 100 - pct)]
    return tuple(float(v) for v in np.median(sel, 0))


# ----------------------------------------------------------------- tulis teks
def text(A, box, s, col, font, maxpx=40, align='center', valign='center', lh=1.18, px=None, rot=0, alpha=1.0, track=0):
    """Tulis teks (baris dipisah \\n, tanpa wrap otomatis) sebesar mungkin di kotak (<= maxpx), 4x supersampling."""
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    lines = s.split('\n')
    if px is None:
        f1 = _font(font, 100)
        wmax = max(f1.getlength(l) + track * max(0, len(l) - 1) for l in lines) / 100
        asc, desc = f1.getmetrics()
        px = min(maxpx, (bw - 2) / max(wmax, 1e-3), bh / ((asc + desc) / 100 + (len(lines) - 1) * lh))
    S = 4
    f = _font(font, px * S)
    asc, desc = f.getmetrics()
    step = px * lh * S
    tot = (asc + desc) + step * (len(lines) - 1)
    L = Image.new('L', (bw * S, bh * S), 0)
    d = ImageDraw.Draw(L)
    ty = {'top': 0, 'center': (bh * S - tot) / 2, 'bottom': bh * S - tot}[valign]
    for i, l in enumerate(lines):
        lw = f.getlength(l) + track * S * max(0, len(l) - 1)
        tx = {'left': 0, 'center': (bw * S - lw) / 2, 'right': bw * S - lw}[align]
        if track:
            for ch in l:
                d.text((tx, ty + i * step), ch, font=f, fill=255)
                tx += f.getlength(ch) + track * S
        else:
            d.text((tx, ty + i * step), l, font=f, fill=255)
    if rot:
        L = L.rotate(rot, resample=Image.BICUBIC, center=(bw * S / 2, bh * S / 2))
    a = np.array(L.resize((bw, bh), Image.LANCZOS)).astype(np.float32) / 255 * alpha
    sub = A[y0:y1, x0:x1, :3]
    A[y0:y1, x0:x1, :3] = sub * (1 - a[..., None]) + np.array(col, np.float32) * a[..., None]
    return px


def text_alpha(A, box, s, font, maxpx=200, col=(255, 255, 255), **kw):
    """Untuk tekstur transparan (papan nama): teks ditulis ke kanal alpha."""
    tmp = np.zeros_like(A)
    used = text(tmp, box, s, (255, 255, 255), font, maxpx, **kw)
    a = tmp[..., 0]
    A[..., 3] = np.maximum(A[..., 3], a)
    A[a > 0, :3] = np.array(col, np.float32)
    return used


def ink_mask(s, font, h_px=200, lh=1.0, align='center', track=0):
    from PIL import Image, ImageDraw
    f = _font(font, h_px)
    lines = s.split('\n')
    asc, desc = f.getmetrics()
    step = int(h_px * lh)
    W = int(max(f.getlength(l) + track * max(0, len(l) - 1) for l in lines)) + 40
    H = step * (len(lines) - 1) + asc + desc + 40
    L = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(L)
    for i, l in enumerate(lines):
        lw = f.getlength(l) + track * max(0, len(l) - 1)
        tx = {'left': 20, 'center': (W - lw) / 2, 'right': W - 20 - lw}[align]
        if track:
            for ch in l:
                d.text((tx, 20 + i * step), ch, font=f, fill=255)
                tx += f.getlength(ch) + track
        else:
            d.text((tx, 20 + i * step), l, font=f, fill=255)
    return L.crop(L.getbbox())


def text_fit(A, box, s, col, font, lh=1.0, mode='', align='center', stretch=1.0, alpha=1.0, track=0):
    """Teks sebesar mungkin (diukur dari tinta) di kotak. mode: '' | 'flip' (terbalik vertikal)
    | 'rot90' (diputar 90 derajat berlawanan jarum jam) | 'rot180'. stretch>1 = boleh dipadatkan horizontal."""
    from PIL import Image
    m = ink_mask(s, font, 200, lh, align, track)
    if mode == 'flip':
        m = m.transpose(Image.FLIP_TOP_BOTTOM)
    elif mode == 'rot90':
        m = m.transpose(Image.ROTATE_90)
    elif mode == 'rot180':
        m = m.transpose(Image.ROTATE_180)
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    mw, mh = m.size
    if mode in ('', 'flip', 'rot180'):
        sc = min(bh / mh, bw / mw * stretch)
        tw, th = min(bw, int(mw * sc)), int(mh * sc)
    else:
        sc = min(bw / mw, bh / mh * stretch)
        tw, th = int(mw * sc), min(bh, int(mh * sc))
    tw, th = max(1, tw), max(1, th)
    a = np.array(m.resize((tw, th), Image.LANCZOS)).astype(np.float32) / 255 * alpha
    ox, oy = x0 + (bw - tw) // 2, y0 + (bh - th) // 2
    sub = A[oy:oy + th, ox:ox + tw, :3]
    A[oy:oy + th, ox:ox + tw, :3] = sub * (1 - a[..., None]) + np.array(col, np.float32) * a[..., None]
    return (ox, oy, ox + tw, oy + th)


def glyphs(A, box, txtcol, bgcol, minarea=4):
    """Mask huruf (warna teks) di kotak; komponen yang menyentuh tepi kotak (bingkai) dibuang."""
    import cv2
    x0, y0, x1, y1 = box
    sub = A[y0:y1, x0:x1, :3]
    tc, bc = np.array(txtcol, np.float32), np.array(bgcol, np.float32)
    thr = 0.3 * np.sqrt(((tc - bc) ** 2).sum())
    m = (np.sqrt(((sub - bc) ** 2).sum(-1)) > thr).astype(np.uint8)
    k, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros(k, bool)
    for i in range(1, k):
        x, y, w, h, ar = st[i]
        if ar >= minarea and x > 0 and y > 0 and x + w < m.shape[1] and y + h < m.shape[0]:
            keep[i] = True
    return keep[lab]


def swap2(A, box, txtcol, bgcol, new, font, mode='', pad=2, lh=1.0, grow=2, stretch=1.0, fit=None, align='center'):
    """Rambu/papan warna datar: hapus huruf lama (warna txtcol di atas bgcol) lalu tulis 'new' di posisi yang sama."""
    import cv2
    g = glyphs(A, box, txtcol, bgcol)
    if not g.any():
        raise ValueError(f'tidak ada huruf terdeteksi di kotak {box}')
    ys, xs = np.where(g)
    x0, y0 = box[:2]
    bb = (x0 + xs.min(), y0 + ys.min(), x0 + xs.max() + 1, y0 + ys.max() + 1)
    gd = cv2.dilate(g.astype(np.uint8), np.ones((2 * grow + 1,) * 2, np.uint8)).astype(bool)
    sub = A[box[1]:box[3], box[0]:box[2], :3]
    sub[gd] = np.array(bgcol, np.float32)
    text_fit(A, fit or (bb[0] - pad, bb[1] - pad, bb[2] + pad, bb[3] + pad), new, txtcol, font, lh, mode, align, stretch)
    return bb


def wrap(s, font, px, width):
    f = _font(font, px)
    out = []
    for para_ in s.split('\n'):
        cur = ''
        for w in para_.split(' '):
            t = (cur + ' ' + w).strip()
            if f.getlength(t) <= width or not cur:
                cur = t
            else:
                out.append(cur)
                cur = w
        out.append(cur)
    return out


def line(A, x, ink_top, s, col, font, px):
    """Satu baris rata kiri; ink_top = posisi atas huruf kapital (mudah diukur dari gambar asli)."""
    f = _font(font, px)
    top = int(round(ink_top - _font(font, px * 4).getbbox('H')[1] / 4))
    asc, desc = f.getmetrics()
    x1 = min(A.shape[1], x + int(f.getlength(s)) + 8)
    text(A, (x, top, x1, top + int(asc + desc + 2)), s, col, font, px=px, align='left', valign='top')
    return f.getlength(s)


def para(A, x, ink_top, width, s, col, font, px, step):
    """Paragraf dengan wrap otomatis; kembalikan ink_top baris berikutnya."""
    ls = wrap(s, font, px, width)
    for i, l in enumerate(ls):
        line(A, x, ink_top + i * step, l, col, font, px)
    return ink_top + len(ls) * step


def hline(A, x0, x1, y, col, th=2, alpha=0.85):
    A[y:y + th, x0:x1, :3] = A[y:y + th, x0:x1, :3] * (1 - alpha) + np.array(col, np.float32) * alpha


def stamp(A, outer, word, font, th=3):
    """Gambar ulang cap merah (mis. RAHASIA): hapus cap lama di kotak, gambar bingkai + kata baru."""
    import cv2
    x0, y0, x1, y1 = outer
    sub = A[y0:y1, x0:x1]
    px_ = sub[..., :3][red_mask(sub)]
    if len(px_) < 20:
        raise ValueError('cap merah tidak terdeteksi')
    Lp = px_.mean(1)
    red = tuple(np.median(px_[Lp <= np.percentile(Lp, 40)], 0))
    mk = np.zeros(A.shape[:2], bool)
    mk[y0:y1, x0:x1] = (sub[..., 0] - sub[..., 2]) > 14
    mk = cv2.dilate(mk.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    fill_mask(A, mk, sig=3.0, noise=0.8)
    ys, xs = np.where(mk[y0:y1, x0:x1])
    bx0, by0, bx1, by1 = x0 + xs.min() + 2, y0 + ys.min() + 2, x0 + xs.max() - 2, y0 + ys.max() - 2
    for (a0, b0, a1, b1) in [(bx0, by0, bx1, by0 + th), (bx0, by1 - th, bx1, by1), (bx0, by0, bx0 + th, by1), (bx1 - th, by0, bx1, by1)]:
        A[b0:b1, a0:a1, :3] = A[b0:b1, a0:a1, :3] * 0.15 + np.array(red, np.float32) * 0.85
    text_fit(A, (bx0 + 3 * th + 6, by0 + 2 * th + 2, bx1 - 3 * th - 6, by1 - 2 * th - 2), word, red, font, alpha=0.88)


# ----------------------------------------------------------------- encode
def _enc(rgba, w, h, fmt):
    import etcpak
    raw = np.ascontiguousarray(rgba).tobytes()
    if fmt == 25:
        return etcpak.compress_bc7(raw, w, h, None)
    if fmt == 10:
        return etcpak.compress_bc1(raw, w, h)
    if fmt == 12:
        return etcpak.compress_bc3(raw, w, h)
    if fmt == 4:
        return raw
    if fmt == 5:
        return np.ascontiguousarray(rgba[..., [3, 0, 1, 2]]).tobytes()
    if fmt == 3:
        return np.ascontiguousarray(rgba[..., :3]).tobytes()
    if fmt == 1:
        return np.ascontiguousarray(rgba[..., 3]).tobytes()
    raise ValueError(f'format {fmt} belum didukung')


def encode_mips(im, fmt, mips):
    """Encode PIL Image (orientasi PNG) ke data tekstur Unity (bawah-ke-atas) lengkap dengan mipmap."""
    from PIL import Image
    im = im.transpose(Image.FLIP_TOP_BOTTOM).convert('RGBA')
    w, h = im.size
    out = b''
    for i in range(max(1, mips)):
        mw, mh = max(1, w >> i), max(1, h >> i)
        m = im if i == 0 else im.resize((mw, mh), Image.BOX)
        if fmt in (10, 12, 25):
            pw, ph = (mw + 3) // 4 * 4, (mh + 3) // 4 * 4
            if (pw, ph) != (mw, mh):
                c = Image.new('RGBA', (pw, ph))
                c.paste(m, (0, 0))
                m = c
        out += _enc(np.array(m), m.size[0], m.size[1], fmt)
    return out


# ----------------------------------------------------------------- CLI
def data_files(data_dir):
    d = Path(data_dir)
    fs = list(d.glob('level*')) + list(d.glob('sharedassets*.assets')) + list(d.glob('resources.assets'))
    if not fs and (d / 'data.unity3d').is_file():                # semua data dikemas dalam satu file
        fs = [d / 'data.unity3d']
    fs += list((d / 'StreamingAssets').rglob('*.bundle')) if (d / 'StreamingAssets').exists() else []
    if not fs:
        die(f'{d}: tidak ada file data Unity di sini. Arahkan ke folder <Game>_Data.')
    return sorted(f for f in fs if f.is_file() and f.suffix not in ('.resS', '.resource'))


def bagian(env, f, rel):
    """(alamat, SerializedFile) tiap bagian satu file. Alamat = path file relatif; untuk data.unity3d ditambah nama bagiannya,
    karena path_id hanya unik di dalam satu bagian."""
    S = U.bagian(env, f)
    pecah = f.name == 'data.unity3d'
    return [(f'{rel}/{nm}' if pecah else rel, sf) for nm, sf in S.items()]


def asal(data_dir, rel):
    """File di disk untuk satu alamat <file>[/<bagian>]."""
    p = data_dir / rel
    while p != data_dir:
        if p.is_file():
            return p
        p = p.parent
    die(f'{rel}: tidak ada di {data_dir}')


def png_name(rel, pid, name):
    import re
    safe = re.sub(r'[^A-Za-z0-9._ -]+', '_', name)[:80]
    return f"{rel.replace('/', '%')}__{pid}__{safe}.png"


def parse_png(fn):
    parts = fn[:-4].split('__', 2)
    if len(parts) != 3:
        raise Bahaya(f'nama PNG tidak sesuai pola <file>__<path_id>__<nama>.png: {fn}')
    return check_rel(parts[0].replace('%', '/')), int(parts[1]), parts[2]


def cmd_list(data_dir, words):
    for f in data_files(data_dir):
        try:
            env = U.load(f)
        except Exception as e:
            print(f'[LEWAT] {f.name}: {e}')
            continue
        for rel, sf in bagian(env, f, f.relative_to(data_dir).as_posix()):
            for o in sf.objects.values():
                if o.type.name != 'Texture2D':
                    continue
                n = U.name_of(o)
                if words and not any(w.lower() in n.lower() for w in words):
                    continue
                d = o.read()
                loc = 'resS' if d.m_StreamData and d.m_StreamData.size else 'inline'
                fm = int(d.m_TextureFormat)
                print(f'{rel:45s} {o.path_id:>22} {n[:40]:40s} {d.m_Width}x{d.m_Height} {SUPPORTED.get(fm, f"fmt{fm}!")} mip{d.m_MipCount} {loc}')


def cmd_dump(data_dir, out, names, paths):
    od = out_dir(out, not_inside=[data_dir])
    n = 0
    for f in data_files(data_dir):
        rel = f.relative_to(data_dir).as_posix()
        if not names and not any(p.split(':')[0] == rel or p.startswith(rel + '/') for p in paths):
            continue
        env = U.load(f)
        for rel, sf in bagian(env, f, rel):
            want_pid = {int(p.split(':')[1]) for p in paths if p.split(':')[0] == rel}
            for o in sf.objects.values():
                if o.type.name != 'Texture2D':
                    continue
                nm = U.name_of(o)
                if nm in names or o.path_id in want_pid:
                    o.read().image.save(od / png_name(rel, o.path_id, nm))
                    n += 1
    print(f'{n} PNG -> {od}')


def psnr(a, b):
    mse = ((a.astype(np.float64) - b.astype(np.float64)) ** 2).mean()
    return 99.0 if mse < 1e-9 else 10 * np.log10(255 ** 2 / mse)


def cmd_build(data_dir, png_dir, out, inline):
    from PIL import Image
    from UnityPy.export.Texture2DConverter import parse_image_data
    data_dir, od = Path(data_dir), out_dir(out, not_inside=[data_dir])
    jobs = {}
    for p in sorted(Path(png_dir).glob('*.png')):
        rel, pid, name = parse_png(p.name)
        jobs.setdefault(rel, []).append((pid, p))
    per = {}
    for rel, items in jobs.items():                              # satu data.unity3d bisa berisi banyak bagian
        per.setdefault(asal(data_dir, rel), []).extend((rel, pid, png) for pid, png in items)
    for src, items in per.items():
        rel_src = src.relative_to(data_dir).as_posix()
        env = U.load(src)
        S = dict(bagian(env, src, rel_src))
        semua = {o.path_id: o for o in env.objects}
        sebelum, berubah, ress = None, {}, {}
        for rel, pid, png in items:
            if rel != rel_src and rel not in S:
                die(f'{rel}: bagian itu tidak ada di {rel_src}')
            o = (semua if rel == rel_src else S[rel].objects).get(pid)
            if o is None or o.type.name != 'Texture2D':
                die(f'{rel}: path_id {pid} bukan Texture2D')
            d = o.read()
            fmt = int(d.m_TextureFormat)
            if fmt not in SUPPORTED:
                die(f'{png.name}: format {fmt} belum didukung (crunched/ETC/ASTC?)')
            im = Image.open(png).convert('RGBA')
            if im.size != (d.m_Width, d.m_Height):
                die(f'{png.name}: ukuran PNG {im.size} beda dengan tekstur {(d.m_Width, d.m_Height)}')
            data = encode_mips(im, fmt, d.m_MipCount)
            sd = d.m_StreamData
            in_ress = sd is not None and sd.size and sd.path
            dalam = env.file.files if rel != rel_src else {}     # .resS yang ikut dikemas di dalam data.unity3d
            nm = next((k for k in (sd.path, Path(sd.path).name) if k in dalam), None) if in_ress else None
            if sebelum is None and (nm or inline or not in_ress):
                sebelum = U.sidik(env, src)
            if nm and not inline:
                if len(data) != sd.size:
                    die(f'{png.name}: ukuran data {len(data)} != {sd.size} (format/mip tidak cocok)')
                ress.setdefault(nm, []).append((sd.offset, data))
            elif in_ress and not inline:
                if sd.path.startswith('archive:'):
                    die(f'{png.name}: tekstur ada di dalam bundle; pakai --inline')
                rp = check_rel(sd.path)
                dst = od / Path(rel_src).parent / rp
                if not dst.exists():
                    copy_file(src.parent / rp, dst)
                if len(data) != sd.size:
                    die(f'{png.name}: ukuran data {len(data)} != {sd.size} (format/mip tidak cocok)')
                with open(dst, 'r+b') as fh:
                    fh.seek(sd.offset)
                    fh.write(data)
            else:
                exp = sd.size if in_ress else len(d.image_data)
                if len(data) != exp:
                    die(f'{png.name}: ukuran data {len(data)} != {exp}')
                d.image_data = data
                if in_ress:
                    sd.offset, sd.size, sd.path = 0, 0, ''
                d.save()
                berubah[next(n for n, sf in U.bagian(env, src).items() if sf is o.assets_file), pid] = o.data
            # verifikasi: decode ulang mip 0 dan bandingkan dengan PNG
            dec = parse_image_data(data, d.m_Width, d.m_Height, fmt, o.assets_file.version, o.assets_file.target_platform)
            ps = psnr(np.array(dec.convert('RGBA'))[..., :3], np.array(im)[..., :3])
            print(f'{rel} {pid} {png.name[:50]:50s} PSNR {ps:5.1f}' + ('  <- RENDAH, cek!' if ps < 28 else ''))
        if berubah or ress:
            for nm, L in ress.items():
                berubah[nm, None] = D3.tambal(env, nm, L)
            dst = od / rel_src
            U.save(env, src, dst)
            del env, S, semua, o, d
            salah = U.periksa_hasil(dst, src, sebelum, berubah)
            if salah:
                os.unlink(dst)
                die(f'{rel_src}: verifikasi gagal pada {salah[:5]}, tidak ada file yang ditulis')
    print(f'Selesai -> {od}')


def main():
    a = sys.argv[1:]

    def opt(k):
        if k in a:
            i = a.index(k)
            v = a[i + 1]
            del a[i:i + 2]
            return v
        return None
    inline = '--inline' in a
    if inline:
        a.remove('--inline')
    cari = opt('--cari')
    nama = opt('--nama')
    path = opt('--path')
    if len(a) == 2 and a[0] == 'list':
        cmd_list(a[1], [w for w in (cari or '').split(',') if w])
    elif len(a) == 3 and a[0] == 'dump' and (nama or path):
        cmd_dump(a[1], a[2], set((nama or '').split(',')) - {''}, [p for p in (path or '').split(',') if p])
    elif len(a) == 4 and a[0] == 'build':
        cmd_build(a[1], a[2], a[3], inline)
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
