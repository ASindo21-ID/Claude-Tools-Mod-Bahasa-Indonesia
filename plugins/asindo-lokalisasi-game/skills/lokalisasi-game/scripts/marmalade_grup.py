# -*- coding: utf-8 -*-
"""Tekstur & sprite di file resource Marmalade SDK (*.group.bin): daftar, ekspor PNG, pasang kembali.

Pemakaian:
  python3 -I marmalade_grup.py list   FILE.group.bin | FOLDER
  python3 -I marmalade_grup.py dump   FILE.group.bin FOLDER_PNG
  python3 -I marmalade_grup.py sprite FILE.group.bin [FOLDER_GUI]
  python3 -I marmalade_grup.py build  FILE.group.bin FOLDER_PNG_EDIT KELUARAN.group.bin
  python3 -I marmalade_grup.py font   FILE.group.bin FOLDER_KELUAR

- list   : semua tekstur (hash nama, format, ukuran). Yang didukung: RGBA 8888 dan RGB 888 tanpa
           kompresi (format 0x0e / 0x0a). Format lain hanya ditampilkan.
- dump   : PNG bernama <Grup>_<hash>.png. Edit salinannya, simpan dengan NAMA YANG SAMA ke folder lain.
- sprite : daftar potongan sprite di atlas (hash, x, y, lebar, tinggi). Kalau FOLDER_GUI diberikan,
           nama sprite (SpriteSheetIndexID di .mogui) dicocokkan dengan hash-nya.
- build  : menimpa piksel tekstur yang PNG-nya ada di FOLDER_PNG_EDIT (ukuran harus sama).
           Ukuran file tidak berubah; diverifikasi bahwa HANYA byte piksel tekstur itu yang berbeda.
- font   : mengekspor font TTF/OTF yang ditanam (untuk cek cakupan huruf; font berlisensi, JANGAN
           dibagikan) + daftar nama font dan ukurannya.

Nama resource di Marmalade disimpan sebagai hash (IwHashString); fungsi hash_nama() di bawah.
"""
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Bahaya, atomic_write, die, out_dir, run  # noqa: E402

K_TEKSTUR = 0x3521F539      # hash "CIwTexture"
K_ATLAS = 0x8FC7C1D8        # atlas sprite (potongan di dalam tekstur)
K_TTF = 0xC084661D          # berkas font TTF/OTF
K_FONT = 0xA68776BE         # CIwGxFont (nama + ukuran -> TTF)
FORMAT = {0x0E: ('RGBA', 4), 0x0A: ('RGB', 3)}
HDR = 35                    # ukuran(4) + hash(4) + 27 byte header tekstur


def hash_nama(s):
    """IwHashString: djb2 (h*33 + c), huruf besar dianggap huruf kecil."""
    h = 5381
    for c in s.encode('utf-8'):
        if 65 <= c <= 90:
            c += 32
        h = (h * 33 + c) & 0xFFFFFFFF
    return h


class Grup:
    def __init__(self, path):
        self.path = Path(path)
        d = self.data = self.path.read_bytes()
        if not d or d[0] != 0x3D:
            raise Bahaya(f'{path}: bukan file resource Marmalade (byte awal bukan 0x3D)')
        p = 6
        _h, sz = struct.unpack_from('<II', d, p)
        self.nama = d[p + 8:p + sz].split(b'\0')[0].decode('latin-1')
        p += sz + 4
        q = p + 8
        ncls, = struct.unpack_from('<I', d, q)
        q += 4
        self.res = []       # (kelas, offset, ukuran, hash)
        for _ in range(ncls):
            kelas, cnt = struct.unpack_from('<II', d, q)
            q += 10
            for _ in range(cnt):
                rs, rh = struct.unpack_from('<II', d, q)
                if rs < 8 or q + rs > len(d):
                    raise Bahaya(f'{path}: struktur resource tidak dikenal di offset {q}')
                self.res.append((kelas, q, rs, rh))
                q += rs

    def tekstur(self):
        out = []
        for kelas, q, rs, rh in self.res:
            if kelas != K_TEKSTUR:
                continue
            hd = self.data[q + 8:q + HDR]
            fmt = hd[14]
            _fl, w, h, pitch = struct.unpack_from('<HHHH', hd, 15)
            mode, bpp = FORMAT.get(fmt, (None, 0))
            ok = bool(mode) and pitch >= w * bpp and rs == HDR + pitch * h + 1
            out.append({'hash': rh, 'fmt': fmt, 'w': w, 'h': h, 'pitch': pitch, 'mode': mode, 'bpp': bpp,
                        'data': q + HDR, 'ok': ok})
        return out

    def sprite(self):
        out = []
        for kelas, q, rs, rh in self.res:
            if kelas != K_ATLAS:
                continue
            b = self.data[q + 8:q + rs]
            e = b.index(b'\0')
            n, = struct.unpack_from('<I', b, e + 1)
            p = e + 5
            if (len(b) - p) // max(n, 1) < 12:
                continue
            langkah = (len(b) - p) // n
            for i in range(n):
                h, x, y, w, t = struct.unpack_from('<IHHHH', b, p + i * langkah)
                out.append((h, x, y, w, t))
        return out


def png_dari(g, t):
    from PIL import Image
    d = g.data
    if t['pitch'] == t['w'] * t['bpp']:
        raw = d[t['data']:t['data'] + t['pitch'] * t['h']]
    else:
        raw = b''.join(d[t['data'] + r * t['pitch']:t['data'] + r * t['pitch'] + t['w'] * t['bpp']]
                       for r in range(t['h']))
    return Image.frombytes(t['mode'], (t['w'], t['h']), raw)


