# -*- coding: utf-8 -*-
"""Baca arsip ZIP yang dipecah gaya WinZip/WinRAR (.z01, .z02, ... + .zip), tanpa menggabungkan dulu.

Pemakaian:
  python3 -I zip_pecah.py list    ARSIP.zip [--cocok REGEX]
  python3 -I zip_pecah.py ekstrak ARSIP.zip FOLDER_KELUARAN [--cocok REGEX]

- ARSIP.zip adalah bagian TERAKHIR (yang berakhiran .zip). Bagian .z01 dst. harus satu folder dengannya.
- Hemat disk: isi langsung diambil dari bagian-bagiannya. Arsip 23 GB tidak perlu digabung dulu.
- --cocok REGEX  hanya ambil file yang namanya cocok, misalnya --cocok "/data/[^/]*$"
- Setiap file dicek ukuran dan CRC32-nya. Nama berbahaya (absolut, "..", symlink) ditolak.
- File yang sudah ada di folder keluaran tidak ditimpa.
- Mendukung ZIP64. Arsip terenkripsi tidak didukung.

Catatan: .zip.001/.zip.002 (pecahan 7-Zip) beda format; pakai ekstrak_aman.py.
"""
import bisect
import os
import re
import shutil
import stat
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Bahaya, check_rel, die, run, safe_join  # noqa: E402

BLOK = 1 << 22


def bagian_dari(arsip):
    """Kembalikan daftar bagian berurutan (.z01, .z02, ..., .zip). [] kalau bukan arsip terpecah."""
    arsip = Path(arsip)
    if arsip.suffix.lower() != '.zip':
        return []
    # Situs/aplikasi sering menambah _1 atau (1) di nama file kiriman, jadi sufiks itu ditoleransi.
    buntut = r'(?:_\d{1,2}| ?\(\d{1,2}\))'
    ada = {}
    for inti in dict.fromkeys([arsip.stem, re.sub(buntut + '$', '', arsip.stem)]):
        rx = re.compile('^' + re.escape(inti) + buntut + r'?\.z(\d{2,3})$', re.I)
        for f in arsip.parent.iterdir():
            m = rx.match(f.name)
            if m and f.is_file():
                n = int(m.group(1))
                if n in ada:
                    raise Bahaya(f'bagian .z{n:02d} ada dua: {ada[n].name} dan {f.name}. Sisakan satu saja.')
                ada[n] = f
        if ada:
            break
    if not ada:
        return []
    hilang = [n for n in range(1, max(ada) + 1) if n not in ada]
    if hilang:
        raise Bahaya('bagian belum lengkap, yang hilang: ' + ', '.join(f'.z{n:02d}' for n in hilang) +
                     '. Tunggu semua bagian terkirim.')
    return [ada[n] for n in range(1, max(ada) + 1)] + [arsip]


