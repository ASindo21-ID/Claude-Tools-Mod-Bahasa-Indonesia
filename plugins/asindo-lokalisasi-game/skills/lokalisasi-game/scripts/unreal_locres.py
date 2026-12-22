# -*- coding: utf-8 -*-
"""File .locres Unreal Engine (tabel terjemahan standar UE4/UE5): dump ke JSON & build ulang.

Perintah:
  dump  FILE.locres KELUARAN.json
        Simpan semua entri: [{"ns", "key", "asli", "teks"}, ...]. Isi kolom "teks" dengan terjemahan.
  build FILE.locres TERJEMAHAN.json KELUARAN.locres [--paksa]
        Tulis teks dari JSON ke .locres baru (namespace, key, dan hash sumber dipertahankan).
        Semua (ns, key) harus ada di JSON. Tag <...>, </>, dan {Arg} dicek; beda = dibatalkan
        kecuali --paksa. Hasil dibaca ulang untuk verifikasi.

Yang biasanya diganti: Content/Localization/Game/en/Game.locres (bahasa Inggris), supaya
terjemahan menggantikan English. Mendukung versi locres: lama (tanpa magic), 1 (Compact),
2 (Optimized CRC32), dan 3 (Optimized CityHash64).
File asli tidak diubah.
"""
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, die, guard_not_same, read_json, run, write_json  # noqa: E402
import unreal_util as UU  # noqa: E402

MAGIC = struct.pack('<4I', 0x7574140E, 0xFC034A67, 0x9D90154A, 0x1B7F37C3)
TAG = re.compile(r'<[^>]*>|\{[^}]*\}')


class Locres:
    """Struktur: self.ns = [[namespace, hash, raw_bytes, [entri...]]],
    entri = [key, key_hash, key_raw, src_hash, teks]. Byte mentah namespace/key dan teks yang
    tidak diubah dipakai ulang supaya file yang tidak diterjemahkan tetap identik."""

    def __init__(self, data):
        self.ver = -1  # -1 = format lama tanpa magic
        self.raw_text = {}  # teks -> byte FString aslinya
        r = UU.Reader(data)
        strings = None
        if data[:16] == MAGIC:
            r.p = 16
            self.ver = r.u('B')
            if self.ver > 3:
                raise UU.UnrealError(f'versi locres {self.ver} belum didukung')
            arr_off = r.u('q')
            if arr_off >= 0:
                s = UU.Reader(data, arr_off)
                strings = []
                for _ in range(s.u('i')):
                    strings.append(self._str(s, keep=True)[0])
                    if self.ver >= 2:
                        s.u('i')  # refcount
            if self.ver >= 2:
                r.u('I')  # jumlah entri
        self.ns = []
        for _ in range(r.u('I')):
            nh = r.u('I') if self.ver >= 2 else None
            ns, nraw = self._str(r)
            es = []
            for _ in range(r.u('I')):
                kh = r.u('I') if self.ver >= 2 else None
                key, kraw = self._str(r)
                sh = r.u('I')
                if self.ver >= 1:
                    idx = r.u('i')
                    if strings is None or not 0 <= idx < len(strings):
                        raise UU.UnrealError('indeks string locres tidak sah')
                    txt = strings[idx]
                else:
                    txt = self._str(r, keep=True)[0]
                es.append([key, kh, kraw, sh, txt])
            self.ns.append([ns, nh, nraw, es])

    def _str(self, r, keep=False):
        p0 = r.p
        t = r.fstr(utf8=True)
        raw = bytes(r.b[p0:r.p])
        if keep:
            self.raw_text.setdefault(t, raw)
        return t, raw

    def _text_bytes(self, t):
        return self.raw_text.get(t) or UU.fstring_bytes(t)

    def entries(self):
        for ns, _, _, es in self.ns:
            for e in es:
                yield ns, e

    def build(self):
        o = bytearray()
        if self.ver < 0:
            o += struct.pack('<I', len(self.ns))
            for ns, _, nraw, es in self.ns:
                o += nraw + struct.pack('<I', len(es))
                for key, _, kraw, sh, txt in es:
                    o += kraw + struct.pack('<I', sh) + self._text_bytes(txt)
            return bytes(o)
        strings, index, refs = [], {}, []
        body = bytearray()
        if self.ver >= 2:
            body += struct.pack('<I', sum(len(n[3]) for n in self.ns))
        body += struct.pack('<I', len(self.ns))
        for ns, nh, nraw, es in self.ns:
            if self.ver >= 2:
                body += struct.pack('<I', nh)
            body += nraw + struct.pack('<I', len(es))
            for key, kh, kraw, sh, txt in es:
                if txt not in index:
                    index[txt] = len(strings)
                    strings.append(txt)
                    refs.append(0)
                i = index[txt]
                refs[i] += 1
                if self.ver >= 2:
                    body += struct.pack('<I', kh)
                body += kraw + struct.pack('<Ii', sh, i)
        head = MAGIC + bytes([self.ver])
        arr_off = len(head) + 8 + len(body)
        o += head + struct.pack('<q', arr_off) + body + struct.pack('<i', len(strings))
        for t, n in zip(strings, refs):
            o += self._text_bytes(t)
            if self.ver >= 2:
                o += struct.pack('<i', n)
        return bytes(o)

    def snapshot(self):
        return [(ns, nh, nraw, [tuple(e) for e in es]) for ns, nh, nraw, es in self.ns]


