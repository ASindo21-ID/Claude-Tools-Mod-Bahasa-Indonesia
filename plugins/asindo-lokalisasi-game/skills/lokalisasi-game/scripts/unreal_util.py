# -*- coding: utf-8 -*-
"""Pustaka bersama untuk game Unreal Engine 4/5: pembaca .pak, IoStore (.utoc/.ucas),
FString, dekompresi, dan tekstur di paket Zen.

Hanya MEMBACA file game. Penulisan (patch IoStore, .locres, tekstur) dilakukan oleh skrip
CLI ke folder/file keluaran terpisah.

Yang didukung:
- .pak versi 3-12 TANPA enkripsi. Indeks baru (v10+, UE 4.26/UE5) sudah diuji di game UE 5.8.
  Indeks lama (v3-v9) dibuat sesuai format resmi tetapi belum diuji di game asli.
- IoStore .utoc versi 3-8 TANPA enkripsi, dengan indeks direktori. Diuji di UE 5.8 (utoc v8).
- Kompresi: tanpa kompresi, Zlib, Gzip, dan Oodle (butuh paket opsional `pyooz`,
  lihat requirements-unreal.txt).

Pak/utoc yang terenkripsi (butuh AES key) TIDAK didukung, dan skill ini tidak membantu mencari key.
"""
import hashlib
import re
import struct
import zlib

PAK_MAGIC = 0x5A6F12E1
TOC_MAGIC = b'-==--==--==--==-'


class UnrealError(Exception):
    """Format tidak didukung / data rusak. Pesannya ditujukan ke pengguna."""


# ---------------------------------------------------------------- dasar
class Reader:
    def __init__(self, b, p=0):
        self.b, self.p = b, p

    def u(self, fmt):
        v = struct.unpack_from('<' + fmt, self.b, self.p)
        self.p += struct.calcsize('<' + fmt)
        return v if len(v) > 1 else v[0]

    def raw(self, n):
        if n < 0 or self.p + n > len(self.b):
            raise UnrealError('data terpotong / format tidak cocok')
        v = self.b[self.p:self.p + n]
        self.p += n
        return v

    def fstr(self, utf8=False):
        """FString Unreal: panjang >0 = ANSI/UTF-8 (+NUL), <0 = UTF-16 (+NUL)."""
        n = self.u('i')
        if n == 0:
            return ''
        if n < 0:
            if -n > 1 << 24:
                raise UnrealError('panjang string tidak wajar')
            return self.raw(-2 * n).decode('utf-16-le', 'replace').rstrip('\0')
        if n > 1 << 24:
            raise UnrealError('panjang string tidak wajar')
        return self.raw(n).rstrip(b'\0').decode('utf-8' if utf8 else 'latin-1', 'replace')


