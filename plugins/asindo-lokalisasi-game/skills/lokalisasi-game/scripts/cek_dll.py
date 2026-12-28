# -*- coding: utf-8 -*-
"""Periksa DLL .NET hasil mod (Managed/Assembly-CSharp.dll) sebelum dikirim. Murni membaca file; tidak ada kode yang
dijalankan atau dimuat.

Perintah:
  cek ASLI.dll MOD.dll [--rinci] [--semua]
        1. Struktur: jumlah dan nama kelas, method, serta field harus sama.
        2. Isi tiap method dibandingkan: sama / hanya teks / hanya angka / kodenya berubah.
        3. Method yang berubah diperiksa susunan IL-nya: kedalaman stack tidak melewati MaxStack, lompatan jatuh di
           awal instruksi, dan penunjuk teks sah. Mono menolak method yang salah susunan saat method itu dipakai
           (InvalidProgramException), dan layar yang memanggilnya berhenti di tengah jalan tanpa pesan ke pemain.
        4. Teks yang berubah didaftar; yang kehilangan placeholder/tag/spasi ujung atau mirip nama kunci ditandai.
        --rinci : tampilkan semua pasangan teks lama -> baru.
        --semua : periksa susunan IL semua method, bukan hanya yang berubah.

Hasil akhir: AMAN, PERIKSA (ada yang perlu dilihat manusia), atau BAHAYA (jangan dikirim; kode keluar 1).
Batasnya: ini tidak menilai jenis data di stack dan tidak menggantikan uji di dalam game.
"""
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import die, run  # noqa: E402
from dll_string import Dll  # noqa: E402