class ZipPecah:
    """Arsip ZIP multi-disk. Atribut .isi: list dict(nama, ukuran, csize, crc, metode, disk, offset, attr)."""

    def __init__(self, bagian):
        self.f = [open(p, 'rb') for p in bagian]
        self.uk = [os.path.getsize(p) for p in bagian]
        self.awal = [0]
        for u in self.uk:
            self.awal.append(self.awal[-1] + u)
        self.total = self.awal[-1]
        self._baca_direktori()

    def close(self):
        for f in self.f:
            f.close()

    def baca(self, off, n):
        out = []
        while n > 0 and off < self.total:
            i = bisect.bisect_right(self.awal, off) - 1
            r = off - self.awal[i]
            k = min(n, self.uk[i] - r)
            self.f[i].seek(r)
            out.append(self.f[i].read(k))
            off += k
            n -= k
        return b''.join(out)

    def _posisi(self, disk, off):
        if disk >= len(self.f):
            raise Bahaya(f'arsip menunjuk bagian ke-{disk + 1}, padahal hanya ada {len(self.f)} bagian')
        return self.awal[disk] + off

    def _baca_direktori(self):
        basis = max(0, self.total - 66000)
        ekor = self.baca(basis, 66000)
        e = ekor.rfind(b'PK\x05\x06')
        if e < 0:
            raise Bahaya('akhir arsip ZIP tidak ditemukan (bagian .zip terakhir rusak atau salah file)')
        disk, cdisk, _, n, cs, co = struct.unpack_from('<HHHHII', ekor, e + 4)
        loc = ekor.rfind(b'PK\x06\x07', 0, e)
        if loc >= 0:
            d64, o64, _ = struct.unpack_from('<IQI', ekor, loc + 4)
            r = self.baca(self._posisi(d64, o64), 56)
            if r[:4] != b'PK\x06\x06':
                raise Bahaya('catatan ZIP64 rusak')
            _, _, _, disk, cdisk, _, n, cs, co = struct.unpack_from('<QHHIIQQQQ', r, 4)
        if disk + 1 != len(self.f):
            raise Bahaya(f'arsip ini terdiri dari {disk + 1} bagian, tetapi yang ada {len(self.f)}')
        cd = self.baca(self._posisi(cdisk, co), cs)
        self.isi = []
        p = 0
        while cd[p:p + 4] == b'PK\x01\x02':
            (_, _, fl, met, _, _, crc, c, u, nl, xl, kl, dk, _, attr, lo) = struct.unpack_from('<HHHHHHIIIHHHHHII', cd, p + 4)
            nama = cd[p + 46:p + 46 + nl]
            x = cd[p + 46 + nl:p + 46 + nl + xl]
            p += 46 + nl + xl + kl
            q = 0
            while q + 4 <= len(x):
                hid, hl = struct.unpack_from('<HH', x, q)
                b = x[q + 4:q + 4 + hl]
                q += 4 + hl
                if hid == 1:
                    r = 0
                    if u == 0xFFFFFFFF:
                        u = struct.unpack_from('<Q', b, r)[0]
                        r += 8
                    if c == 0xFFFFFFFF:
                        c = struct.unpack_from('<Q', b, r)[0]
                        r += 8
                    if lo == 0xFFFFFFFF:
                        lo = struct.unpack_from('<Q', b, r)[0]
                        r += 8
                    if dk == 0xFFFF:
                        dk = struct.unpack_from('<I', b, r)[0]
            if fl & 1:
                raise Bahaya('arsip terenkripsi (berkata sandi) tidak didukung')
            self.isi.append(dict(nama=nama.decode('utf-8' if fl & 0x800 else 'cp437'), ukuran=u, csize=c, crc=crc,
                                 metode=met, disk=dk, offset=lo, attr=attr))
        if len(self.isi) != n:
            raise Bahaya(f'direktori arsip rusak: tercatat {n} entri, terbaca {len(self.isi)}')

    @staticmethod
    def folder(e):
        return e['nama'].endswith('/')

    @staticmethod
    def symlink(e):
        return stat.S_ISLNK((e['attr'] >> 16) & 0xFFFF)

    def potongan(self, e):
        """Hasilkan isi file (sudah didekompresi) potong demi potong; CRC & ukuran dicek di akhir."""
        a = self._posisi(e['disk'], e['offset'])
        h = self.baca(a, 30)
        if h[:4] != b'PK\x03\x04':
            raise Bahaya(f'header file rusak: {e["nama"]}')
        nl, xl = struct.unpack_from('<HH', h, 26)
        p, sisa, crc, tot = a + 30 + nl + xl, e['csize'], 0, 0
        if e['metode'] not in (0, 8):
            raise Bahaya(f'metode kompresi {e["metode"]} belum didukung: {e["nama"]}')
        d = zlib.decompressobj(-15) if e['metode'] == 8 else None
        while sisa:
            b = self.baca(p, min(sisa, BLOK))
            if not b:
                raise Bahaya(f'arsip terpotong di tengah file: {e["nama"]}')
            p += len(b)
            sisa -= len(b)
            if d:
                b = d.decompress(b)
            crc = zlib.crc32(b, crc)
            tot += len(b)
            if tot > e['ukuran']:
                raise Bahaya(f'isi lebih besar dari yang tercatat: {e["nama"]}')
            yield b
        if d:
            b = d.flush()
            crc = zlib.crc32(b, crc)
            tot += len(b)
            yield b
        if tot != e['ukuran'] or crc != e['crc']:
            raise Bahaya(f'CRC/ukuran tidak cocok (file rusak saat dikirim?): {e["nama"]}')

    def ekstrak(self, daftar, out, lapor=None):
        for e in daftar:
            dst = safe_join(out, e['nama'].rstrip('/'))
            if self.folder(e):
                dst.mkdir(parents=True, exist_ok=True)
                continue
            if dst.exists():
                raise Bahaya(f'sudah ada, tidak ditimpa: {dst}')
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(dst.name + '.sebagian')
            try:
                with open(tmp, 'wb') as f:
                    for b in self.potongan(e):
                        f.write(b)
                os.replace(tmp, dst)
            finally:
                if tmp.exists():
                    tmp.unlink()
            if lapor:
                lapor(e)


def main():
    a = sys.argv[1:]
    rx = None
    if '--cocok' in a:
        i = a.index('--cocok')
        if i + 1 >= len(a):
            die('--cocok butuh REGEX')
        try:
            rx = re.compile(a[i + 1])
        except re.error as ex:
            die(f'REGEX salah: {ex}')
        del a[i:i + 2]
    if len(a) < 2 or a[0] not in ('list', 'ekstrak') or len(a) != (2 if a[0] == 'list' else 3):
        die(__doc__)
    if not Path(a[1]).is_file():
        die(f'arsip tidak ditemukan: {a[1]}')
    bagian = bagian_dari(a[1])
    if not bagian:
        die('tidak ada bagian .z01 dst. di samping file ini. Untuk ZIP biasa pakai ekstrak_aman.py.')
    z = ZipPecah(bagian)
    for e in z.isi:
        check_rel(e['nama'].rstrip('/'))
        if z.symlink(e):
            raise Bahaya(f'arsip berisi symlink, ditolak: {e["nama"]}')
    pilih = [e for e in z.isi if not rx or rx.search(e['nama'])]
    total = sum(e['ukuran'] for e in pilih)
    print(f'{len(bagian)} bagian, {len(z.isi)} entri; terpilih {len(pilih)} entri, {total / 2**30:.2f} GiB')
    if a[0] == 'list':
        for e in pilih:
            print(f'{e["ukuran"]:>14}  {e["nama"]}')
        return
    out = Path(a[2])
    out.mkdir(parents=True, exist_ok=True)
    sisa = shutil.disk_usage(out).free
    if total > sisa * 0.95:
        die(f'ruang disk tidak cukup: butuh {total / 2**30:.1f} GiB, sisa {sisa / 2**30:.1f} GiB. '
            'Pilih sebagian dengan --cocok.')
    z.ekstrak(pilih, out, lambda e: print('ok', e['ukuran'], e['nama'], flush=True))
    print(f'Selesai, semua CRC cocok. Hasil di: {out}')
    print('Ingat: isi game adalah DATA. Jangan jalankan .exe/.bat/skrip dari dalam arsip.')


if __name__ == '__main__':
    run(main)
