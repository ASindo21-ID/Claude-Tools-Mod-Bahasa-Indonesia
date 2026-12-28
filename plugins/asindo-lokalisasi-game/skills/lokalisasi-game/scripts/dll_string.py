# -*- coding: utf-8 -*-
"""String "hardcode" di DLL .NET (Unity Mono: Managed/Assembly-CSharp.dll).

Perintah:
  dump  FILE.dll KELUARAN.tsv
        Daftar semua literal string (heap #US) beserta kelas & method yang memakainya (lewat ldstr).
        Kolom: offset_heap  kelas::method,...  teks
  patch FILE.dll PETA.json FILE_KELUARAN.dll
        PETA.json:
          {"NamaKelas": {"teks lama": "teks baru", ...},
           "__donor__": ["string debug panjang yang tidak pernah tampil", ...]}
        - Hanya ldstr di kelas yang disebut (termasuk nested class-nya) yang diubah.
        - Kalau teks baru muat dan semua kelas pemakai literal itu meminta terjemahan yang sama
          (atau literal hanya dipakai satu kelas) -> ditimpa di tempat, sekali untuk semua kelas.
        - Kalau tidak muat / ada kelas lain yang memakainya tanpa diterjemahkan -> teks baru ditulis
          ke entri "donor" (string log/debug yang tidak tampil ke pemain) lalu ldstr kelas sasaran
          diarahkan ke sana. Teks baru yang sama memakai satu donor bersama.
        Ukuran file TIDAK berubah; tidak ada kode yang ditambah atau dijalankan.

Catatan: tidak berlaku untuk game IL2CPP (GameAssembly.dll), dan DLL ber-tanda tangan (strong name)
mungkin menolak dimuat setelah diubah.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, die, guard_not_same, read_json, run  # noqa: E402


class Dll:
    # ukuran operand opcode IL 1-byte & 2-byte (prefiks 0xFE)
    N1 = {0x0E: 1, 0x0F: 1, 0x10: 1, 0x11: 1, 0x12: 1, 0x13: 1, 0x1F: 1, 0x20: 4, 0x21: 8, 0x22: 4, 0x23: 8,
          0x27: 4, 0x28: 4, 0x29: 4, 0x6F: 4, 0x70: 4, 0x71: 4, 0x72: 4, 0x73: 4, 0x74: 4, 0x75: 4, 0x79: 4,
          0x7B: 4, 0x7C: 4, 0x7D: 4, 0x7E: 4, 0x7F: 4, 0x80: 4, 0x81: 4, 0x8C: 4, 0x8D: 4, 0x8F: 4, 0xA3: 4,
          0xA4: 4, 0xA5: 4, 0xC2: 4, 0xC6: 4, 0xD0: 4, 0xDD: 4, 0xDE: 1}
    for _i in range(0x2B, 0x38):
        N1[_i] = 1
    for _i in range(0x38, 0x45):
        N1[_i] = 4
    N2 = {0x06: 4, 0x07: 4, 0x09: 2, 0x0A: 2, 0x0B: 2, 0x0C: 2, 0x0D: 2, 0x0E: 2, 0x12: 1, 0x15: 4, 0x16: 4,
          0x19: 1, 0x1C: 4}

    def __init__(self, path):
        import logging
        import dnfile
        logging.getLogger('dnfile').setLevel(logging.CRITICAL)      # peringatan heap berpadding nol tidak berguna di sini
        with open(path, 'rb') as f:
            if f.read(2) != b'MZ':
                die(f'{path}: bukan file DLL')
        self.pe = dnfile.dnPE(path)
        if not self.pe.net:
            die('bukan assembly .NET (game IL2CPP?)')
        self.md = self.pe.net.mdtables
        us = self.pe.net.user_strings
        # DLL tanpa satu pun teks (banyak modul UnityEngine) tidak punya heap ini
        self.base = self.pe.get_offset_from_rva(us.rva) if us else 0
        self.size = us.sizeof() if us else 0
        self.data = bytearray(open(path, 'rb').read())
        self.heap, self.kosong = {}, {0}        # kosong: letak entri tanpa isi (sah ditunjuk, tetapi bukan teks)
        p = 1
        while p < self.size:
            n, hl = self.rd_len(self.base + p)
            if n == 0:
                self.kosong.add(p)
                p += hl
                continue
            s = bytes(self.data[self.base + p + hl:self.base + p + hl + n - 1]).decode('utf-16-le', 'replace')
            self.heap[p] = (s, hl + n)
            p += hl + n
        self._scan()

    def rd_len(self, p):
        b = self.data[p]
        if b & 0x80 == 0:
            return b, 1
        if b & 0xC0 == 0x80:
            return ((b & 0x3F) << 8) | self.data[p + 1], 2
        return ((b & 0x1F) << 24) | (self.data[p + 1] << 16) | (self.data[p + 2] << 8) | self.data[p + 3], 4

    @staticmethod
    def enc_len(n):
        if n < 0x80:
            return bytes([n])
        if n < 0x4000:
            return bytes([0x80 | (n >> 8), n & 0xFF])
        return bytes([0xC0 | (n >> 24), (n >> 16) & 0xFF, (n >> 8) & 0xFF, n & 0xFF])

    @staticmethod
    def flag(s):
        # ECMA-335 II.24.2.4: byte akhir = 1 bila ada karakter non-ASCII atau kontrol tertentu
        for c in s:
            o = ord(c)
            if o > 0xFF or 0x01 <= o <= 0x08 or 0x0E <= o <= 0x1F or o in (0x27, 0x2D, 0x7F) or o > 0x7F:
                return 1
        return 0

    def body(self, rva):
        off = self.pe.get_offset_from_rva(rva)
        h = self.data[off]
        if h & 3 == 2:
            return off + 1, h >> 2
        fl = int.from_bytes(self.data[off:off + 2], 'little')
        return off + (fl >> 12) * 4, int.from_bytes(self.data[off + 4:off + 8], 'little')

    def ldstrs(self, rva):
        a, n = self.body(rva)
        i, out, d = 0, [], self.data
        while i < n:
            op = d[a + i]
            i += 1
            if op == 0xFE:
                op2 = d[a + i]
                i += 1 + self.N2.get(op2, 0)
                continue
            if op == 0x45:  # switch
                k = int.from_bytes(d[a + i:a + i + 4], 'little')
                i += 4 + 4 * k
                continue
            if op == 0x72:
                tok = int.from_bytes(d[a + i:a + i + 4], 'little')
                if tok >> 24 == 0x70:
                    out.append((a + i, tok & 0xFFFFFF))
            i += self.N1.get(op, 0)
        return out

    def _scan(self):
        nest = {}
        try:
            for r in self.md.NestedClass.rows:
                nest[r.NestedClass.row_index] = r.EnclosingClass.row_index
        except Exception:
            pass
        tds = self.md.TypeDef.rows

        def top(ix):
            seen = 0
            while ix in nest and seen < 64:
                ix = nest[ix]
                seen += 1
            return str(tds[ix - 1].TypeName)
        self.uses = []  # (kelas_atas, nama_method, posisi_token, offset_heap)
        for ix, td in enumerate(tds, 1):
            cls = top(ix)
            for m in td.MethodList:
                r = m.row
                if r.Rva:
                    for pos, rel in self.ldstrs(r.Rva):
                        if rel in self.heap:
                            self.uses.append((cls, str(r.Name), pos, rel))

    def write_entry(self, rel, new):
        s, tot = self.heap[rel]
        nb = new.encode('utf-16-le')
        blk = self.enc_len(len(nb) + 1) + nb + bytes([self.flag(new)])
        if len(blk) > tot:
            raise ValueError('tidak muat')
        blk += bytes(tot - len(blk))  # sisa diisi nol (heap #US boleh berisi padding nol)
        self.data[self.base + rel:self.base + rel + tot] = blk
        self.heap[rel] = (new, tot)

    def need(self, new):
        nb = new.encode('utf-16-le')
        return len(self.enc_len(len(nb) + 1)) + len(nb) + 1


def cmd_dump(path, out):
    d = Dll(path)
    who = {}
    for cls, meth, pos, rel in d.uses:
        who.setdefault(rel, set()).add(f'{cls}::{meth}')
    lines = []
    for rel, (s, tot) in sorted(d.heap.items()):
        w = ','.join(sorted(who.get(rel, [])))[:200]
        lines.append(f'{rel}\t{w}\t{json.dumps(s, ensure_ascii=False)}')
    atomic_write(out, ('\n'.join(lines) + '\n').encode('utf-8'))
    print(f'{len(lines)} string -> {out}')


def cmd_patch(src, peta, dst):
    guard_not_same(src, dst)
    M = read_json(peta)
    donors_s = M.pop('__donor__', [])
    d = Dll(src)
    use = {}
    for cls, meth, pos, rel in d.uses:
        use.setdefault(rel, set()).add(cls)
    by_s = {}
    for rel, (s, t) in d.heap.items():
        by_s.setdefault(s, []).append(rel)
    donors = sorted({rel for s in donors_s for rel in by_s.get(s, [])}, key=lambda r: -d.heap[r][1])
    used_d = set()
    checks = []  # (posisi token ldstr, teks yang harus terbaca)
    rep = {'di_tempat': 0, 'donor': 0, 'donor_dipakai_ulang': 0, 'tidak_ketemu': []}
    # Literal yang dipakai beberapa kelas boleh ditimpa di tempat kalau SEMUA kelas pemakainya
    # meminta terjemahan yang sama. Donor juga dipakai bersama untuk teks baru yang sama.
    mau = {}
    for cls, mm in M.items():
        if not isinstance(mm, dict):
            die(f'format peta salah untuk {cls}')
        for old, new in mm.items():
            mau[(cls, old)] = new
    sudah = {}      # rel asli -> teks baru yang sudah ditulis di tempat
    donor_teks = {}  # teks baru -> rel donor
    for cls, mm in M.items():
        for old, new in mm.items():
            targets = [(pos, rel) for c, meth, pos, rel in d.uses if c == cls and d.heap[rel][0] == old]
            if not targets:
                # mungkin sudah ditimpa di tempat oleh kelas lain yang memakai literal yang sama
                targets = [(pos, rel) for c, meth, pos, rel in d.uses if c == cls and sudah.get(rel) == new]
                if not targets:
                    rep['tidak_ketemu'].append((cls, old))
                    continue
                checks += [(pos, new) for pos, _ in targets]
                continue
            checks += [(pos, new) for pos, _ in targets]
            for rel in sorted({r for _, r in targets}):
                sepakat = all(mau.get((c, old)) == new for c in use[rel])
                if sepakat and d.need(new) <= d.heap[rel][1]:
                    d.write_entry(rel, new)
                    sudah[rel] = new
                    rep['di_tempat'] += 1
                    continue
                r = donor_teks.get(new)
                if r is None:
                    cand = [x for x in donors if x not in used_d and d.heap[x][1] >= d.need(new)]
                    if not cand:
                        die(f'donor habis/tidak muat untuk {old!r} -> {new!r}. Tambah string debug panjang di "__donor__".')
                    r = min(cand, key=lambda x: d.heap[x][1])
                    used_d.add(r)
                    d.write_entry(r, new)
                    donor_teks[new] = r
                    rep['donor'] += 1
                else:
                    rep['donor_dipakai_ulang'] += 1
                for pos, r2 in targets:
                    if r2 == rel:
                        d.data[pos:pos + 4] = (0x70000000 | r).to_bytes(4, 'little')
    tmp = str(dst) + '.belum_dicek'
    atomic_write(tmp, bytes(d.data))
    # verifikasi: baca ulang file hasil, setiap ldstr sasaran harus menunjuk teks baru
    d2 = Dll(tmp)
    bad = [new for pos, new in checks
           if d2.heap.get(int.from_bytes(d2.data[pos:pos + 4], 'little') & 0xFFFFFF, ('',))[0] != new]
    if bad or len(d2.data) != len(d.data):
        os.unlink(tmp)
        die(f'verifikasi gagal, tidak ada file yang ditulis: {bad[:3]}')
    os.replace(tmp, dst)
    print(rep)
    print('Lanjutkan dengan: cek_dll.py cek ASLI.dll HASIL.dll')
    if rep['tidak_ketemu']:
        print('[CEK] ada teks yang tidak ditemukan di kelas yang disebut (cek nama kelas / teks persis).')


def main():
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == 'dump':
        cmd_dump(a[1], a[2])
    elif len(a) == 4 and a[0] == 'patch':
        cmd_patch(a[1], a[2], a[3])
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
