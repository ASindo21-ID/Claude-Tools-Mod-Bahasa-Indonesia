# -*- coding: utf-8 -*-
"""Fungsi bersama untuk game engine Stingray/Bitsquid (terverifikasi di tingkat berkas: Helldivers 2). Dipakai stingray_teks.py & stingray_tekstur.py.

Dua bentuk data yang dikenal:
- "slim"  : data/bundles.nxa (indeks) + bundles.00.nxa, bundles.01.nxa, ... (chunk DSAR, LZ4).
            Paket (nama 16 digit heksa) dirakit dari potongan-potongan di bundel.
- "biasa" : data/<nama paket>, <nama paket>.stream, <nama paket>.gpu_resources berdiri sendiri.

Mod dibuat sebagai file PATCH tambahan (<nama paket>.patch_N). File asli tidak pernah disentuh.
Rujukan format: proyek komunitas hd2-audio-modder (MIT). Kode di sini ditulis ulang sendiri.
"""
import bisect
import html
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Bahaya  # noqa: E402

MAGIC_PAKET = 0xF0000011
TIPE_TEKS = 979299457696010195           # "strings"
TIPE_TEKSTUR = 14790446551990181426      # "texture"
TIPE_XAML = 5097092548853106021          # "xaml" (antarmuka NoesisGUI)
NAMA_PAKET = re.compile(r'^[0-9a-f]{16}$')
MAKS_ENTRI = 1 << 20


# --------------------------------------------------------------------------- sumber data
class Dsar:
    """File DSAR: header 32 byte + tabel chunk (32 byte per chunk). Kompresi 0 = mentah, 3 = LZ4."""

    def __init__(self, path):
        self.path = Path(path)
        self.f = open(path, 'rb')
        h = self.f.read(32)
        if h[:4] != b'DSAR':
            raise Bahaya(f'bukan file DSAR: {path}')
        n = struct.unpack_from('<I', h, 8)[0]
        if not 0 < n <= 1 << 24:
            raise Bahaya(f'jumlah chunk DSAR tidak wajar: {n}')
        t = self.f.read(32 * n)
        if len(t) != 32 * n:
            raise Bahaya(f'tabel chunk DSAR terpotong: {path}')
        self.c = [struct.unpack_from('<QQIIBB6x', t, i * 32) for i in range(n)]
        self.awal = [c[0] for c in self.c]
        self.ukuran = self.c[-1][0] + self.c[-1][2]
        self._simpan = (-1, b'')

    def chunk(self, i):
        if self._simpan[0] == i:
            return self._simpan[1]
        _, co, us, cs, jenis, _ = self.c[i]
        self.f.seek(co)
        b = self.f.read(cs)
        if jenis == 3:
            try:
                import lz4.block
            except ImportError:
                raise Bahaya('butuh paket lz4:  pip install lz4')
            b = lz4.block.decompress(b, uncompressed_size=us)
        elif jenis != 0:
            raise Bahaya(f'jenis kompresi DSAR {jenis} belum didukung ({self.path.name})')
        if len(b) != us:
            raise Bahaya(f'chunk DSAR rusak ({self.path.name} #{i})')
        self._simpan = (i, b)
        return b

    def baca(self, off, n):
        out = []
        i = bisect.bisect_right(self.awal, off) - 1
        while n > 0 and i < len(self.c):
            r = off - self.awal[i]
            x = self.chunk(i)[r:r + n]
            if not x:
                raise Bahaya(f'celah data di {self.path.name}')
            out.append(x)
            off += len(x)
            n -= len(x)
            i += 1
        return b''.join(out)


