# -*- coding: utf-8 -*-
"""Pustaka baca antarmuka Unity (UI Text dan TextMeshPro) tanpa typetree. Dipakai teks_ui.py dan unity_string_mb.py.

Isinya: komponen teks (isi, ukuran, perataan, cara membungkus), posisi kotak RectTransform, dan lebar huruf
dari font game sendiri. Semua dibaca dari byte mentah; tidak ada kode game yang dijalankan.

Susunan yang dikenali (dicocokkan dengan 13 set file game, Unity 2019.2 sampai 6000.0):
- UI Text   : m_Text = string terakhir di objek, FontData 44 byte tepat di depannya.
- TextMeshPro: dikenali dari blok m_fontSize/m_fontSizeBase/m_fontWeight/m_enableAutoSizing. Letak
  m_enableWordWrapping beda per versi: +56 (TMP 2.0), +60 (TMP 1.x), +64 (TMP 2.1 ke atas).
Komponen teks yang susunannya tidak dikenal dicatat di Adegan.gagal, supaya alat bisa memberi tahu, bukan melewatkannya.
"""
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_util as U  # noqa: E402

KELAS_TEKS = ('Text', 'TextMeshProUGUI', 'TextMeshPro')
_VAL_TMP = {256: 0, 512: 1, 1024: 2, 2048: 1, 4096: 1, 8192: 1}   # atas, tengah, bawah
_HAL_TMP = {1: 0, 2: 1, 4: 2, 8: 0, 16: 0, 32: 1}                 # kiri, tengah, kanan


def _i(b, p):
    return struct.unpack_from('<i', b, p)[0]


def _f(b, p):
    return struct.unpack_from('<f', b, p)[0]


def _q(b, p):
    return struct.unpack_from('<q', b, p)[0]


def rapat(n):
    return (n + 3) & ~3


def baca_str(b, p):
    """String Unity di posisi p -> (teks, posisi setelah perataan). ValueError kalau bukan string."""
    if p + 4 > len(b):
        raise ValueError('habis')
    n = _i(b, p)
    if n < 0 or p + 4 + n > len(b):
        raise ValueError('panjang')
    return b[p + 4:p + 4 + n].decode('utf-8'), p + 4 + rapat(n)


# ---------------------------------------------------------------- komponen teks

def cari_teks_ui(b):
    """UI Text: -> (offset m_Text, teks) atau None. FontData = 10 int + jarak baris (float) tepat di depannya."""
    n = len(b)
    for off in range(n - 4, 71, -4):
        L = _i(b, off)
        if L < 0 or off + 4 + rapat(L) != n:
            continue
        v = struct.unpack_from('<10i', b, off - 44)
        ls = _f(b, off - 4)
        if 0 <= v[0] <= 2000 and 0 <= v[1] <= 3 and v[2] in (0, 1) and 0 <= v[5] <= 8 and v[6] in (0, 1) \
                and v[7] in (0, 1) and v[8] in (0, 1) and v[9] in (0, 1) and -100 <= ls <= 100:
            try:
                return off, b[off + 4:off + 4 + L].decode('utf-8')
            except UnicodeDecodeError:
                continue
    return None


def cari_teks_ui_turunan(b, cek):
    """Kelas turunan UI Text: m_Text diikuti kolom milik kelas itu, jadi bukan string terakhir. Karena letaknya tidak
    pasti, hanya diterima kalau penunjuk font-nya terbukti menunjuk objek Font."""
    for off in range(72, len(b) - 3, 4):
        L = _i(b, off)
        if L < 0 or off + 4 + rapat(L) > len(b):
            continue
        v, ls = struct.unpack_from('<10i', b, off - 44), _f(b, off - 4)
        if 0 <= v[0] <= 2000 and 0 <= v[1] <= 3 and v[2] in (0, 1) and 0 <= v[5] <= 8 and v[6] in (0, 1) \
                and v[7] in (0, 1) and v[8] in (0, 1) and v[9] in (0, 1) and -100 <= ls <= 100 \
                and _q(b, off - 52) and cek(_i(b, off - 56), _q(b, off - 52), 'Font'):
            try:
                return off, b[off + 4:off + 4 + L].decode('utf-8')
            except UnicodeDecodeError:
                continue
    return None