# Daftar opcode IL (ECMA-335): kode nama operand/ambil/taruh. Operand: - tidak ada, 1/2/4/8 byte, b/B lompatan pendek/
# panjang, s switch, u teks, t token. ?? = tergantung tanda tangan method yang dipanggil.
_OP = """
0 nop -00, 1 break -00, 2 ldarg.0 -01, 3 ldarg.1 -01, 4 ldarg.2 -01, 5 ldarg.3 -01, 6 ldloc.0 -01, 7 ldloc.1
-01, 8 ldloc.2 -01, 9 ldloc.3 -01, a stloc.0 -10, b stloc.1 -10, c stloc.2 -10, d stloc.3 -10, e ldarg.s 101, f
ldarga.s 101, 10 starg.s 110, 11 ldloc.s 101, 12 ldloca.s 101, 13 stloc.s 110, 14 ldnull -01, 15 ldc.i4.m1 -01,
16 ldc.i4.0 -01, 17 ldc.i4.1 -01, 18 ldc.i4.2 -01, 19 ldc.i4.3 -01, 1a ldc.i4.4 -01, 1b ldc.i4.5 -01, 1c
ldc.i4.6 -01, 1d ldc.i4.7 -01, 1e ldc.i4.8 -01, 1f ldc.i4.s 101, 20 ldc.i4 401, 21 ldc.i8 801, 22 ldc.r4 401, 23
ldc.r8 801, 25 dup -12, 26 pop -10, 27 jmp t??, 28 call t??, 29 calli t??, 2a ret -00, 2b br.s b00, 2c brfalse.s
b10, 2d brtrue.s b10, 2e beq.s b20, 2f bge.s b20, 30 bgt.s b20, 31 ble.s b20, 32 blt.s b20, 33 bne.un.s b20, 34
bge.un.s b20, 35 bgt.un.s b20, 36 ble.un.s b20, 37 blt.un.s b20, 38 br B00, 39 brfalse B10, 3a brtrue B10, 3b
beq B20, 3c bge B20, 3d bgt B20, 3e ble B20, 3f blt B20, 40 bne.un B20, 41 bge.un B20, 42 bgt.un B20, 43 ble.un
B20, 44 blt.un B20, 45 switch s10, 46 ldind.i1 -11, 47 ldind.u1 -11, 48 ldind.i2 -11, 49 ldind.u2 -11, 4a
ldind.i4 -11, 4b ldind.u4 -11, 4c ldind.i8 -11, 4d ldind.i -11, 4e ldind.r4 -11, 4f ldind.r8 -11, 50 ldind.ref
-11, 51 stind.ref -20, 52 stind.i1 -20, 53 stind.i2 -20, 54 stind.i4 -20, 55 stind.i8 -20, 56 stind.r4 -20, 57
stind.r8 -20, 58 add -21, 59 sub -21, 5a mul -21, 5b div -21, 5c div.un -21, 5d rem -21, 5e rem.un -21, 5f and
-21, 60 or -21, 61 xor -21, 62 shl -21, 63 shr -21, 64 shr.un -21, 65 neg -11, 66 not -11, 67 conv.i1 -11, 68
conv.i2 -11, 69 conv.i4 -11, 6a conv.i8 -11, 6b conv.r4 -11, 6c conv.r8 -11, 6d conv.u4 -11, 6e conv.u8 -11, 6f
callvirt t??, 70 cpobj t20, 71 ldobj t11, 72 ldstr u01, 73 newobj t??, 74 castclass t11, 75 isinst t11, 76
conv.r.un -11, 79 unbox t11, 7a throw -00, 7b ldfld t11, 7c ldflda t11, 7d stfld t20, 7e ldsfld t01, 7f ldsflda
t01, 80 stsfld t10, 81 stobj t20, 82 conv.ovf.i1.un -11, 83 conv.ovf.i2.un -11, 84 conv.ovf.i4.un -11, 85
conv.ovf.i8.un -11, 86 conv.ovf.u1.un -11, 87 conv.ovf.u2.un -11, 88 conv.ovf.u4.un -11, 89 conv.ovf.u8.un -11,
8a conv.ovf.i.un -11, 8b conv.ovf.u.un -11, 8c box t11, 8d newarr t11, 8e ldlen -11, 8f ldelema t21, 90
ldelem.i1 -21, 91 ldelem.u1 -21, 92 ldelem.i2 -21, 93 ldelem.u2 -21, 94 ldelem.i4 -21, 95 ldelem.u4 -21, 96
ldelem.i8 -21, 97 ldelem.i -21, 98 ldelem.r4 -21, 99 ldelem.r8 -21, 9a ldelem.ref -21, 9b stelem.i -30, 9c
stelem.i1 -30, 9d stelem.i2 -30, 9e stelem.i4 -30, 9f stelem.i8 -30, a0 stelem.r4 -30, a1 stelem.r8 -30, a2
stelem.ref -30, a3 ldelem t21, a4 stelem t30, a5 unbox.any t11, b3 conv.ovf.i1 -11, b4 conv.ovf.u1 -11, b5
conv.ovf.i2 -11, b6 conv.ovf.u2 -11, b7 conv.ovf.i4 -11, b8 conv.ovf.u4 -11, b9 conv.ovf.i8 -11, ba conv.ovf.u8
-11, c2 refanyval t11, c3 ckfinite -11, c6 mkrefany t11, d0 ldtoken t01, d1 conv.u2 -11, d2 conv.u1 -11, d3
conv.i -11, d4 conv.ovf.i -11, d5 conv.ovf.u -11, d6 add.ovf -21, d7 add.ovf.un -21, d8 mul.ovf -21, d9
mul.ovf.un -21, da sub.ovf -21, db sub.ovf.un -21, dc endfinally -00, dd leave B00, de leave.s b00, df stind.i
-20, e0 conv.u -11, fe00 arglist -01, fe01 ceq -21, fe02 cgt -21, fe03 cgt.un -21, fe04 clt -21, fe05 clt.un
-21, fe06 ldftn t01, fe07 ldvirtftn t11, fe09 ldarg 201, fe0a ldarga 201, fe0b starg 210, fe0c ldloc 201, fe0d
ldloca 201, fe0e stloc 210, fe0f localloc -11, fe11 endfilter -00, fe12 unaligned. 100, fe13 volatile. -00, fe14
tail. -00, fe15 initobj t10, fe16 constrained. t00, fe17 cpblk -30, fe18 initblk -30, fe19 no. 100, fe1a rethrow
-00, fe1c sizeof t01, fe1d refanytype -11, fe1e readonly. -00
"""
OP = {}
for _x in _OP.replace('\n', ' ').split(','):
    _k, _n, _e = _x.split()
    OP[int(_k, 16)] = (_n, _e[0], _e[1], _e[2])