class Data:
    """Folder data game. .nama() = semua nama paket; .baca(nama, off, n) = isi paket."""

    def __init__(self, folder):
        d = Path(folder)
        if not (d / 'bundles.nxa').is_file() and (d / 'data').is_dir():
            d = d / 'data'
        self.dir = d
        self.slim = (d / 'bundles.nxa').is_file()
        self._b = {}
        self.p = {}
        if self.slim:
            x = Dsar(d / 'bundles.nxa')
            b = x.baca(0, x.ukuran)
            np = struct.unpack_from('<I', b, 16)[0]
            if np > MAKS_ENTRI:
                raise Bahaya('indeks bundles.nxa tidak wajar')
            for i in range(np):
                sz, no, ic, io = struct.unpack_from('<QIII', b, 24 + i * 24)
                nama = b[no:b.index(b'\0', no)].decode()
                self.p[nama] = (sz, [(a, u, k >> 24) for a, u, k in struct.iter_unpack('<QII', b[io:io + 16 * ic])])
        else:
            for f in d.iterdir():
                if f.is_file() and re.match(r'^[0-9a-f]{16}(\.stream|\.gpu_resources)?$', f.name):
                    self.p[f.name] = (f.stat().st_size, None)
        if not self.p:
            raise Bahaya(f'tidak ada paket Stingray di {d} (cari bundles.nxa atau file bernama 16 digit heksa)')

    def nama(self):
        return sorted(n for n in self.p if NAMA_PAKET.match(n))

    def ukuran(self, nama):
        return self.p[nama][0] if nama in self.p else 0

    def baca(self, nama, off, n):
        if nama not in self.p:
            raise Bahaya(f'paket tidak ada: {nama}')
        sz, e = self.p[nama]
        n = min(n, sz - off)
        if e is None:
            with open(self.dir / nama, 'rb') as f:
                f.seek(off)
                return f.read(max(0, n))
        out = bytearray()
        awal = [x[0] for x in e]
        i = bisect.bisect_right(awal, off) - 1
        while n > 0:
            a, u, k = e[i]
            akhir = awal[i + 1] if i + 1 < len(e) else sz
            m = min(n, akhir - off)
            if k not in self._b:
                p = self.dir / f'bundles.{k:02d}.nxa'
                if not p.is_file():
                    raise Bahaya(f'bundel {p.name} tidak ada (dibutuhkan paket {nama})')
                self._b[k] = Dsar(p)
            out += self._b[k].baca(u + off - a, m)
            off += m
            n -= m
            i += 1
        return bytes(out)


# --------------------------------------------------------------------------- paket & patch
class Entri:
    """Satu file di dalam paket (baris TOC 80 byte)."""
    __slots__ = ('id', 'tipe', 'toc', 'stream', 'gpu', 'u1', 'u2', 'n', 'n_stream', 'n_gpu', 'u3', 'u4', 'no')

    def __init__(self, b, p=0):
        for k, v in zip(self.__slots__, struct.unpack_from('<7Q6I', b, p)):
            setattr(self, k, v)


def baca_toc(baca):
    """baca(off, n) -> bytes. Kembalikan (header 72 byte, [Entri])."""
    h = baca(0, 72)
    if len(h) < 72 or struct.unpack_from('<I', h)[0] != MAGIC_PAKET:
        raise Bahaya('header paket tidak dikenal (versi Stingray lain?)')
    nt, nf = struct.unpack_from('<II', h, 4)
    if nt > 4096 or nf > MAKS_ENTRI:
        raise Bahaya('header paket tidak wajar')
    b = baca(72 + 32 * nt, 80 * nf)
    if len(b) != 80 * nf:
        raise Bahaya('TOC paket terpotong')
    return h, [Entri(b, 80 * i) for i in range(nf)]


def bangun_patch(header, isi):
    """isi: list (id, tipe, data_toc, data_stream, data_gpu). Kembalikan (toc, stream, gpu) siap tulis."""
    isi = sorted(isi, key=lambda x: (x[1], x[0]))
    tipe = []
    for x in isi:
        if not tipe or tipe[-1][0] != x[1]:
            tipe.append([x[1], 0])
        tipe[-1][1] += 1
    f = bytearray(struct.pack('<III', MAGIC_PAKET, len(tipe), len(isi)) + header[12:72])
    for t, n in tipe:
        f += struct.pack('<QQQII', 0, t, n, 16, 64)
    off = len(f) + 80 * len(isi) + 8
    badan, st, gp = bytearray(), bytearray(), bytearray()
    for no, (fid, t, toc, ds, dg) in enumerate(isi):
        f += struct.pack('<7Q6I', fid, t, off, len(st) if ds else 0, len(gp) if dg else 0, 0, 0,
                         len(toc), len(ds), len(dg), 16, 64, no)
        toc = toc + bytes(-len(toc) % 16)
        badan += toc
        off += len(toc)
        st += ds + bytes(-len(ds) % 64)
        gp += dg + bytes(-len(dg) % 64)
    f += bytes(8) + badan
    f += bytes(max(0, 256 * len(isi) - len(f)))
    return bytes(f), bytes(st), bytes(gp)


