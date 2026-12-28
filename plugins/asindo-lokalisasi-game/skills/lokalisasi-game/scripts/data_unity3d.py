# -*- coding: utf-8 -*-
"""Baca dan tulis data.unity3d (wadah UnityFS berisi semua data game) dengan hemat memori, dan tulis SerializedFile tanpa
menyusun ulang isinya. Pustaka, bukan perintah; dipakai unity_util.py dan patch_rentang.py.

  peta(path)              susunan luar file UnityFS: blok terkompresi dan daftar bagian
  muat(path)              Environment UnityPy. Bagian berisi objek dimuat utuh; bagian mentah (.resS: gambar dan model, bisa
                          beberapa GB) dibaca per blok saat diperlukan
  tambal(env, nama, L)    ganti rentang byte di bagian mentah. L = [(letak, byte)]
  simpan(env, src, out)   tulis ulang dengan perubahan sesedikit mungkin
  susun_sf(f)             byte satu SerializedFile (level0, resources.assets, ...) dengan objek yang sudah diubah
"""
import bisect
import hashlib
import io
import os
import struct
import tempfile

KEPING = 0x20000          # isi UnityFS dibagi per 128 KiB, tiap keping dikompres sendiri-sendiri


def _buka(d, ukuran, flag):
    """Buka satu blok. Jenis kompresi ada di 6 bit terbawah flag: 0 tanpa, 1 LZMA, 2 LZ4, 3 LZ4HC."""
    jenis = flag & 0x3F
    if jenis == 1:
        from UnityPy.helpers.CompressionHelper import decompress_lzma
        return decompress_lzma(d)
    if jenis:
        import lz4.block
        return lz4.block.decompress(d, uncompressed_size=ukuran)
    return d


def _padatkan(d):
    import lz4.block
    return lz4.block.compress(d, mode='high_compression', compression=9, store_size=False)


# ---------------------------------------------------------------- membaca