LEBAR = {'-': 0, '1': 1, '2': 2, '4': 4, '8': 8, 'b': 1, 'B': 4, 'u': 4, 't': 4}
AKHIR = {'br', 'br.s', 'leave', 'leave.s', 'ret', 'throw', 'rethrow', 'endfinally', 'endfilter', 'jmp'}


class Salah(Exception):
    pass


def uint(b, p):
    """bilangan terkompresi di blob metadata"""
    x = b[p]
    if x < 0x80:
        return x, p + 1
    if x < 0xC0:
        return (x & 0x3F) << 8 | b[p + 1], p + 2
    return (x & 0x1F) << 24 | b[p + 1] << 16 | b[p + 2] << 8 | b[p + 3], p + 4


def tanda(b):
    """tanda tangan method -> (punya this?, jumlah parameter, mengembalikan nilai?)"""
    p, cc = 1, b[0]
    if cc & 0x10:
        _, p = uint(b, p)
    n, p = uint(b, p)
    while b[p] in (0x1F, 0x20):
        _, p = uint(b, p + 1)
    return bool(cc & 0x20) and not cc & 0x40, n, b[p] != 0x01


class Isi(Dll):
    """Dll + pembacaan isi method."""

    def __init__(self, path):
        super().__init__(path)
        self.md_row = list(self.md.MethodDef.rows) if self.md.MethodDef else []
        self.mr_row = list(self.md.MemberRef.rows) if self.md.MemberRef else []
        self.punya = {}
        nest = {r.NestedClass.row_index: r.EnclosingClass.row_index for r in self.md.NestedClass.rows} \
            if self.md.NestedClass else {}
        td = list(self.md.TypeDef.rows)

        def nama(i, lapis=0):
            n = str(td[i - 1].TypeName)
            return nama(nest[i], lapis + 1) + '/' + n if i in nest and lapis < 32 else n
        self.kelas = [nama(i) for i in range(1, len(td) + 1)]
        for i, r in enumerate(td, 1):
            for m in r.MethodList:
                self.punya[m.row_index] = i
        self.field = [str(r.Name) for r in self.md.Field.rows] if self.md.Field else []

    def nama(self, i):
        k = self.punya.get(i)
        return f"{self.kelas[k - 1] if k else '?'}::{self.md_row[i - 1].Name}"

    def teks_sah(self, tok):
        """token ldstr menunjuk awal sebuah teks di heap (atau teks kosong)?"""
        o = tok & 0xFFFFFF
        return tok >> 24 == 0x70 and (o in self.heap or o in self.kosong)

    @staticmethod
    def blob(x):
        try:
            return bytes(x.value) if hasattr(x, 'value') else bytes(x)
        except Exception:
            return b''

    def isi(self, i):
        """-> (MaxStack, byte kode, [(jenis, awal penangan, awal filter atau None)]) atau None kalau tanpa isi"""
        rva = self.md_row[i - 1].Rva
        if not rva or self.md_row[i - 1].ImplFlags.miRuntime or self.md_row[i - 1].ImplFlags.miInternalCall:
            return None
        off = self.pe.get_offset_from_rva(rva)
        d, h = self.data, self.data[off]
        if h & 3 == 2:
            return 8, bytes(d[off + 1:off + 1 + (h >> 2)]), []
        if h & 3 != 3:
            raise Salah('kepala method tidak dikenal')
        fl, ms, n = struct.unpack_from('<HHI', d, off)
        a = off + (fl >> 12) * 4
        kode, eh = bytes(d[a:a + n]), []
        p = (a + n + 3) & ~3
        while fl & 8:
            k = d[p]
            if k & 0x40:
                uk = int.from_bytes(d[p + 1:p + 4], 'little')
                for q in range(p + 4, p + uk - 23, 24):
                    f, _, _, ho, _, x = struct.unpack_from('<6I', d, q)
                    eh.append((f, ho, x if f == 1 else None))
            else:
                uk = d[p + 1]
                for q in range(p + 4, p + uk - 11, 12):
                    f, _, _, ho, _, x = struct.unpack_from('<HHBHBI', d, q)
                    eh.append((f, ho, x if f == 1 else None))
            if not k & 0x80 or not uk:
                break
            p = (p + uk + 3) & ~3
        return ms, kode, eh