def load(path):
    try:
        return Locres(open(path, 'rb').read())
    except (UU.UnrealError, struct.error) as e:
        die(f'{path}: bukan locres yang didukung ({e})')


def main():
    a = sys.argv[1:]
    force = '--paksa' in a
    a = [x for x in a if x != '--paksa']
    if len(a) == 3 and a[0] == 'dump':
        L = load(a[1])
        rows = [{'ns': ns, 'key': e[0], 'asli': e[4], 'teks': e[4]} for ns, e in L.entries()]
        write_json(a[2], rows)
        print(f'locres v{L.ver}: {len(rows)} entri -> {a[2]}')
        print('Isi kolom "teks" dengan terjemahan. Kolom "asli" untuk referensi saja.')
    elif len(a) == 4 and a[0] == 'build':
        src, tr_json, out = a[1], a[2], a[3]
        guard_not_same(src, out)
        L = load(src)
        tr = read_json(tr_json)
        new = {}
        for e in tr:
            if not isinstance(e.get('teks'), str):
                die(f'entri {e.get("ns")!r}/{e.get("key")!r}: "teks" harus string')
            new[(e['ns'], e['key'])] = e['teks']
        have = {(ns, e[0]) for ns, e in L.entries()}
        n_all = sum(1 for _ in L.entries())
        if len(have) != n_all:
            die('locres ini punya (ns, key) ganda; belum didukung oleh build JSON')
        if set(new) != have:
            kurang = list(have - set(new))[:5]
            lebih = list(set(new) - have)[:5]
            die(f'(ns, key) di JSON tidak cocok dengan locres. Kurang: {kurang} Lebih: {lebih}')
        warn = 0
        for ns, e in L.entries():
            t = new[(ns, e[0])]
            if sorted(TAG.findall(e[4])) != sorted(TAG.findall(t)):
                print(f'[CEK] {ns}/{e[0]}: tag/placeholder berbeda\n   asli: {e[4][:120]!r}\n   baru: {t[:120]!r}')
                warn += 1
            e[4] = t
        if warn and not force:
            die(f'{warn} entri dengan tag/placeholder berbeda. Perbaiki dulu (atau --paksa bila disengaja). Tidak ada file yang ditulis.')
        data = L.build()
        chk = Locres(data)
        if chk.snapshot() != L.snapshot() or chk.ver != L.ver:
            die('VERIFIKASI GAGAL: hasil build tidak terbaca ulang dengan benar. Tidak ada file yang ditulis.')
        atomic_write(out, data)
        print(f'{n_all} entri ditulis, {warn} peringatan tag -> {out} ({len(data)} byte). Verifikasi baca ulang OK.')
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