def cari_ukuran_tmp(b, mulai=32):
    """TextMeshPro: -> (posisi m_fontSize, varian, posisi m_enableWordWrapping) atau None.

    Varian: 'B' = TMP 2.1 ke atas (perataan dipecah dua, bungkus di +64); 'A' = TMP 2.0 (+56); 'L' = TMP 1.x (+60, ada
    m_isAlignmentEnumConverted di +32, dan perataannya bisa masih memakai penomoran lama 0..23).
    """
    def bungkus_ok(p, rasio_wajib):
        if p + 12 > len(b):
            return False
        w, o = _i(b, p), _i(b, p + 8)
        r = _f(b, p + 4)
        return 0 <= w <= 3 and 0 <= o <= 7 and (0.001 <= r <= 1 or (r == 0 and not rasio_wajib))

    for i in range(mulai, len(b) - 76, 4):
        w, auto = struct.unpack_from('<ii', b, i + 8)
        if w not in range(100, 1000, 100) or auto not in (0, 1):
            continue
        a, dasar = struct.unpack_from('<ff', b, i)
        mn, mx = struct.unpack_from('<ff', b, i + 16)
        gaya, h, v = struct.unpack_from('<iii', b, i + 24)
        if not (0.001 <= a <= 20000 and -100 <= dasar <= 20000 and 0 <= mn <= 20000 and 0 <= mx <= 40000
                and 0 <= gaya < 4096):
            continue
        if h in _HAL_TMP and v in _VAL_TMP:
            if bungkus_ok(i + 64, False):
                return i, 'B', i + 64
            continue
        gabung = (h & 0xFF00) in _VAL_TMP and (h & 0xFF) in _HAL_TMP and h < 0x4000
        if not gabung and not 0 <= h <= 23:
            continue
        # m_wordWrappingRatios hampir selalu 0,4: letaknya yang menentukan versinya
        for p, var in ((i + 56, 'A'), (i + 60, 'L'), (i + 52, 'L')):
            if bungkus_ok(p, True):
                return i, var, p
        # rasio 0: tentukan dari tanda konversi perataan atau dari nilai bungkus itu sendiri
        if bungkus_ok(i + 60, False) and (v == 1 or not gabung or _i(b, i + 60) == 1):
            return i, 'L', i + 60
        if gabung and bungkus_ok(i + 56, False):
            return i, 'A', i + 56
    return None


def cari_teks_tmp(b, cek=None):
    """TextMeshPro: -> (offset m_text, teks, posisi m_fontSize, varian, posisi bungkus) atau None.

    Di antara m_text dan m_fontSize ada dua daftar material (biasanya kosong), jadi beberapa letak bisa tampak cocok.
    cek(file_id, path_id, tipe) -> True/False/None dipakai untuk memastikan penunjuk font dan material memang benar.
    """
    k = cari_ukuran_tmp(b)
    if not k:
        return None
    fs, var, wr = k
    # jarak m_text ke m_fontSize. Jarak kedua dst. untuk versi yang kolomnya lebih sedikit/banyak: dipakai hanya kalau
    # penunjuk font dan materialnya terbukti, atau (filenya tidak tersedia) teksnya pas sampai ke batas kolom.
    jarak, best = ((192, 188, 196) if var == 'B' else (180, 176, 184, 172)), None
    for dasar, total, m1 in ((d, t, m) for d in jarak for t in range(0, 9) for m in range(0, t + 1)):
        if best and dasar != jarak[0]:
            break
        e = fs - dasar - 12 * total          # posisi tepat setelah m_text
        if e < 36 or _i(b, e) not in (0, 1) or _i(b, e + 28) != m1 or _i(b, e + 44 + 12 * m1) != total - m1:
            continue
        nilai = 0
        for q, tipe in ((e + 4, 'MonoBehaviour'), (e + 16, 'Material')):
            fi, pid = _i(b, q), _q(b, q + 4)
            r = False if fi < 0 or (pid == 0 and fi) else None if pid == 0 else cek(fi, pid, tipe) if cek else None
            nilai += -10 if r is False else 2 if r else 0
        if nilai < 0 or (best and nilai <= best[0]):
            continue
        hasil = (e - 4, '') if _i(b, e - 4) == 0 else None
        for o in range(e - 8, 31, -4) if hasil is None else ():
            L = _i(b, o)
            if L > 0 and o + 4 + rapat(L) == e:
                try:
                    hasil = (o, b[o + 4:o + 4 + L].decode('utf-8'))
                    break
                except UnicodeDecodeError:
                    pass
        if hasil and (dasar == jarak[0] or nilai >= 4 or (nilai == 0 and hasil[1].strip())):
            best = (nilai, hasil)
    return (best[1][0], best[1][1], fs, var, wr) if best else None