def pecah(kode):
    """byte IL -> [(posisi, nama, operand, jenis operand, ambil, taruh)]"""
    out, p, n = [], 0, len(kode)
    while p < n:
        a, op = p, kode[p]
        p += 1
        if op == 0xFE:
            if p >= n:
                raise Salah(f'kode terputus di IL_{a:04x}')
            op = 0xFE00 | kode[p]
            p += 1
        if op not in OP:
            raise Salah(f'opcode tidak sah {op:#x} di IL_{a:04x}')
        nm, jn, am, tr = OP[op]
        if jn == 's':
            if p + 4 > n:
                raise Salah(f'kode terputus di IL_{a:04x}')
            k = struct.unpack_from('<I', kode, p)[0]
            p += 4
            if p + 4 * k > n:
                raise Salah(f'switch terputus di IL_{a:04x}')
            v = [p + 4 * k + x for x in struct.unpack_from(f'<{k}i', kode, p)]
            p += 4 * k
        else:
            w = LEBAR[jn]
            if p + w > n:
                raise Salah(f'kode terputus di IL_{a:04x}')
            v = kode[p:p + w]
            p += w
            if jn in 'bB':
                v = p + int.from_bytes(v, 'little', signed=True)
            elif jn in 'ut':
                v = int.from_bytes(v, 'little')
        out.append((a, nm, v, jn, am, tr))
    return out


def efek(D, nm, tok, am, tr):
    if am != '?':
        return int(am), int(tr)
    t, i = tok >> 24, tok & 0xFFFFFF
    if t == 0x2B:
        m = D.md.MethodSpec.rows[i - 1].Method
        t, i = {'MethodDef': 0x06, 'MemberRef': 0x0A}[m.table.name], m.row_index
    r = D.md_row[i - 1] if t == 0x06 else D.mr_row[i - 1] if t == 0x0A else D.md.StandAloneSig.rows[i - 1] if t == 0x11 else None
    if r is None:
        raise Salah(f'token {tok:08x} tidak dikenal')
    this, n, balik = tanda(D.blob(r.Signature))
    if nm == 'newobj':
        return n, 1
    return n + (1 if this else 0) + (1 if nm == 'calli' else 0), 1 if balik else 0