def cmd_list(a):
    p = Path(a[0])
    files = sorted(p.rglob('*.group.bin')) if p.is_dir() else [p]
    for f in files:
        try:
            g = Grup(f)
        except Bahaya as e:
            print(f'{f}: {e}')
            continue
        for t in g.tekstur():
            ket = t['mode'] if t['ok'] else f'format {t["fmt"]:#04x} (belum didukung)'
            print(f'{f.name:34} {g.nama}_{t["hash"]:08x}  {t["w"]}x{t["h"]}  {ket}')


def cmd_dump(a):
    g = Grup(a[0])
    out = out_dir(a[1])
    n = 0
    for t in g.tekstur():
        if not t['ok']:
            print(f'  lewati {t["hash"]:08x}: format {t["fmt"]:#04x} belum didukung')
            continue
        png_dari(g, t).save(out / f'{g.nama}_{t["hash"]:08x}.png')
        n += 1
    print(f'{n} tekstur -> {out}')


def cmd_sprite(a):
    g = Grup(a[0])
    nama = {}
    if len(a) > 1:
        import re
        for p in Path(a[1]).rglob('*.mogui'):
            for m in re.findall(r'SpriteSheetIndexID\s*=\s*([^;\r\n]+)', p.read_text('utf-8', 'replace')):
                nama[hash_nama(m.strip())] = m.strip()
    for h, x, y, w, t in sorted(g.sprite(), key=lambda s: (s[2], s[1])):
        print(f'{h:08x}  x={x:<5} y={y:<5} {w}x{t}  {nama.get(h, "")}')


def cmd_build(a):
    import numpy as np
    from PIL import Image
    src, edit, dst = a
    if os.path.abspath(src) == os.path.abspath(dst):
        raise Bahaya('keluaran tidak boleh menimpa file asli')
    g = Grup(src)
    buf = bytearray(g.data)
    boleh = np.zeros(len(buf), dtype=bool)
    n = 0
    for t in g.tekstur():
        f = Path(edit) / f'{g.nama}_{t["hash"]:08x}.png'
        if not f.exists():
            continue
        if not t['ok']:
            raise Bahaya(f'{f.name}: format tekstur {t["fmt"]:#04x} belum didukung')
        im = Image.open(f)
        if im.size != (t['w'], t['h']):
            raise Bahaya(f'{f.name}: ukuran {im.size} != tekstur {(t["w"], t["h"])}')
        baru = np.asarray(im.convert(t['mode']), dtype=np.uint8)
        lama = np.asarray(png_dari(g, t), dtype=np.uint8)
        beda = int((baru != lama).any(axis=2).sum())
        mse = float(((baru.astype(np.float64) - lama) ** 2).mean())
        psnr = 99.0 if mse == 0 else 10 * np.log10(255 ** 2 / mse)
        for r in range(t['h']):
            o = t['data'] + r * t['pitch']
            buf[o:o + t['w'] * t['bpp']] = baru[r].tobytes()
            boleh[o:o + t['w'] * t['bpp']] = True
        n += 1
        print(f'  {f.name}: {beda} piksel berubah ({100 * beda / (t["w"] * t["h"]):.2f}%), PSNR {psnr:.1f} dB')
    if not n:
        raise Bahaya('tidak ada PNG yang cocok dengan tekstur di file ini (nama harus <Grup>_<hash>.png)')
    hasil = bytes(buf)
    lama_b = np.frombuffer(g.data, dtype=np.uint8)
    baru_b = np.frombuffer(hasil, dtype=np.uint8)
    if len(hasil) != len(g.data) or bool(((lama_b != baru_b) & ~boleh).any()):
        raise Bahaya('verifikasi gagal: ada byte di luar piksel tekstur yang berubah')
    atomic_write(dst, hasil)
    cek = Grup(dst)
    if [(r[0], r[2], r[3]) for r in cek.res] != [(r[0], r[2], r[3]) for r in g.res]:
        raise Bahaya('verifikasi gagal: struktur resource berubah')
    print(f'VERIFIKASI OK: {n} tekstur diganti, ukuran file tetap {len(hasil)} byte, '
          f'byte di luar piksel identik. Hasil: {dst}')


def cmd_font(a):
    g = Grup(a[0])
    out = out_dir(a[1])
    ttf = {}
    for kelas, q, rs, rh in g.res:
        if kelas == K_TTF:
            b = g.data[q + 8:q + rs]
            n, = struct.unpack_from('<I', b, 2)
            ext = 'otf' if b[6:10] == b'OTTO' else 'ttf'
            atomic_write(out / f'{rh:08x}.{ext}', b[6:6 + n])
            ttf[rh] = f'{rh:08x}.{ext}'
    for kelas, q, rs, rh in g.res:
        if kelas == K_FONT:
            b = g.data[q + 8:q + rs]
            t, uk = struct.unpack_from('<II', b, 1)
            print(f'font {rh:08x}: ukuran {uk:>3} -> {ttf.get(t, f"{t:08x} (di grup lain)")}')
    print(f'{len(ttf)} berkas font -> {out}  (cocokkan nama: hash_nama("NamaFont") = hash di atas)')


def main():
    a = sys.argv[1:]
    tabel = {'list': (cmd_list, (1,)), 'dump': (cmd_dump, (2,)), 'sprite': (cmd_sprite, (1, 2)),
             'build': (cmd_build, (3,)), 'font': (cmd_font, (2,))}
    if not a or a[0] not in tabel or len(a) - 1 not in tabel[a[0]][1]:
        die(__doc__)
    tabel[a[0]][0](a[1:])


if __name__ == '__main__':
    run(main)