class Label:
    """Satu komponen teks. Ukuran dan jarak dalam satuan lokal kotaknya."""
    __slots__ = ('file', 'pid', 'go', 'kelas', 'teks', 'off', 'ukuran', 'mn', 'mx', 'auto', 'hal', 'val', 'bungkus',
                 'potong', 'jarak', 'font', 'tebal', 'cs', 'ws', 'pos', 'pos_bungkus', 'aktif', 'rich')

    def salin(self):
        x = Label()
        for k in self.__slots__:
            setattr(x, k, getattr(self, k))
        return x


def urai_label(b, kelas=None, cek=None):
    """Byte mentah MonoBehaviour -> Label atau None. kelas=None: tebak dari susunannya (TextMeshPro dulu, polanya
    paling ketat)."""
    if kelas is None:
        x = urai_label(b, 'TextMeshProUGUI', cek)
        if x is not None:
            return x
        x = urai_label(b, 'Text', cek)
        if x is None or not (0 <= x.ukuran <= 1000 and 0 <= x.mn <= x.mx <= 1000 and 0.05 <= x.jarak <= 10) or '\0' in x.teks:
            return None
        if x.ukuran:
            ada = x.font[1] or x.teks.strip()
        else:                                       # ukuran 0 itu sah (ukuran bawaan font), tetapi syaratnya diperketat
            ada = x.font[1] and x.teks.strip() and x.mx >= 1
        return x if ada else None
    x = Label()
    x.file = x.pid = None
    x.go = _q(b, 4)
    x.aktif = bool(b[12])
    if kelas in ('Text', 'TurunanText'):
        r = cari_teks_ui(b) if kelas == 'Text' else cari_teks_ui_turunan(b, cek)
        if r:
            off, t = r
            v = struct.unpack_from('<10i', b, off - 44)
            x.kelas, x.teks, x.off, x.pos, x.pos_bungkus = 'Text', t, off, off - 44, off - 12
            x.ukuran, x.auto, x.mn, x.mx = float(v[0]), bool(v[2]), float(v[3]), float(v[4])
            x.hal, x.val = v[5] % 3, v[5] // 3
            x.rich, x.bungkus, x.potong = bool(v[7]), v[8] == 0, v[9] == 0
            x.jarak, x.font = _f(b, off - 4), (_i(b, off - 56), _q(b, off - 52))
            x.tebal, x.cs, x.ws = bool(v[1] & 1), 0.0, 0.0
            return x
        return None
    r = cari_teks_tmp(b, cek)
    if not r:
        return None
    off, t, fs, var, wr = r
    e = off + 4 + rapat(len(t.encode('utf-8')))
    x.kelas, x.teks, x.off, x.pos, x.pos_bungkus = kelas, t, off, fs, wr
    a, dasar = struct.unpack_from('<ff', b, fs)
    w, auto = struct.unpack_from('<ii', b, fs + 8)
    x.mn, x.mx = struct.unpack_from('<ff', b, fs + 16)
    gaya, h, v = struct.unpack_from('<iii', b, fs + 24)
    x.auto = bool(auto)
    x.ukuran = a
    if var == 'B':
        x.hal, x.val = _HAL_TMP[h], _VAL_TMP[v]
    elif h >= 256:
        x.hal, x.val = _HAL_TMP[h & 0xFF], _VAL_TMP[h & 0xFF00]
    else:                                                          # penomoran lama: TopLeft 0, Top 1, ... Capline 21
        x.hal, x.val = (0, 1, 2, 0)[h % 4], (0, 1, 2, 1, 1, 1)[h // 4]
    x.cs, x.ws, x.jarak = struct.unpack_from('<fff', b, wr - 24)   # jarak huruf, kata, baris
    x.bungkus = _i(b, wr) in (1, 2)
    x.potong = _i(b, wr + 8) != 0
    x.font = (_i(b, e + 4), _q(b, e + 8))
    x.tebal = bool(gaya & 1) or w >= 700
    x.rich = True
    return x


# ---------------------------------------------------------------- huruf

_ARIAL = dict(zip(map(chr, range(32, 127)), (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556,
    556, 556, 556, 556, 278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667,
    556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556,
    556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722,
    500, 500, 500, 334, 260, 334, 584)))


class Huruf:
    """Lebar huruf per satuan ukuran font. nama='' dan pasti=False berarti perkiraan (lebar Arial)."""

    def __init__(self, nama='', adv=None, tinggi=1.15, naik=0.9, turun=0.25, pasti=False, bawaan=16):
        self.nama, self._adv, self.tinggi, self.naik, self.turun, self.pasti = nama, adv or {}, tinggi, naik, turun, pasti
        self.bawaan = bawaan                              # dipakai UI Text yang m_FontSize-nya 0

    def adv(self, c):
        v = self._adv.get(c)
        if v is not None:
            return v
        if ord(c) >= 0x2E80:
            return 1.0
        return _ARIAL.get(c, 556) / 1000


def huruf_ttf(data, nama, tinggi):
    import io
    from fontTools.ttLib import TTFont
    t = TTFont(io.BytesIO(data), lazy=True, fontNumber=0)
    u = t['head'].unitsPerEm
    h = t['hmtx'].metrics
    adv = {chr(k): h[g][0] / u for k, g in t.getBestCmap().items() if g in h}
    hh = t['hhea']
    return Huruf(nama, adv, tinggi or (hh.ascent - hh.descent + hh.lineGap) / u, hh.ascent / u, -hh.descent / u, True)


def huruf_tmp(b, nama=''):
    """TMP_FontAsset (byte mentah) -> Huruf atau None. Tabel glyph dan karakter dicari dari polanya."""
    n = len(b)
    for g in range(100, n - 60, 4):
        jml = _i(b, g)
        if not 1 <= jml <= 70000:
            continue
        for lebar in (48, 52):
            akhir = g + 4 + jml * lebar
            if akhir + 4 > n:
                continue
            m = _i(b, akhir)
            if not 1 <= m <= 70000 or akhir + 4 + m * 16 > n:
                continue
            c0 = struct.unpack_from('<iIIf', b, akhir + 4)
            c1 = struct.unpack_from('<iIIf', b, akhir + 4 + (m - 1) * 16)
            if not all(c[0] in (0, 1) and 0 < c[1] < 0x110000 and 0.01 <= c[3] <= 100 for c in (c0, c1)):
                continue
            G = {}
            for k in range(jml):
                p = g + 4 + k * lebar
                skala = _f(b, p + 40)
                if not 0.01 <= skala <= 100:
                    G = None
                    break
                G[struct.unpack_from('<I', b, p)[0]] = _f(b, p + 20) * skala
            if not G:
                continue
            naik, turun, tinggi = _f(b, g - 56), _f(b, g - 40), _f(b, g - 60)
            pt, sk = _i(b, g - 68), _f(b, g - 64)
            if not (1 <= pt <= 5000 and 0.01 <= sk <= 100):       # versi baru punya m_UnitsPerEM di antaranya
                pt, sk = _i(b, g - 72), _f(b, g - 68)
                if not 1 <= pt <= 5000:
                    pt = _f(b, g - 72)
            if not (1 <= pt <= 5000 and 0.01 <= sk <= 100 and 0 < tinggi < 20000):
                continue
            adv = {}
            for k in range(m):
                _, uni, gi, s = struct.unpack_from('<iIIf', b, akhir + 4 + k * 16)
                if gi in G and uni < 0x110000:
                    adv[chr(uni)] = G[gi] * s * sk / pt
            if adv:
                return Huruf(nama, adv, tinggi * sk / pt, naik * sk / pt, abs(turun) * sk / pt, True)
    return None


# ---------------------------------------------------------------- data game

def mentah(o):
    return bytes(o.get_raw_data())


def kepala(o, n=32):
    """n byte pertama objek (tanpa memuat objek besar seutuhnya)."""
    o.reset()
    return bytes(o.reader.read_bytes(min(n, o.byte_size)))


class Adegan:
    """Satu SerializedFile (level, .assets, atau isi bundle): pohon objek, kotak, dan label."""

    def __init__(self, data, nama, sf):
        self.data, self.nama, self.sf = data, nama, sf
        self.obj = sf.objects
        self.ext = [os.path.basename((getattr(e, 'path', '') or getattr(e, 'name', '') or '').replace('\\', '/'))
                    for e in sf.externals]
        self.tr, self.go, self.g2t, self.anak, self.mb, self.kanvas = {}, {}, {}, {}, {}, {}
        self._geo, self.mesh, self.gagal, self.gambar = {}, [], [], set()
        for pid, o in self.obj.items():
            t = o.type.name
            if t in ('Transform', 'RectTransform'):
                b = mentah(o)
                ekor = 40 if t == 'RectTransform' else 0
                g, bapak = _q(b, 4), _q(b, len(b) - ekor - 8)
                r = struct.unpack_from('<10f', b, len(b) - 40) if ekor else None
                self.tr[pid] = (g, bapak, r, struct.unpack_from('<fff', b, 40), struct.unpack_from('<fff', b, 28))
                self.g2t[g] = pid
                if bapak:
                    self.anak.setdefault(bapak, []).append(pid)
            elif t == 'GameObject':
                b = mentah(o)
                n = _i(b, 0)
                try:
                    nm, p = baca_str(b, 8 + 12 * n)
                    self.go[pid] = (nm, bool(b[p + 2]))
                except (ValueError, IndexError, UnicodeDecodeError):
                    self.go[pid] = ('?', True)
            elif t == 'Canvas':
                self.kanvas[_q(kepala(o), 4)] = _i(kepala(o), 16)
            elif t == 'MonoBehaviour':
                b = kepala(o)
                if len(b) >= 32:
                    self.mb.setdefault(_q(b, 4), []).append((pid, self._kelas(b), o, bool(b[12])))
            elif t == 'TextMesh':
                self.mesh.append(pid)
            elif t == 'CanvasRenderer':
                self.gambar.add(_q(kepala(o), 4))
        self.latar = {g for g, L in self.mb.items() for _, k, _, on in L if k in ('Image', 'RawImage') and on}
        self.tata = {g for g, L in self.mb.items() for _, k, _, on in L if k and k.endswith('LayoutGroup') and on}
        self.pas = {}
        for g, L in self.mb.items():
            for _, k, o, on in L:
                if k == 'ContentSizeFitter' and on and o.byte_size >= 40:
                    self.pas[g] = struct.unpack_from('<ii', mentah(o), 32)

    def _kelas(self, b):
        fi, pid = _i(b, 16), _q(b, 20)
        if not pid:
            return None
        asal = self.nama if fi == 0 else self.ext[fi - 1] if 0 < fi <= len(self.ext) else ''
        return self.data.skrip(asal, self.sf if fi == 0 else None).get(pid)

    def _cek(self, fi, pid, tipe):
        """penunjuk (file, path_id) memang objek bertipe itu? None kalau filenya tidak tersedia."""
        if fi == 0:
            f = self.sf
        elif 0 < fi <= len(self.ext):
            f = self.data._cari_sf(self.ext[fi - 1])
            if f is None:
                return None
        else:
            return False
        o = f.objects.get(pid)
        return o is not None and o.type.name == tipe

    def _turunan(self, b):
        """Kelas buatan game yang mewarisi Text/TextMeshProUGUI -> Label, hanya kalau font-nya terbukti; selain itu None."""
        x = urai_label(b, 'TextMeshProUGUI', self._cek)
        if x and x.font[1] and self._cek(*x.font, 'MonoBehaviour'):
            return x
        return urai_label(b, 'TurunanText', self._cek)

    def labels(self):
        """Semua komponen teks (termasuk yang kosong). Yang susunannya tidak dikenal masuk ke self.gagal."""
        out, self.gagal = [], []
        for g, L in self.mb.items():
            for pid, k, o, _ in L:
                if k is not None and k not in KELAS_TEKS:
                    x = self._turunan(mentah(o)) if g in self.gambar and 120 <= o.byte_size <= 60000 else None
                    if x:
                        x.file, x.pid = self.nama, pid
                        out.append(x)
                    continue
                if k is None and not 120 <= o.byte_size <= 60000:
                    continue
                x = urai_label(mentah(o), k, self._cek)
                if x is None:
                    if k is not None:
                        self.gagal.append((pid, k))
                    continue
                x.file, x.pid = self.nama, pid
                out.append(x)
        return out

    def jalur(self, g):
        n, t, lihat = [], self.g2t.get(g), 0
        while t in self.tr and lihat < 64:
            n.append(self.go.get(self.tr[t][0], ('?',))[0])
            t = self.tr[t][1]
            lihat += 1
        return '/'.join(reversed(n))

    def nyala(self, g):
        """aktif di hierarki (semua leluhurnya aktif)?"""
        t, lihat = self.g2t.get(g), 0
        while t in self.tr and lihat < 64:
            if not self.go.get(self.tr[t][0], ('', True))[1]:
                return False
            t = self.tr[t][1]
            lihat += 1
        return True

    def _akar(self, t, r):
        g = self.tr[t][0]
        if g in self.kanvas and self.kanvas[g] != 2:
            lw, lt = 1920.0, 1080.0
            for _, k, o, _ in self.mb.get(g, ()):
                if k == 'CanvasScaler' and o.byte_size >= 60:
                    b = mentah(o)
                    mode = _i(b, 32)
                    fak, rw, rh = _f(b, 40), _f(b, 44), _f(b, 48)
                    cocok, imb = _i(b, 52), _f(b, 56)
                    if mode == 1 and rw > 0 and rh > 0:
                        a, c = 1920 / rw, 1080 / rh
                        s = a ** (1 - imb) * c ** imb if cocok == 0 else min(a, c) if cocok == 1 else max(a, c)
                        lw, lt = 1920 / s, 1080 / s
                    elif mode == 0 and fak > 0:
                        lw, lt = 1920 / fak, 1080 / fak
            return (lw, lt, 0.0, 0.0, 1.0, 1.0)
        return (r[6] if r[6] > 0 else 1920.0, r[7] if r[7] > 0 else 1080.0, 0.0, 0.0, 1.0, 1.0)

    def kotak(self, t):
        """RectTransform -> (lebar, tinggi, x kiri, y bawah, skala x, skala y) dalam satuan kanvas (y ke atas)."""
        rantai = []
        while t in self.tr and t not in self._geo and len(rantai) < 200:
            rantai.append(t)
            t = self.tr[t][1]
        for t in reversed(rantai):
            _, bapak, r, sk, lp = self.tr[t]
            if r is None:                                     # Transform biasa: kotak induk dianggap nol
                P = self._geo.get(bapak, (0.0, 0.0, 0.0, 0.0, 1.0, 1.0))
                self._geo[t] = (0.0, 0.0, P[2] + lp[0] * P[4], P[3] + lp[1] * P[5], P[4] * (sk[0] or 1), P[5] * (sk[1] or 1))
                continue
            if bapak not in self._geo or (self.tr[t][0] in self.kanvas and self.tr[bapak][2] is None):
                self._geo[t] = self._akar(t, r)                # akar prefab, atau kanvas di bawah Transform biasa
                continue
            P = self._geo[bapak]
            sx, sy = P[4] * sk[0], P[5] * sk[1]
            w, h = r[6] + (r[2] - r[0]) * P[0], r[7] + (r[3] - r[1]) * P[1]
            ax = (r[0] + (r[2] - r[0]) * r[8]) * P[0] + r[4]
            ay = (r[1] + (r[3] - r[1]) * r[9]) * P[1] + r[5]
            self._geo[t] = (w, h, P[2] + ax * P[4] - r[8] * w * sx, P[3] + ay * P[5] - r[9] * h * sy, sx, sy)
        return self._geo.get(rantai[0] if rantai else t)

    def huruf(self, x):
        fi, pid = x.font
        asal = self.nama if fi == 0 else self.ext[fi - 1] if 0 < fi <= len(self.ext) else ''
        return self.data.huruf(asal, pid, self.sf if fi == 0 else None)


class Data:
    """Folder <Game>_Data (file lepas atau data.unity3d), atau satu file (level / .assets / bundle).

    cadangan = folder data asli, dipakai untuk mencari skrip dan font kalau folder mod hanya berisi file yang berubah.
    """

    def __init__(self, path, cadangan=None):
        self.path = Path(path)
        self.folder = self.path if self.path.is_dir() else self.path.parent
        c = Path(cadangan) if cadangan else None
        self.cadangan = c if c is None or c.is_dir() else c.parent
        self._skrip, self._huruf, self._env = {}, {}, {}

    def berkas(self):
        if self.path.is_file():
            return [self.path]
        fs = sorted(self.path.glob('level*')) + sorted(self.path.glob('sharedassets*.assets')) \
            + sorted(self.path.glob('resources.assets'))
        fs = [f for f in fs if f.is_file() and f.suffix not in ('.resS', '.resource')]
        satu = self.path / 'data.unity3d'                    # game yang datanya dikemas dalam satu file
        return fs or ([satu] if satu.is_file() else [])

    @staticmethod
    def serial(env, berkas):
        """{nama bagian: SerializedFile}, namanya sama dengan Adegan.nama"""
        return U.bagian(env, berkas)

    def adegan(self, berkas):
        S = self.serial(U.load(berkas), berkas)
        if len(S) == 1:
            return [Adegan(self, *next(iter(S.items())))]
        self._env.update(S)
        return [Adegan(self, nm, f) for nm, f in sorted(S.items())]

    def _cari_sf(self, nama):
        if nama in self._env:
            return self._env[nama]
        hasil = None
        for d in [q for f in (self.folder, self.cadangan) if f for q in (f, f / 'Resources')]:
            p = d / nama
            if nama and p.is_file():
                try:
                    S = self.serial(U.load(p), p)
                    hasil = next(iter(S.values())) if S else None
                except Exception:
                    pass
                break
        self._env[nama] = hasil
        return hasil

    def skrip(self, asal, sf=None):
        """{path_id MonoScript: nama kelas} untuk satu file."""
        if asal not in self._skrip:
            f = sf or self._cari_sf(asal)
            m = {}
            for pid, o in (f.objects.items() if f else ()):
                if o.type.name == 'MonoScript':
                    try:
                        m[pid] = o.read().m_ClassName
                    except Exception:
                        pass
            self._skrip[asal] = m
        return self._skrip[asal]

    def huruf(self, asal, pid, sf=None):
        k = (asal, pid)
        if k not in self._huruf:
            self._huruf[k] = self._muat_huruf(asal, pid, sf) or Huruf()
        return self._huruf[k]

    def _muat_huruf(self, asal, pid, sf):
        f = sf or self._cari_sf(asal)
        o = f.objects.get(pid) if f and pid else None
        if o is None:
            return None
        try:
            if o.type.name == 'Font':
                d = o.read()
                isi = bytes(x & 0xFF for x in d.m_FontData) if d.m_FontData else b''
                rasio = d.m_LineSpacing / d.m_FontSize if d.m_FontSize else 0
                bawaan = d.m_FontSize if 1 <= d.m_FontSize <= 1000 else 16
                h = huruf_ttf(isi, d.m_Name, rasio if 0.5 < rasio < 4 else 0) if len(isi) > 100 else Huruf(d.m_Name)
                h.bawaan = bawaan
                return h
            b = mentah(o)
            return huruf_tmp(b, baca_str(b, 28)[0])
        except Exception:
            return None


# ---------------------------------------------------------------- menyusun baris

TAG = re.compile(r'<(/?)([a-zA-Z][\w-]*|#[0-9A-Fa-f]{3,8})(?:\s*=\s*("[^"]*"|[^<>]*))?[^<>]*>')
TAG_UI = {'b', 'i', 'size', 'color', 'material', 'quad'}


def urai(teks, x, ukuran):
    """teks bertag -> list baris; tiap baris list (huruf, ukuran, tebal)."""
    out, uk, tb, p = [[]], [ukuran], [x.tebal], 0
    tmp = x.kelas != 'Text'
    potong = list(TAG.finditer(teks)) if x.rich else []
    for m in potong + [None]:
        for c in teks[p:m.start()] if m else teks[p:]:
            if c == '\n' or c == '\v':
                out.append([])
            elif c not in '\r\u200b\ufeff':
                out[-1].append((c, uk[-1], tb[-1]))
        if not m:
            break
        p = m.end()
        nm, isi = m[2].lower(), (m[3] or '').strip('" ')
        if not tmp and nm not in TAG_UI:                  # UI Text menampilkan tag yang tidak dikenal apa adanya
            out[-1] += [(c, uk[-1], tb[-1]) for c in m[0]]
        elif nm == 'size':
            if m[1]:
                if len(uk) > 1:
                    uk.pop()
            else:
                a = re.match(r'[+-]?\d*\.?\d+', isi)
                v = float(a[0]) if a else uk[-1]
                uk.append(ukuran * v / 100 if isi.endswith('%') else uk[-1] + v if isi[:1] in '+-' else v)
        elif nm == 'b':
            if m[1]:
                if len(tb) > 1:
                    tb.pop()
            else:
                tb.append(True)
        elif nm == 'br' and tmp:
            out.append([])
        elif nm == 'sprite' and tmp:
            out[-1].append(('\u3000', uk[-1], False))
    return out


def lebar_huruf(x, f, c, z, tebal):
    a = f.adv(c) * z
    if x.kelas != 'Text':
        a += (x.cs + (x.ws if c == ' ' else 0) + (7 if tebal else 0)) * z / 100
        if x.kelas == 'TextMeshPro':
            a *= 0.1
    return a


def susun(x, f, teks, ukuran, w):
    """-> list baris (lebar tampak, ukuran huruf terbesar, lebar dengan spasi ujung). w = lebar kotak untuk membungkus."""
    R = []
    for b in urai(teks, x, ukuran):
        if not b:
            R.append((0.0, ukuran, 0.0))
            continue
        kata, k = [], []
        for c, z, t in b:
            k.append((c, z, lebar_huruf(x, f, c, z, t)))
            if c in ' \t-' or ord(c) >= 0x2E80:
                kata.append(k)
                k = []
        if k:
            kata.append(k)
        pos = tampak = mz = 0.0
        for k in kata:
            penuh = sum(a for _, _, a in k)
            inti = sum(a for c, _, a in k if c not in ' \t')
            if x.bungkus and pos > 0 and pos + inti > w + 0.01:
                R.append((tampak, mz or ukuran, pos))
                pos = tampak = mz = 0.0
            if x.bungkus and inti > w + 0.01 and len(k) > 1:          # satu kata lebih lebar dari kotak: terpenggal
                for c, z, a in k:
                    if pos > 0 and pos + a > w + 0.01:
                        R.append((tampak, mz or ukuran, pos))
                        pos = tampak = mz = 0.0
                    pos += a
                    mz = max(mz, z)
                    if c not in ' \t':
                        tampak = pos
                continue
            if inti > 0:
                tampak = pos + inti if k[0][0] not in ' \t' else pos + penuh
            pos += penuh
            mz = max([mz] + [z for _, z, _ in k])
        R.append((tampak, mz or ukuran, pos))
    return R


def tinggi_baris(x, f, R):
    """-> (tinggi total, [atas tiap baris dari puncak blok], [tinggi alami tiap baris])."""
    kecil = 0.1 if x.kelas == 'TextMeshPro' else 1.0
    H = [(f.tinggi if x.kelas == 'Text' else f.naik + f.turun) * z * kecil for _, z, _ in R]
    atas, y = [], 0.0
    for k, (_, z, _) in enumerate(R):
        if k:
            y += (f.tinggi * z * x.jarak) if x.kelas == 'Text' else (f.tinggi + x.jarak / 100) * z * kecil
        atas.append(y)
    return (atas[-1] + H[-1] if R else 0.0), atas, H


def kata_terpanjang(x, f, teks, ukuran):
    m = 0.0
    for b in urai(teks, x, ukuran):
        s = 0.0
        for c, z, t in b:
            if c in ' \t-' or ord(c) >= 0x2E80:
                m, s = max(m, s), 0.0
            else:
                s += lebar_huruf(x, f, c, z, t)
        m = max(m, s)
    return m


def ukuran_pas(x, f, teks, w, h, mn, mx, wajib_lebar=False):
    """Ukuran terbesar di [mn, mx] yang muat di kotak w x h (meniru Best Fit / Auto Size).

    Best Fit milik UI Text tidak membatasi lebar kalau teksnya boleh luber ke samping, jadi label seperti itu tetap
    besar dan keluar kotak. wajib_lebar=True: lebar tetap dihitung (dipakai untuk mencari saran ukuran).
    """
    z, mn = float(mx), max(float(mn), 0.1)
    langkah = 1.0 if x.kelas == 'Text' else max(0.05, mx / 400)
    batas_lebar = wajib_lebar or x.kelas != 'Text' or x.bungkus
    tol = 0.05 if x.kelas == 'TextMeshPro' else 0.5
    while z >= mn - 1e-6:
        R = susun(x, f, teks, z, w)
        if tinggi_baris(x, f, R)[0] <= h * 1.001 + tol \
                and (not batas_lebar or max((r[0] for r in R), default=0) <= w * 1.001 + tol) \
                and (not x.bungkus or kata_terpanjang(x, f, teks, z) <= w * 1.001 + tol):
            return z
        z -= langkah
    return mn


def hitung(x, f, teks, w, h):
    """Susun teks di kotak w x h -> dict(ukuran, baris, lebar, tinggi, blok). blok = kotak tiap baris (lokal, y ke atas)."""
    z = ukuran_pas(x, f, teks, w, h, x.mn, x.mx) if x.auto and w > 1 and h > 1 and x.mx > 0 else x.ukuran or f.bawaan
    R = susun(x, f, teks, z, w)
    tot, atas, H = tinggi_baris(x, f, R)
    puncak = h if x.val == 0 else (h + tot) / 2 if x.val == 1 else tot
    kecil = 0.1 if x.kelas == 'TextMeshPro' else 1.0
    blok = []
    for (lt, zz, _), a, hh in zip(R, atas, H):
        if lt <= 0:
            continue
        x0 = 0.0 if x.hal == 0 else (w - lt) / 2 if x.hal == 1 else w - lt
        tengah = puncak - a - hh / 2
        blok.append((x0, x0 + lt, tengah - 0.36 * zz * kecil, tengah + 0.40 * zz * kecil))
    return {'ukuran': z, 'baris': len(R), 'lebar': max((r[0] for r in R), default=0.0), 'tinggi': tot, 'blok': blok,
            'kata': kata_terpanjang(x, f, teks, z)}