def periksa(D, i):
    """susunan IL satu method -> pesan kesalahan atau None"""
    try:
        isi = D.isi(i)
        if isi is None:
            return None
        ms, kode, eh = isi
        L = pecah(kode)
        ix = {q[0]: k for k, q in enumerate(L)}
        balik = tanda(D.blob(D.md_row[i - 1].Signature))[2]
        dalam, tinggi, antre = {}, 0, [(0, 0)]
        for f, ho, fo in eh:
            antre.append((ho, 1 if f in (0, 1) else 0))
            if fo is not None:
                antre.append((fo, 1))
        while antre:
            o, s = antre.pop()
            if o not in ix:
                raise Salah(f'lompatan ke IL_{o:04x} bukan awal instruksi')
            k = ix[o]
            while True:
                if k >= len(L):
                    raise Salah('kode berjalan melewati akhir method')
                a, nm, v, jn, am, tr = L[k]
                if a in dalam:
                    if dalam[a] != s:
                        raise Salah(f'isi stack berbeda di IL_{a:04x} ({dalam[a]} dan {s})')
                    break
                dalam[a] = s
                if jn == 'u' and not D.teks_sah(v):
                    raise Salah(f'penunjuk teks tidak sah di IL_{a:04x}')
                x, y = efek(D, nm, v, am, tr)
                if nm == 'ret':
                    x, y = (1 if balik else 0), 0
                    if s != x:
                        raise Salah(f'stack berisi {s} saat ret di IL_{a:04x} (seharusnya {x})')
                if s < x:
                    raise Salah(f'stack kurang di IL_{a:04x} {nm}')
                s += y - x
                tinggi = max(tinggi, s)
                if jn in 'bB':
                    antre.append((v, 0 if nm.startswith('leave') else s))
                elif jn == 's':
                    antre += [(t, s) for t in v]
                if nm in AKHIR:
                    break
                k += 1
        if tinggi > ms:
            raise Salah(f'butuh stack {tinggi}, tetapi MaxStack di kepala method hanya {ms}')
        return None
    except Salah as e:
        return str(e)
    except (IndexError, struct.error, KeyError, AttributeError) as e:
        return f'tidak terbaca ({type(e).__name__})'


TANDA = re.compile(r'\{\d+[^{}]*\}|%[sdif]|</?[A-Za-z][^<>]*>|\n')


def curiga(lama, baru):
    """alasan teks ini perlu dilihat ulang, atau ''"""
    c = []
    if lama and not baru:
        c.append('teks baru kosong')
    if sorted(TANDA.findall(lama)) != sorted(TANDA.findall(baru)):
        c.append('placeholder/tag/ganti baris berbeda')
    if lama.strip() and (lama[:1].isspace() != baru[:1].isspace() or lama[-1:].isspace() != baru[-1:].isspace()):
        c.append('spasi ujung berbeda')
    if re.fullmatch(r'[\w./\\:-]+', lama) and (re.search(r'[/\\_.]|[a-z][A-Z]|\d', lama) or lama.islower()):
        c.append('mirip nama kunci/objek, pastikan memang teks tampil')
    return '; '.join(c)