def fstring_bytes(text):
    """Tulis FString: ASCII bila bisa, selain itu UTF-16 (panjang negatif). '' -> 0."""
    if text == '':
        return struct.pack('<i', 0)
    try:
        e = text.encode('ascii')
        return struct.pack('<i', len(e) + 1) + e + b'\0'
    except UnicodeEncodeError:
        e = text.encode('utf-16-le')
        return struct.pack('<i', -(len(e) // 2 + 1)) + e + b'\0\0'


def decompress(method, data, usize):
    m = (method or '').lower()
    if m in ('', 'none'):
        return data[:usize]
    if m == 'zlib':
        return zlib.decompress(data)
    if m == 'gzip':
        return zlib.decompress(data, 16 + zlib.MAX_WBITS)
    if m == 'oodle':
        try:
            import ooz
        except ImportError:
            raise UnrealError('data memakai kompresi Oodle. Pasang dulu paket opsional: '
                              'pip install -r scripts/requirements-unreal.txt  (paket pyooz)')
        out = ooz.decompress(data, usize)
        if len(out) != usize:
            raise UnrealError('dekompresi Oodle gagal (ukuran tidak cocok)')
        return out
    raise UnrealError(f'metode kompresi {method!r} belum didukung')


def clean_path(p):
    """Buang awalan mount '../../../' supaya path dimulai dari nama proyek/Engine."""
    while p.startswith('../'):
        p = p[3:]
    return p.lstrip('/')


# ---------------------------------------------------------------- .pak
class Pak:
    """Pembaca .pak. self.files = {path: info}, info = dict(offset, size, usize, method)."""

    def __init__(self, path):
        self.path = path
        self.f = open(path, 'rb')
        self.f.seek(0, 2)
        self.size = self.f.tell()
        self._footer()
        self.files = {}
        self._u8_method = False
        if self.ver >= 10:
            self._index_v10()
        else:
            self._index_legacy()

    def close(self):
        self.f.close()

    def _footer(self):
        n = min(self.size, 1024)
        self.f.seek(self.size - n)
        tail = self.f.read(n)
        i = tail.rfind(struct.pack('<I', PAK_MAGIC))
        if i < 0:
            raise UnrealError('bukan file .pak (magic tidak ditemukan)')
        off = self.size - n + i
        self.f.seek(off)
        _, self.ver, self.index_off, self.index_size = struct.unpack('<IIqq', self.f.read(24))
        if not 3 <= self.ver <= 12:
            raise UnrealError(f'versi pak {self.ver} belum didukung (didukung 3-12)')
        self.f.read(20)  # hash indeks
        if self.ver == 9:
            self.f.read(1)  # bIndexIsFrozen
        enc = 0
        if self.ver >= 4:
            self.f.seek(off - 1)
            enc = self.f.read(1)[0]
        if enc:
            raise UnrealError('indeks pak terenkripsi (butuh AES key). Tidak didukung.')
        if self.ver >= 8:
            self.f.seek(off + 24 + 20 + (1 if self.ver == 9 else 0))
            rest = self.f.read()
            self.methods = [None] + [rest[k:k + 32].split(b'\0')[0].decode('ascii', 'replace')
                                     for k in range(0, len(rest) - 31, 32)]
        else:  # versi lama: metode berupa flag
            self.methods = None
        if not (0 < self.index_off < self.size and 0 < self.index_size <= self.size - self.index_off):
            raise UnrealError('offset indeks pak tidak wajar (file rusak/terenkripsi?)')

    def _method_name(self, m):
        if self.methods is None:  # pak < v8: flag (bit 0x10/0x20 = bias, diabaikan)
            return {0: None, 1: 'Zlib', 2: 'Gzip', 4: 'Oodle'}.get(m & 0x0F, f'flag{m}')
        if m >= len(self.methods):
            raise UnrealError(f'indeks metode kompresi {m} tidak dikenal')
        return self.methods[m]

    def _entry_legacy(self, r):
        """FPakEntry versi lama (di indeks lama, entri tak ter-encode, dan header di depan data)."""
        off, size, usize = r.u('q'), r.u('q'), r.u('q')
        m = r.u('B') if self._u8_method else r.u('I')
        r.raw(20)  # hash SHA1
        blocks = []
        if m:
            nb = r.u('I')
            if nb > 1 << 20:
                raise UnrealError('jumlah blok tidak wajar')
            blocks = [(r.u('q'), r.u('q')) for _ in range(nb)]
        flags = r.u('B')
        bsize = r.u('I')
        return dict(offset=off, size=size, usize=usize, method=m, blocks=blocks, enc=bool(flags & 1), bsize=bsize)

    def _index_legacy(self):
        self.f.seek(self.index_off)
        data = self.f.read(self.index_size)
        last = None
        for u8 in (False, True):  # UE 4.22 (pak v8) memakai u8 untuk metode kompresi
            self._u8_method = u8
            try:
                r = Reader(data)
                self.mount = r.fstr()
                files = {}
                for _ in range(r.u('i')):
                    name = r.fstr()
                    e = self._entry_legacy(r)
                    if not (0 <= e['offset'] < self.size and e['usize'] >= 0):
                        raise UnrealError('entri tidak wajar')
                    files[clean_path(self.mount + name)] = e
                self.files = files
                return
            except (UnrealError, struct.error, UnicodeDecodeError) as ex:
                last = ex
        raise UnrealError(f'indeks pak lama gagal dibaca: {last}')

    def _index_v10(self):
        self.f.seek(self.index_off)
        r = Reader(self.f.read(self.index_size))
        self.mount = r.fstr()
        r.u('i')  # jumlah entri
        r.u('Q')  # seed hash path
        if r.u('I'):
            r.u('q'), r.u('q'), r.raw(20)  # indeks hash path (tidak dipakai)
        if not r.u('I'):
            raise UnrealError('pak tanpa indeks direktori lengkap (nama file dibuang). Tidak didukung.')
        fd_off, fd_size = r.u('q'), r.u('q')
        r.raw(20)
        self.enc_entries = r.raw(r.u('i'))
        self.plain_entries = [self._entry_legacy(r) for _ in range(r.u('i'))]
        self.f.seek(fd_off)
        d = Reader(self.f.read(fd_size))
        utf8 = self.ver >= 12
        for _ in range(d.u('i')):
            dname = d.fstr(utf8)
            for _ in range(d.u('i')):
                fname = d.fstr(utf8)
                eo = d.u('i')
                e = self.plain_entries[-eo - 1] if eo < 0 else self._decode_entry(eo)
                self.files[clean_path(self.mount + dname + fname)] = e

    def _decode_entry(self, eo):
        r = Reader(self.enc_entries, eo)
        v = r.u('I')
        off = r.u('I') if v & (1 << 31) else r.u('Q')
        usize = r.u('I') if v & (1 << 30) else r.u('Q')
        m = (v >> 23) & 0x3F
        size = (r.u('I') if v & (1 << 29) else r.u('Q')) if m else usize
        return dict(offset=off, size=size, usize=usize, method=m, blocks=None, enc=bool(v & (1 << 22)), bsize=None)

    def info(self, name):
        e = self.files[name]
        return e['usize'], e['size'], self._method_name(e['method']), e['enc']

    def read(self, name):
        e = self.files[name]
        if e['enc']:
            raise UnrealError(f'{name} terenkripsi (butuh AES key). Tidak didukung.')
        self.f.seek(e['offset'])
        guess = 53 + 16 * (e['usize'] // 4096 + 4) + 64
        h = Reader(self.f.read(min(guess, self.size - e['offset'])))
        he = self._entry_legacy(h)  # header lengkap di depan data
        start = e['offset'] + h.p
        usize = he['usize']
        method = self._method_name(he['method'])
        if not he['method']:
            self.f.seek(start)
            return self.f.read(usize)
        out = bytearray()
        rel = self.ver >= 5  # offset blok relatif terhadap awal entri sejak v5
        for a, b in he['blocks']:
            base = e['offset'] if rel else 0
            self.f.seek(base + a)
            want = min(he['bsize'] or usize, usize - len(out))
            out += decompress(method, self.f.read(b - a), want)
        if len(out) != usize:
            raise UnrealError(f'{name}: ukuran hasil dekompresi tidak cocok')
        return bytes(out)


# ---------------------------------------------------------------- IoStore
CHUNK_TYPES = {1: 'paket', 2: 'bulk', 3: 'bulk-opsional', 4: 'bulk-mmap', 5: 'shader', 10: 'header-container'}


class Toc:
    """Pembaca .utoc/.ucas. self.files = {path: indeks_chunk} (dari indeks direktori)."""

    def __init__(self, utoc):
        self.path = utoc
        if not utoc.lower().endswith('.utoc'):
            raise UnrealError('berikan file .utoc')
        b = open(utoc, 'rb').read()
        self.b = b
        if b[:16] != TOC_MAGIC:
            raise UnrealError('bukan file .utoc')
        self.ver = b[16]
        if not 3 <= self.ver <= 8:
            raise UnrealError(f'versi utoc {self.ver} belum didukung (didukung 3-8)')
        (self.hs, ec, cbc, self.cbs, cmc, cml, self.bsize, dis, self.pcount) = struct.unpack_from('<9I', b, 20)
        self.flags = b[80]
        seeds = struct.unpack_from('<I', b, 84)[0] if self.ver >= 4 else 0
        self.psize, = struct.unpack_from('<Q', b, 88)
        nph = struct.unpack_from('<I', b, 96)[0] if self.ver >= 5 else 0
        if self.flags & 2:
            raise UnrealError('container terenkripsi (butuh AES key). Tidak didukung.')
        if self.cbs != 12:
            raise UnrealError(f'ukuran entri blok {self.cbs} tidak dikenal')
        self.counts = (ec, cbc, seeds, nph, cmc, cml, dis)
        p = self.hs
        self.ids = [b[p + 12 * i:p + 12 * i + 12] for i in range(ec)]
        p += 12 * ec
        self.ol = []
        for i in range(ec):
            e = b[p + 10 * i:p + 10 * i + 10]
            self.ol.append((int.from_bytes(e[0:5], 'big'), int.from_bytes(e[5:10], 'big')))
        p += 10 * ec + 4 * seeds + 4 * nph
        self.blocks_off = p
        self.blocks = []
        for i in range(cbc):
            e = b[p + 12 * i:p + 12 * i + 12]
            self.blocks.append((int.from_bytes(e[0:5], 'little'), int.from_bytes(e[5:8], 'little'),
                                int.from_bytes(e[8:11], 'little'), e[11]))
        p += 12 * cbc
        self.methods = [None] + [b[p + cml * i:p + cml * (i + 1)].split(b'\0')[0].decode('ascii', 'replace')
                                 for i in range(cmc)]
        p += cml * cmc
        self.sig = None
        if self.flags & 4:  # ditandatangani (signed)
            # int32 HashSize; TocSignature[HashSize]; BlockSignature[HashSize];
            # ChunkBlockSignatures[cbc] (SHA1 20 byte per blok kompresi). Dua yang pertama
            # adalah tanda tangan RSA (butuh private key developer, tidak bisa dibuat ulang).
            hsz, = struct.unpack_from('<i', b, p)
            if not 0 <= hsz <= 4096:
                raise UnrealError('ukuran tanda tangan utoc tidak wajar')
            toc_sig = p + 4
            block_sig = toc_sig + hsz
            chunk_sigs = block_sig + hsz
            self.sig = dict(off=p, hashsize=hsz, toc_sig=toc_sig, block_sig=block_sig,
                            chunk_sigs=chunk_sigs, n=cbc)
            p = chunk_sigs + 20 * cbc
        self.dir_off = p
        self.files = {}
        if self.flags & 8:
            self._diridx(b[p:p + dis])
        self.dir_end = p + dis
        rest = len(b) - self.dir_end
        self.meta_size = rest // ec if ec and rest % ec == 0 else None
        self._fh = {}

    @property
    def signed(self):
        return bool(self.flags & 4)

    def _diridx(self, d):
        r = Reader(d)
        mount = r.fstr()
        dirs = [r.u('4I') for _ in range(r.u('I'))]
        files = [r.u('3I') for _ in range(r.u('I'))]
        names = [r.fstr() for _ in range(r.u('I'))]
        N = 0xFFFFFFFF
        stack = [(0, '')] if dirs else []
        while stack:
            di, path = stack.pop()
            name, child, sib, ff = dirs[di]
            here = path + (names[name] + '/' if name != N else '')
            f = ff
            while f != N:
                fn, nxt, ud = files[f]
                self.files[clean_path(mount + here + names[fn])] = ud
                f = nxt
            if sib != N:
                stack.append((sib, path))
            if child != N:
                stack.append((child, here))

    def ucas_path(self, part):
        base = self.path[:-5]
        return base + ('.ucas' if part == 0 else f'_s{part}.ucas')

    def _file(self, part):
        if part not in self._fh:
            self._fh[part] = open(self.ucas_path(part), 'rb')
        return self._fh[part]

    def close(self):
        for f in self._fh.values():
            f.close()
        self._fh = {}

    def chunk_type(self, idx):
        return self.ids[idx][11]

    def read(self, idx):
        off, ln = self.ol[idx]
        if ln == 0:
            return b''
        bs = self.bsize
        first, last = off // bs, (off + ln - 1) // bs
        out = bytearray()
        for bi in range(first, last + 1):
            co, csz, usz, m = self.blocks[bi]
            part, local = (co // self.psize, co % self.psize) if self.pcount > 1 else (0, co)
            f = self._file(part)
            f.seek(local)
            cb = f.read(csz)
            out += cb[:usz] if m == 0 else decompress(self.methods[m], cb, usz)
        st = off - first * bs
        return bytes(out[st:st + ln])

    def meta(self, idx):
        if not self.meta_size:
            return None
        o = self.dir_end + self.meta_size * idx
        return self.b[o:o + self.meta_size]

    def hash_kind(self, sample=4):
        """Cari tahu cara hash chunk dihitung (dibandingkan dengan beberapa chunk asli)."""
        if self.meta_size not in (24, 33):
            return None
        cands = {}
        try:
            import blake3
            cands['blake3-160'] = lambda d: blake3.blake3(d).digest()[:20]
        except ImportError:
            pass
        cands['sha1'] = lambda d: hashlib.sha1(d).digest()
        idxs = [i for i in sorted(self.files.values()) if self.ol[i][1] > 0][:sample]
        for name, fn in cands.items():
            if idxs and all(self.meta(i)[:20] == fn(self.read(i)) for i in idxs):
                return name, fn
        return None


# ---------------------------------------------------------------- paket Zen
def zen_exports(data):
    """Kembalikan (header_size, export_map_offset, [(serial_offset, serial_size)...]) paket Zen UE5.
    Field: HeaderSize @4, ExportMapOffset @0x20, ExportBundleEntriesOffset @0x24 (UE 5.x).
    Entri export map 72 byte: CookedSerialOffset u64, CookedSerialSize u64, ..."""
    hs, = struct.unpack_from('<I', data, 4)
    em, eb = struct.unpack_from('<II', data, 0x20)
    if not (0 < em < eb <= hs <= len(data)) or (eb - em) % 72:
        raise UnrealError('header paket Zen tidak dikenali (versi UE berbeda?)')
    ex = [struct.unpack_from('<QQ', data, em + 72 * i) for i in range((eb - em) // 72)]
    return hs, em, ex


# ---------------------------------------------------------------- tekstur
BPB = {'PF_BC7': (4, 16), 'PF_DXT5': (4, 16), 'PF_DXT3': (4, 16), 'PF_DXT1': (4, 8),
       'PF_BC4': (4, 8), 'PF_BC5': (4, 16), 'PF_B8G8R8A8': (1, 4), 'PF_R8G8B8A8': (1, 4), 'PF_G8': (1, 1)}
EDITABLE = ('PF_BC7', 'PF_DXT5', 'PF_DXT1', 'PF_B8G8R8A8', 'PF_R8G8B8A8')


def mip_bytes(fmt, w, h):
    blk, bpb = BPB[fmt]
    return ((w + blk - 1) // blk) * ((h + blk - 1) // blk) * bpb


class ZTexture:
    """Texture2D dengan data mip di dalam paket (bukan .ubulk / chunk bulk terpisah).
    Mencari [SizeX][SizeY][Packed][FString PixelFormat], lalu tiap mip = data + (SizeX,SizeY,SizeZ)."""

    def __init__(self, data):
        self.d = bytearray(data)
        m = None
        for c in re.finditer(rb'(.{4})(.{4})(.{4})(.{4})(PF_[A-Za-z0-9_]+)\x00', bytes(self.d), re.S):
            if struct.unpack('<i', c.group(4))[0] == len(c.group(5)) + 1 and c.group(5).decode() in BPB:
                m = c
                break
        if not m:
            raise UnrealError('format piksel tekstur tidak ditemukan / belum didukung')
        self.w, = struct.unpack('<I', m.group(1))
        self.h, = struct.unpack('<I', m.group(2))
        self.fmt = m.group(5).decode()
        p = m.end(5) + 1
        self.mips = []
        w, h = self.w, self.h
        while w and h:
            sz = mip_bytes(self.fmt, w, h)
            q = self.d.find(struct.pack('<III', w, h, 1), p + sz)
            if q < 0 or q - sz < p or q - sz - p > 64:
                break
            self.mips.append((q - sz, w, h))
            p = q + 12
            if w == 1 and h == 1:
                break
            w, h = max(1, w // 2), max(1, h // 2)
        if not self.mips:
            raise UnrealError('data mip tidak ada di paket ini (mungkin di .ubulk / chunk bulk). Belum didukung.')

    def rgba(self, mip=0):
        import numpy as np
        import texture2ddecoder as T2D
        off, w, h = self.mips[mip]
        raw = bytes(self.d[off:off + mip_bytes(self.fmt, w, h)])
        f = self.fmt
        if f == 'PF_BC7':
            bgra = T2D.decode_bc7(raw, w, h)
        elif f == 'PF_DXT5':
            bgra = T2D.decode_bc3(raw, w, h)
        elif f == 'PF_DXT1':
            bgra = T2D.decode_bc1(raw, w, h)
        elif f == 'PF_B8G8R8A8':
            bgra = raw
        elif f == 'PF_R8G8B8A8':
            return np.frombuffer(raw, np.uint8).reshape(h, w, 4).copy()
        else:
            raise UnrealError(f'format {f} belum bisa dibaca')
        a = np.frombuffer(bgra, np.uint8).reshape(h, w, 4)
        return a[:, :, [2, 1, 0, 3]].copy()

    def set_rgba(self, img, mip=0):
        """Encode ulang satu mip dari array RGBA (h, w, 4). Ukuran paket tidak berubah."""
        import numpy as np
        if self.fmt not in EDITABLE:
            raise UnrealError(f'format {self.fmt} belum bisa ditulis')
        off, w, h = self.mips[mip]
        img = np.ascontiguousarray(img, dtype=np.uint8)
        if img.shape != (h, w, 4):
            raise UnrealError(f'ukuran gambar {img.shape[1]}x{img.shape[0]} harus {w}x{h}')
        if self.fmt in ('PF_BC7', 'PF_DXT5', 'PF_DXT1'):
            import etcpak  # menerima RGBA
            pw, ph = (w + 3) // 4 * 4, (h + 3) // 4 * 4
            a = img
            if (pw, ph) != (w, h):
                a = np.zeros((ph, pw, 4), np.uint8)
                a[:h, :w] = img
                a[h:, :w] = img[-1:]
                a[:, w:] = a[:, w - 1:w]
            raw = a.tobytes()
            if self.fmt == 'PF_BC7':
                enc = etcpak.compress_bc7(raw, pw, ph, None)
            elif self.fmt == 'PF_DXT5':
                enc = etcpak.compress_bc3(raw, pw, ph)
            else:
                enc = etcpak.compress_bc1(raw, pw, ph)
        elif self.fmt == 'PF_B8G8R8A8':
            enc = img[:, :, [2, 1, 0, 3]].tobytes()
        else:
            enc = img.tobytes()
        if len(enc) != mip_bytes(self.fmt, w, h):
            raise UnrealError('ukuran hasil encode tidak cocok')
        self.d[off:off + len(enc)] = enc


def psnr(a, b):
    import numpy as np
    d = np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2)
    return 99.0 if d == 0 else 10 * np.log10(255 ** 2 / d)


def human(n):
    for u in ('B', 'KB', 'MB', 'GB'):
        if n < 1024:
            return f'{n:.0f} {u}'
        n /= 1024
    return f'{n:.1f} TB'


def match(path, kata):
    """Filter --cari: salah satu kata (tanpa beda huruf besar/kecil) ada di path."""
    if not kata:
        return True
    pl = path.lower()
    return any(k in pl for k in kata)


def parse_cari(args):
    """Ambil opsi --cari a,b,c dari daftar argumen. Kembalikan (args_sisa, [kata])."""
    out, kata = [], []
    i = 0
    while i < len(args):
        if args[i] == '--cari' and i + 1 < len(args):
            kata = [k.strip().lower() for k in args[i + 1].split(',') if k.strip()]
            i += 2
        else:
            out.append(args[i])
            i += 1
    return out, kata