# --------------------------------------------------------------------------- bank teks
class Bank:
    """Bank string: header (magic, versi, jumlah, hash bahasa), id berurutan, offset, lalu UTF-8 berakhiran nol."""

    def __init__(self, b):
        self.magic, self.versi, n, self.bahasa = struct.unpack_from('<IIII', b, 0) if len(b) >= 16 else (0, 0, 0, 0)
        if 16 + 8 * n > len(b):
            raise Bahaya('bank teks terpotong')
        ids = struct.unpack_from(f'<{n}I', b, 16)
        of = struct.unpack_from(f'<{n}I', b, 16 + 4 * n)
        self.teks = {}
        for i, o in zip(ids, of):
            self.teks[i] = b[o:b.index(b'\0', o)].decode('utf-8')

    def bangun(self):
        """Susun ulang. String kembar berbagi satu tempat (sama seperti buatan engine)."""
        ids = sorted(self.teks)
        n = len(ids)
        o = 16 + 8 * n
        of, isi, ada = [], [], {}
        for i in ids:
            s = self.teks[i]
            if '\0' in s:
                raise Bahaya(f'teks id {i} mengandung karakter nol')
            b = s.encode('utf-8') + b'\0'
            if b not in ada:
                ada[b] = o
                isi.append(b)
                o += len(b)
            of.append(ada[b])
        return (struct.pack('<IIII', self.magic, self.versi, n, self.bahasa) +
                struct.pack(f'<{n}I', *ids) + struct.pack(f'<{n}I', *of) + b''.join(isi))


def semua_bank(data, lapor=None):
    """Hasilkan (paket, header, Entri, Bank, byte asli) untuk setiap bank teks."""
    for p in data.nama():
        h, toc = baca_toc(lambda o, n, p=p: data.baca(p, o, n))
        for e in toc:
            if e.tipe == TIPE_TEKS:
                b = data.baca(p, e.toc, e.n)
                if len(b) < 16:
                    if lapor:
                        lapor(f'bank kosong dilewati: {p}/{e.id}')
                    continue
                yield p, h, e, Bank(b), b


# --------------------------------------------------------------------------- kamus XAML (NoesisGUI)
KAMUS = re.compile(r'(<sys:String x:Key="([^"]+)"[^>]*>)(.*?)(</sys:String>)', re.S)
POLA_NAMA = ('content/ui/shared/localization/generated/strings_',)      # Helldivers 2
KODE = 'us gb fr de it es ms bp pt ru pl jp ko sc tc cn'.split()


def murmur64(s):
    """Hash nama resource Stingray (MurmurHash64A, seed 0)."""
    M, m = (1 << 64) - 1, 0xc6a4a7935bd1e995
    d = s.encode()
    n = len(d)
    h = (n * m) & M
    for i in range(0, n // 8 * 8, 8):
        k = struct.unpack_from('<Q', d, i)[0] * m & M
        k = (k ^ (k >> 47)) * m & M
        h = (h ^ k) * m & M
    if n % 8:
        h = (h ^ int.from_bytes(d[n // 8 * 8:], 'little')) * m & M
    h = (h ^ (h >> 47)) * m & M
    return h ^ (h >> 47)


class Kamus:
    """Kamus teks XAML: header 16 byte (panjang + 12 nol), lalu XML UTF-8 berisi <sys:String x:Key="...">."""

    def __init__(self, b):
        n = struct.unpack_from('<I', b)[0] if len(b) >= 16 else -1
        if n != len(b) - 16 or b[4:16] != bytes(12):
            raise Bahaya('susunan resource XAML tidak dikenal')
        self.xml = b[16:].decode('utf-8')
        self.teks = {k: html.unescape(v) for _, k, v, _ in KAMUS.findall(self.xml)}

    def bangun(self):
        def ganti(m):
            t = self.teks[m[2]]
            return m[0] if t == html.unescape(m[3]) else m[1] + html.escape(t, quote=False) + m[4]
        d = KAMUS.sub(ganti, self.xml).encode('utf-8')
        return struct.pack('<I12x', len(d)) + d

    def kerangka(self):
        return KAMUS.sub(lambda m: m[1] + m[4], self.xml)


def semua_kamus(data):
    """Hasilkan (paket, header, Entri, Kamus, kode atau '', byte asli) untuk setiap kamus teks XAML."""
    nama = {murmur64(p + k): k for p in POLA_NAMA for k in KODE}
    ada = set()
    for p in data.nama():
        h, toc = baca_toc(lambda o, n, p=p: data.baca(p, o, n))
        for e in toc:
            if e.tipe == TIPE_XAML and e.id not in ada:
                ada.add(e.id)
                b = data.baca(p, e.toc, e.n)
                if b'<sys:String x:Key="' in b:
                    yield p, h, e, Kamus(b), nama.get(e.id, ''), b