def cmd_cek(asli, mod, rinci, semua):
    A, B = Isi(asli), Isi(mod)
    bahaya, lihat = [], []
    for nm, a, b in (('kelas', A.kelas, B.kelas), ('method', [str(r.Name) for r in A.md_row], [str(r.Name) for r in B.md_row]),
                     ('field', A.field, B.field)):
        if a != b:
            bahaya.append(f'daftar {nm} berbeda ({len(a)} -> {len(b)}); DLL ini bukan dari versi game yang sama')
    print(f'{len(B.kelas)} kelas, {len(B.md_row)} method; ukuran {len(A.data)} -> {len(B.data)} byte')
    if bahaya:
        for x in bahaya:
            print('  [BAHAYA]', x)
        print('HASIL: BAHAYA')
        sys.exit(1)
    if B.pe.net.struct.Flags & 8:
        lihat.append('DLL bertanda tangan (strong name); sebagian game menolak memuatnya setelah diubah')
    pasangan, hitung, kode_beda, angka = {}, {'sama': 0, 'teks': 0, 'angka': 0, 'kode': 0}, [], []
    letak, pindah = {}, set()       # letak teks tiap pasangan; letak yang jadi tujuan ldstr yang dialihkan (= donor)
    periksa_ini = set(range(1, len(B.md_row) + 1)) if semua else set()
    for i in range(1, len(B.md_row) + 1):
        try:
            x, y = A.isi(i), B.isi(i)
        except Salah as e:
            bahaya.append(f'{B.nama(i)}: {e}')
            continue
        if x is None and y is None:
            continue
        try:
            P, R = pecah(x[1]) if x else None, pecah(y[1]) if y else None
        except Salah as e:
            bahaya.append(f'{B.nama(i)}: {e}')
            continue
        jenis = 'sama'
        if P is None or R is None or [q[:2] for q in P] != [q[:2] for q in R] or x[0] != y[0] or x[2] != y[2]:
            jenis = 'kode'
        else:
            for p, q in zip(P, R):
                if p[3] == 'u':
                    s, t = A.heap.get(p[2] & 0xFFFFFF, ('',))[0], B.heap.get(q[2] & 0xFFFFFF, ('',))[0]
                    if s != t:
                        pasangan.setdefault((s, t), []).append(B.nama(i))
                        letak.setdefault((s, t), set()).add(q[2] if p[2] == q[2] else None)
                    if p[2] != q[2]:
                        pindah.add(q[2])
                    if s != t or p[2] != q[2]:
                        jenis = 'teks' if jenis == 'sama' else jenis
                elif p[2] != q[2]:
                    jenis = 'angka' if p[1].startswith('ldc.') and jenis != 'kode' else 'kode'
        hitung[jenis] += 1
        if jenis == 'kode':
            kode_beda.append(B.nama(i))
        elif jenis == 'angka':
            angka.append(B.nama(i))
        if jenis != 'sama':
            periksa_ini.add(i)
    for i in sorted(periksa_ini):
        e = periksa(B, i)
        if e:
            (lihat if periksa(A, i) else bahaya).append(f'{B.nama(i)}: {e}')
    print(f"method: {hitung['sama']} sama, {hitung['teks']} hanya teks, {hitung['angka']} hanya angka, {hitung['kode']} kodenya "
          f"berubah; susunan IL diperiksa pada {len(periksa_ini)} method")
    if angka:
        lihat.append('angka berubah di: ' + ', '.join(angka[:8]) + (' ...' if len(angka) > 8 else ''))
    if kode_beda:
        lihat.append('kode berubah di: ' + ', '.join(kode_beda[:8]) + (' ...' if len(kode_beda) > 8 else ''))
    tandai = 0
    donor = {k for k in pasangan if letak[k] <= pindah}
    print(f'{len(pasangan) - len(donor)} teks diterjemahkan' + (f', {len(donor)} teks lama dipakai sebagai donor' if donor else ''))
    if donor and not rinci:
        print('  Donor = tempat menaruh terjemahan yang lebih panjang; teks lamanya harus log/galat yang tidak tampil'
              ' (--rinci: lihat daftarnya).')
    for (s, t), w in pasangan.items():
        if (s, t) in donor:
            if rinci:
                print(f"  [DONOR] {s!r}  ({w[0]}{f' +{len(w) - 1}' if len(w) > 1 else ''})")
            continue
        c = curiga(s, t)
        tandai += bool(c)
        if rinci or c:
            print(f"  {'[CEK] ' if c else ''}{s!r} -> {t!r}  ({w[0]}{f' +{len(w) - 1}' if len(w) > 1 else ''}){': ' + c if c else ''}")
    if tandai:
        lihat.append(f'{tandai} teks bertanda [CEK]')
    for x in bahaya[:30]:
        print('  [BAHAYA]', x)
    for x in lihat:
        print('  [PERIKSA]', x)
    print('HASIL:', 'BAHAYA, jangan dikirim' if bahaya else 'PERIKSA' if lihat else 'AMAN')
    if bahaya:
        sys.exit(1)


def main():
    a = sys.argv[1:]
    rinci, semua = '--rinci' in a, '--semua' in a
    a = [x for x in a if x not in ('--rinci', '--semua')]
    if len(a) == 3 and a[0] == 'cek':
        cmd_cek(a[1], a[2], rinci, semua)
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