def peta(path):
    """Susunan luar file UnityFS, tanpa membuka isinya.

    None kalau bukan UnityFS, terenkripsi, atau susunannya di luar kebiasaan.
    """
    panjang = os.path.getsize(path)
    with open(path, 'rb') as f:
        awal = f.read(512)
        if not awal.startswith(b'UnityFS\0'):
            return None
        try:
            versi, = struct.unpack_from('>I', awal, 8)
            p = awal.index(b'\0', awal.index(b'\0', 12) + 1) + 1             # sesudah dua teks versi
            ukuran, zinfo, ninfo, flags = struct.unpack_from('>QIII', awal, p)
        except (ValueError, struct.error):
            return None
        if ukuran != panjang or not flags & 0x40 or flags & 0x3F > 3 or zinfo > panjang or ninfo > 1 << 28:
            return None
        habis = p + 20
        rapi = -(-habis // 16) * 16
        for mulai in dict.fromkeys([rapi] if versi >= 7 else [habis, rapi]):
            f.seek(panjang - zinfo if flags & 0x80 else mulai)
            try:
                d = _buka(f.read(zinfo), ninfo, flags)
                n, = struct.unpack_from('>i', d, 16)
                blok, q = [], 20
                for _ in range(n):
                    blok.append(struct.unpack_from('>IIH', d, q))
                    q += 10
                n, = struct.unpack_from('>i', d, q)
                bagian, q = [], q + 4
                for _ in range(n):
                    letak, uk, fl = struct.unpack_from('>QQI', d, q)
                    k = d.index(b'\0', q + 20)
                    bagian.append((letak, uk, fl, bytes(d[q + 20:k]).decode('utf-8', 'surrogateescape')))
                    q = k + 1
            except Exception:
                continue
            letak = mulai if flags & 0x80 else mulai + zinfo
            if flags & 0x200:
                letak = -(-letak // 16) * 16
            isi = []
            for u, c, fl in blok:
                isi.append((letak, c, u, fl))
                letak += c
            if letak + (zinfo if flags & 0x80 else 0) == panjang and q == len(d) \
                    and all(a + b <= sum(x[2] for x in isi) for a, b, _f, _n in bagian):
                return {'kepala': awal[:p], 'flags': flags, 'rata': mulai == rapi, 'blok': isi, 'bagian': bagian}
    return None


class _Isi:
    """Isi UnityFS yang sudah dibuka, dibaca per blok saat diperlukan."""

    def __init__(self, path, M):
        self.path, self.blok, self.awal, n = path, M['blok'], [], 0
        for _l, _c, u, _f in self.blok:
            self.awal.append(n)
            n += u
        self.simpan = {}                                    # beberapa blok terakhir

    def baca(self, a, n):
        out, i = [], bisect.bisect_right(self.awal, a) - 1
        with open(self.path, 'rb') as f:
            while n > 0 and i < len(self.blok):
                d = self.simpan.get(i)
                if d is None:
                    letak, c, u, fl = self.blok[i]
                    f.seek(letak)
                    d = _buka(f.read(c), u, fl)
                    if len(self.simpan) >= 4:
                        self.simpan.pop(next(iter(self.simpan)))
                    self.simpan[i] = d
                v = d[a - self.awal[i]:a - self.awal[i] + n]
                out.append(bytes(v))
                a, n, i = a + len(v), n - len(v), i + 1
        return b''.join(out)


class _Mentah(io.RawIOBase):
    """Satu bagian mentah sebagai aliran baca. `tambalan` = [(letak, byte)] yang menimpa isi aslinya."""

    def __init__(self, isi, letak, ukuran, tambalan=()):
        self.isi, self.letak, self.ukuran, self.tambalan, self.pos = isi, letak, ukuran, tambalan, 0

    def ambil(self, a, n):
        n = max(0, min(n, self.ukuran - a))
        d = self.isi.baca(self.letak + a, n) if n else b''
        for p, b in self.tambalan:
            if p < a + n and a < p + len(b):
                d = bytearray(d)
                x, y = max(p, a), min(p + len(b), a + n)
                d[x - a:y - a] = b[x - p:y - p]
        return bytes(d)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, n, dari=0):
        self.pos = max(0, n + (0, self.pos, self.ukuran)[dari])
        return self.pos

    def read(self, n=-1):
        d = self.ambil(self.pos, self.ukuran - self.pos if n is None or n < 0 else n)
        self.pos += len(d)
        return d


def muat(path):
    """Muat data.unity3d. None kalau susunannya tidak dikenal (pemanggil lalu memakai pemuat biasa)."""
    path = os.fspath(path)
    M = peta(path)
    if M is None or not M['blok']:
        return None
    import UnityPy
    from UnityPy.files import BundleFile
    from UnityPy.helpers.ImportHelper import parse_file
    from UnityPy.streams import EndianBinaryReader
    isi = _Isi(path, M)

    class Wadah(BundleFile):
        def read_fs(self, _reader):
            self.dataflags, self._block_info_flags, self._uses_block_alignment = M['flags'], M['blok'][0][3], M['rata']
            return M['bagian'], None

        def read_files(self, _reader, files):
            for letak, ukuran, flag, nama in files:
                r = _Mentah(isi, letak, ukuran)
                if nama.endswith(('.resS', '.resource')):
                    f = EndianBinaryReader(r)
                else:
                    f = parse_file(EndianBinaryReader(r.read()), self, nama)
                self.environment.register_cab(nama, f)
                f.flags = flag
                self.files[nama] = f

    env = UnityPy.Environment()
    env.path = os.path.dirname(os.path.abspath(path))
    with open(path, 'rb') as fh:
        env.file = Wadah(EndianBinaryReader(fh.read(512)), env, name=os.path.basename(path))
    env.files[os.path.basename(path)] = env.file
    return env


def isi_mentah(f):
    """Aliran _Mentah milik satu bagian mentah, atau bytes kalau filenya dimuat dengan pemuat biasa."""
    s = getattr(f, 'stream', None)
    return s if isinstance(s, _Mentah) else getattr(f, 'view', None) or f.bytes


def potong(x, ukuran=KEPING):
    """Isi mentah atau bytes, sepotong demi sepotong."""
    if isinstance(x, _Mentah):
        yield from (x.ambil(a, ukuran) for a in range(0, x.ukuran, ukuran))
    else:
        v = memoryview(x)
        yield from (v[a:a + ukuran] for a in range(0, len(v), ukuran))


def tambal(env, nama, L):
    """Ganti rentang byte di bagian mentah (mis. sharedassets0.assets.resS). L = [(letak, byte)]. Kembalikan isi barunya."""
    lama = env.file.files[nama]
    x = isi_mentah(lama)
    if isinstance(x, _Mentah):
        baru = _Mentah(x.isi, x.letak, x.ukuran, [*x.tambalan, *L])
    else:
        baru = bytearray(x)
        for p, b in L:
            baru[p:p + len(b)] = b
        baru = bytes(baru)
    env.file.files[nama] = pembaca(baru, lama.flags)
    return baru


def pembaca(isi, flags):
    """Bungkus byte / isi mentah sebagai satu bagian di dalam bundle. None kalau isinya None."""
    if isi is None:
        return None
    from UnityPy.streams import EndianBinaryReader
    f = EndianBinaryReader(isi)
    f.flags = flags
    return f


def sidik(x):
    """Sidik bytes atau isi mentah."""
    h = hashlib.blake2b(digest_size=16)
    for d in potong(x, 1 << 22):
        h.update(d)
    return h.digest()


# ---------------------------------------------------------------- menulis

def rata16(f):
    """True untuk Unity 6 (dan versi lain yang menaruh objek di kelipatan 16 byte). Sebelumnya cukup kelipatan 8, dan itu juga
    yang ditulis UnityPy."""
    return f.version[0] >= 2023 and all((o.byte_start - f.header.data_offset) % 16 == 0 for o in f.objects.values())


def susun_sf(f):
    """Byte SerializedFile f dengan objek yang sudah diubah (o.data), tanpa menyusun ulang sisanya.

    Objek yang tidak membesar diganti di tempat. Yang membesar ditaruh di ujung file, lalu tabel objek dan ukuran file di
    kepalanya dibetulkan. Objek lain tidak bergeser satu byte pun, jadi perataannya tetap seperti buatan Unity. Cara ini
    dipakai mod Volcano Princess (Unity 6000.0) dan jalan di game. None kalau susunan filenya tidak dikenal.
    """
    h, ubah = f.header, [o for o in f.objects.values() if o.data]             # belum diubah: None, atau b'' di UnityPy lama
    d = bytearray(f.reader.view if hasattr(f.reader, 'view') else f.reader.bytes)
    if all(len(o.data) == o.byte_size for o in ubah):
        for o in ubah:
            d[o.byte_start:o.byte_start + o.byte_size] = o.data
        return bytes(d)
    besar = h.version >= 22
    letak_uk, pola_uk = (24, '>q') if besar else (4, '>I')
    pola = h.endian + ('qqI' if besar else 'qII')                         # path_id, letak, ukuran; lalu nomor tipe (4 byte)
    if h.version < 17 or struct.unpack_from(pola_uk, d, letak_uk)[0] != len(d):
        return None
    L, n = list(f.objects.values()), struct.calcsize(pola + 'i')
    p = d.find(b''.join(struct.pack(pola + 'i', o.path_id, o.byte_start - h.data_offset, o.byte_size, o.type_id) for o in L),
               0, h.data_offset)
    if p < 0 or not any(struct.unpack_from(h.endian + 'i', d, p - 4 - k)[0] == len(L) for k in range(4)):
        return None
    nomor = {o.path_id: i for i, o in enumerate(L)}
    habis = max(o.byte_start + o.byte_size for o in L)
    if not any(d[habis:]):
        del d[habis:]                                                     # ganjalan nol dari penyimpanan sebelumnya
    for o in ubah:
        b, letak = bytes(o.data), o.byte_start
        if len(b) <= o.byte_size:
            d[letak:letak + o.byte_size] = b + bytes(o.byte_size - len(b))
        else:
            d += bytes((h.data_offset - len(d)) % 16)
            letak = len(d)
            d += b
        struct.pack_into(pola, d, p + n * nomor[o.path_id], o.path_id, letak - h.data_offset, len(b))
    if not besar and len(d) >= 1 << 32:
        return None
    struct.pack_into(pola_uk, d, letak_uk, len(d))
    return bytes(d)


def _ganjal(d, lama):
    """Tambah nol di ujung SerializedFile supaya selisih ukurannya kelipatan KEPING: bagian sesudahnya tetap jatuh di batas
    keping yang sama. Ukuran file yang tertulis di kepalanya ikut dibetulkan."""
    versi, = struct.unpack_from('>I', d, 8)
    letak, pola = (24, '>q') if versi >= 22 else (4, '>I')
    n = (lama - len(d)) % KEPING
    if not n or versi < 9 or struct.unpack_from(pola, d, letak)[0] != len(d):
        return d
    d = bytearray(d) + bytes(n)
    struct.pack_into(pola, d, letak, len(d))
    return bytes(d)


def _isi_bagian(f, lama):
    """Isi satu bagian yang akan ditulis. Bagian yang tidak diubah: byte aslinya, tidak disusun ulang."""
    if not hasattr(f, 'externals'):
        return isi_mentah(f)
    if not f.is_changed:
        return f.reader.view if hasattr(f.reader, 'view') else f.reader.bytes
    return _ganjal(susun_sf(f) or f.save(), lama)


def _keping(potongan):
    """Potong gabungan beberapa bagian menjadi keping 128 KiB, tanpa menggabungkan semuanya di memori."""
    simpan, n = [], 0
    for p in potongan:
        for v in potong(p):
            while len(v):
                k = min(KEPING - n, len(v))
                simpan.append(v[:k])
                n, v = n + k, v[k:]
                if n == KEPING:
                    yield b''.join(simpan)
                    simpan, n = [], 0
    if n:
        yield b''.join(simpan)


def simpan(env, src_path, out_path):
    """Tulis ulang data.unity3d dengan perubahan sesedikit mungkin.

    File ini dibaca mesin Unity saat game mulai, jadi tata letak dan jenis kompresi aslinya dipertahankan. Bagian yang tidak
    diubah (level lain, gambar, suara) tetap identik, dan blok terkompresi yang isinya sama disalin apa adanya dari file asli.
    Karena itu patch_rentang.py bisa membuat patch kecil. Kembalikan ukuran hasil, atau None kalau susunannya tidak dikenal.
    """
    b, M = env.file, peta(src_path)
    if M is None or [x[3] for x in M['bagian']] != list(b.files):
        return None
    # jenis kompresi asli dipertahankan; LZMA dan tanpa kompresi ditulis sebagai LZ4HC (sama-sama dibaca Unity)
    flags, padat = M['flags'], [x[3] for x in M['blok'] if x[3] & 0x3F in (2, 3)]
    bendera = max(set(padat), key=padat.count) if padat else 3
    if flags & 0x3F not in (2, 3):
        flags = flags & ~0x3F | 3
    # susunan isi yang baru: urutan dan jarak antarbagian sama seperti aslinya
    potongan, letak_baru, pos, habis = [], {}, 0, 0
    for i in sorted(range(len(M['bagian'])), key=lambda i: M['bagian'][i][:2]):
        letak, ukuran, _fl, nama = M['bagian'][i]
        if letak < habis:
            return None
        isi = _isi_bagian(b.files[nama], ukuran)
        n = isi.ukuran if isinstance(isi, _Mentah) else len(isi)
        potongan += [bytes(letak - habis), isi]
        pos += letak - habis
        letak_baru[i] = (pos, n)
        pos, habis = pos + n, letak + ukuran
    potongan.append(bytes(sum(x[2] for x in M['blok']) - habis))
    out_path = os.fspath(out_path)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.tmp_', dir=os.path.dirname(os.path.abspath(out_path)))
    try:
        with os.fdopen(fd, 'wb') as fo, open(src_path, 'rb') as fi:
            kamus = {}                                                    # isi keping -> blok terkompresi di file asli
            for letak, c, u, fl in M['blok']:
                fi.seek(letak)
                kamus.setdefault(sidik(_buka(fi.read(c), u, fl)), (letak, c, fl))
            blok = []
            for d in _keping(potongan):
                lama = kamus.get(sidik(d))
                if lama:
                    blok.append((len(d), lama[1], lama[2], lama[0]))
                    continue
                z = _padatkan(d)
                blok.append((len(d), len(z), bendera, z) if len(z) < len(d) else (len(d), len(d), bendera & ~0x3F, d))
            info = [bytes(16), struct.pack('>i', len(blok))] + [struct.pack('>IIH', *x[:3]) for x in blok]
            info.append(struct.pack('>i', len(M['bagian'])))
            for i, (_l, _u, fl, nama) in enumerate(M['bagian']):
                info.append(struct.pack('>QQI', *letak_baru[i], fl) + nama.encode('utf-8', 'surrogateescape') + b'\0')
            info = b''.join(info)
            z = _padatkan(info)
            awal = bytearray(M['kepala'] + struct.pack('>QIII', 0, len(z), len(info), flags))
            if M['rata']:
                awal += bytes(-len(awal) % 16)
            if not flags & 0x80:
                awal += z
            if flags & 0x200:
                awal += bytes(-len(awal) % 16)
            total = len(awal) + sum(x[1] for x in blok) + (len(z) if flags & 0x80 else 0)
            struct.pack_into('>Q', awal, len(M['kepala']), total)
            fo.write(awal)
            for _u, c, _fl, isi in blok:
                if isinstance(isi, int):
                    fi.seek(isi)
                    isi = fi.read(c)
                fo.write(isi)
            if flags & 0x80:
                fo.write(z)
        os.chmod(tmp, 0o644)
        os.replace(tmp, out_path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return total
