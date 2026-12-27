# -*- coding: utf-8 -*-
"""Arsip .dz (Dzip / "DTRZ") milik game Marmalade SDK: lihat isi, ekstrak, dan bangun ulang.

Pemakaian:
  python3 -I marmalade_dz.py list    ARSIP.dz
  python3 -I marmalade_dz.py ekstrak ARSIP.dz FOLDER_KELUAR
  python3 -I marmalade_dz.py bangun  ARSIP.dz FOLDER_PENGGANTI KELUARAN.dz
  python3 -I marmalade_dz.py uji     ARSIP.dz [--semua]

- ekstrak : semua file didekompresi ke FOLDER_KELUAR (struktur folder sama dengan di arsip).
- bangun  : FOLDER_PENGGANTI berisi file yang DIUBAH, dengan path relatif yang sama (huruf
            besar/kecil diabaikan). Boleh juga folder hasil ekstrak utuh yang sebagian filenya sudah
            diedit: file yang isinya sama dengan arsip dilewati. File yang tidak diganti disalin apa
            adanya (byte terkompresinya tidak disentuh). File pengganti dikompresi ulang dengan parameter LZMA yang sama dengan aslinya.
            Hasil diverifikasi: arsip keluaran dibaca ulang dan SETIAP file dicocokkan.
- uji     : mengompresi ulang file asli lalu membandingkannya dengan byte di arsip. Kalau identik,
            berarti penyusun arsip ini menghasilkan format yang persis sama dengan alat aslinya.
            (default: 200 file terkecil; --semua = seluruh arsip, lebih lama)

Arsip asli tidak pernah ditulis. Didukung: satu file arsip, satu chunk per file, kompresi LZMA
(flag 0x200). Bentuk lain ditolak dengan pesan jelas (jangan dipaksa).
"""
import lzma
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (Bahaya, atomic_write, check_rel, die, guard_not_same, out_dir, run,  # noqa: E402
                    safe_join)

MAGIC = b'DTRZ'
F_LZMA = 0x200
NAMA_FLAG = {0x1: 'COMBUF', 0x4: 'DZ', 0x8: 'ZLIB', 0x10: 'BZIP', 0x20: 'MP3', 0x40: 'JPEG',
             0x80: 'ZERO', 0x100: 'COPY', 0x200: 'LZMA', 0x400: 'RANDOMACCESS'}


def flag_str(f):
    return '|'.join(n for b, n in NAMA_FLAG.items() if f & b) or hex(f)


class Dz:
    """Pembaca arsip .dz. Hanya membaca; tidak pernah menulis ke file sumber."""

    def __init__(self, path):
        self.path = Path(path)
        d = self.data = self.path.read_bytes()
        if d[:4] != MAGIC:
            raise Bahaya(f'{path}: bukan arsip .dz (magic {d[:4]!r})')
        nfile, ndir, self.ver = struct.unpack_from('<HHB', d, 4)
        p = 9

        def cstr(p):
            e = d.index(b'\0', p)
            return d[p:e].decode('latin-1'), e + 1
        names = []
        for _ in range(nfile):
            s, p = cstr(p)
            names.append(s)
        dirs = ['']
        for _ in range(ndir - 1):
            s, p = cstr(p)
            dirs.append(s)
        self.files = []          # (path_relatif_posix, [id chunk])
        for i in range(nfile):
            di, = struct.unpack_from('<H', d, p)
            p += 2
            ids = []
            while True:
                c, = struct.unpack_from('<H', d, p)
                p += 2
                if c == 0xFFFF:
                    break
                ids.append(c)
            if di >= len(dirs):
                raise Bahaya('indeks folder di luar jangkauan (arsip rusak?)')
            rel = (dirs[di].replace('\\', '/') + '/' if dirs[di] else '') + names[i]
            self.files.append((check_rel(rel), ids))
        narc, nchunk = struct.unpack_from('<HH', d, p)
        p += 4
        self.tabel_off = p
        self.chunks = [list(struct.unpack_from('<IIIHH', d, p + 16 * i)) for i in range(nchunk)]
        p += 16 * nchunk
        self.narc = narc
        if narc != 1:
            raise Bahaya(f'arsip terbagi ke {narc} file; hanya arsip satu file yang didukung')
        offs = sorted(c[0] for c in self.chunks)
        if not offs:
            raise Bahaya('arsip kosong')
        self.awal_data = offs[0]
        if self.awal_data < p:
            raise Bahaya('offset chunk menimpa header (format belum dikenal)')
        # panjang terkompresi SEBENARNYA = jarak ke chunk berikutnya (kolom "compressed" di tabel
        # pada arsip Marmalade berisi panjang hasil dekompresi, bukan panjang terkompresi)
        batas = offs + [len(d)]
        nxt = {o: batas[i + 1] for i, o in enumerate(offs)}
        self.rentang = [(c[0], nxt[c[0]]) for c in self.chunks]
        pakai = {}
        for rel, ids in self.files:
            if len(ids) != 1:
                raise Bahaya(f'{rel}: terdiri dari {len(ids)} chunk; hanya 1 chunk per file yang didukung')
            pakai[ids[0]] = pakai.get(ids[0], 0) + 1
        self.pakai = pakai

    def baca(self, i):
        """Dekompresi file ke-i. Kembalikan bytes."""
        cid = self.files[i][1][0]
        off, _comp, ulen, flag, _arc = self.chunks[cid]
        a, b = self.rentang[cid]
        raw = self.data[a:b]
        if flag & F_LZMA:
            dec = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE)
            out = dec.decompress(raw)
        elif flag & 0x100 or flag == 0:
            out = raw[:ulen]
        elif flag & 0x80:
            out = bytes(ulen)
        else:
            raise Bahaya(f'{self.files[i][0]}: kompresi {flag_str(flag)} belum didukung')
        if len(out) != ulen:
            raise Bahaya(f'{self.files[i][0]}: panjang hasil {len(out)} != tabel {ulen}')
        return out


def kompres_seperti(asli_raw, data):
    """Kompresi LZMA dengan parameter (lc/lp/pb/kamus) yang sama dengan chunk asli.

    Format chunk Marmalade = header .lzma (5 byte properti + 8 byte UKURAN ASLI) + aliran LZMA1
    yang tetap diakhiri penanda akhir. Modul lzma Python menulis ukuran -1; di sini diganti
    dengan ukuran sebenarnya supaya persis seperti buatan alat asli.
    """
    prop = asli_raw[0]
    if prop >= 9 * 5 * 5:
        raise Bahaya('properti LZMA chunk asli tidak sah')
    lc, sisa = prop % 9, prop // 9
    lp, pb = sisa % 5, sisa // 5
    kamus, = struct.unpack_from('<I', asli_raw, 1)
    kamus = max(4096, kamus)
    e = lzma.compress(data, format=lzma.FORMAT_ALONE,
                      filters=[{'id': lzma.FILTER_LZMA1, 'dict_size': kamus, 'lc': lc, 'lp': lp, 'pb': pb}])
    out = e[:5] + struct.pack('<Q', len(data)) + e[13:]
    if lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(out) != data:
        raise Bahaya('verifikasi kompresi gagal')
    return out


def cmd_list(a):
    dz = Dz(a[0])
    tot = 0
    for i, (rel, ids) in enumerate(dz.files):
        c = dz.chunks[ids[0]]
        x, y = dz.rentang[ids[0]]
        tot += c[2]
        print(f'{c[2]:>10}  {y - x:>9}  {flag_str(c[3]):6}  {rel}')
    print(f'{len(dz.files)} file, {tot / 2**20:.1f} MiB setelah diekstrak, arsip {len(dz.data) / 2**20:.1f} MiB')


def cmd_ekstrak(a):
    dz = Dz(a[0])
    out = out_dir(a[1])
    if any(out.iterdir()):
        raise Bahaya(f'folder keluaran {out} harus kosong')
    for i, (rel, _) in enumerate(dz.files):
        atomic_write(safe_join(out, rel), dz.baca(i))
    print(f'Selesai: {len(dz.files)} file diekstrak ke {out}')


def cmd_bangun(a):
    src, ganti_dir, dst = a
    guard_not_same(src, dst) if Path(dst).exists() else None
    if os.path.abspath(src) == os.path.abspath(dst):
        raise Bahaya('keluaran tidak boleh sama dengan arsip asli')
    dz = Dz(src)
    idx = {rel.lower(): i for i, (rel, _) in enumerate(dz.files)}
    if len(idx) != len(dz.files):
        raise Bahaya('ada nama file kembar (beda huruf besar/kecil) di arsip')
    ganti = {}
    sama = 0
    root = Path(ganti_dir)
    for p in sorted(root.rglob('*')):
        if not p.is_file() or p.is_symlink():
            continue
        rel = check_rel(p.relative_to(root).as_posix())
        i = idx.get(rel.lower())
        if i is None:
            raise Bahaya(f'{rel}: tidak ada di arsip (salah nama/folder?). Tidak ada yang ditulis.')
        cid = dz.files[i][1][0]
        if dz.pakai[cid] != 1:
            raise Bahaya(f'{rel}: chunk-nya dipakai bersama file lain; belum didukung')
        if not dz.chunks[cid][3] & F_LZMA:
            raise Bahaya(f'{rel}: chunk asli bukan LZMA ({flag_str(dz.chunks[cid][3])}); belum didukung')
        baru = p.read_bytes()
        if baru == dz.baca(i):
            sama += 1               # isinya sama dengan di arsip -> chunk asli dipakai apa adanya
            continue
        ganti[cid] = (i, baru)
    if sama:
        print(f'  {sama} file di FOLDER_PENGGANTI isinya sama dengan arsip (dilewati)')
    if not ganti:
        raise Bahaya('tidak ada file yang berbeda dari isi arsip; tidak ada yang perlu dibangun')
    d = dz.data
    head = bytearray(d[:dz.awal_data])
    body = bytearray()
    urut = sorted(range(len(dz.chunks)), key=lambda c: dz.chunks[c][0])
    for cid in urut:
        a0, b0 = dz.rentang[cid]
        raw = d[a0:b0]
        row = list(dz.chunks[cid])
        if cid in ganti:
            baru = ganti[cid][1]
            raw = kompres_seperti(raw, baru)
            row[1] = row[2] = len(baru)     # konvensi arsip asli: kedua kolom = panjang asli
        row[0] = dz.awal_data + len(body)
        struct.pack_into('<IIIHH', head, dz.tabel_off + 16 * cid, *row)
        body += raw
    hasil = bytes(head) + bytes(body)
    atomic_write(dst, hasil)
    # --- verifikasi menyeluruh: baca ulang keluaran, cocokkan SEMUA file ---
    cek = Dz(dst)
    if [f[0] for f in cek.files] != [f[0] for f in dz.files]:
        raise Bahaya('verifikasi gagal: daftar file berubah')
    berubah = 0
    for i, (rel, ids) in enumerate(dz.files):
        harap = ganti[ids[0]][1] if ids[0] in ganti else dz.baca(i)
        if cek.baca(i) != harap:
            raise Bahaya(f'verifikasi gagal: isi {rel} tidak cocok')
        if ids[0] in ganti:
            berubah += 1
            print(f'  diganti: {rel}  ({len(dz.baca(i))} -> {len(harap)} byte)')
        else:
            x, y = dz.rentang[ids[0]]
            u, v = cek.rentang[ids[0]]
            if d[x:y] != cek.data[u:v]:
                raise Bahaya(f'verifikasi gagal: byte terkompresi {rel} berubah')
    print(f'VERIFIKASI OK: {len(dz.files)} file terbaca, {berubah} diganti, '
          f'{len(dz.files) - berubah} identik byte per byte. '
          f'Ukuran {len(d)} -> {len(hasil)} byte. Hasil: {dst}')


def cmd_uji(a):
    semua = '--semua' in a
    a = [x for x in a if x != '--semua']
    dz = Dz(a[0])
    urut = sorted(range(len(dz.files)), key=lambda i: dz.chunks[dz.files[i][1][0]][2])
    if not semua:
        urut = urut[:200]
    sama = 0
    for i in urut:
        cid = dz.files[i][1][0]
        if not dz.chunks[cid][3] & F_LZMA:
            continue
        x, y = dz.rentang[cid]
        raw = dz.data[x:y]
        if kompres_seperti(raw, dz.baca(i)) == raw:
            sama += 1
    print(f'{sama} dari {len(urut)} file menghasilkan byte terkompresi yang IDENTIK dengan arsip asli.')
    if sama == len(urut):
        print('Artinya format chunk buatan skrip ini persis sama dengan alat asli game.')
    else:
        print('Sebagian berbeda (wajar untuk file besar: pencari kecocokan beda). Formatnya tetap sama; '
              'hasil dekompresi tetap diverifikasi saat "bangun".')


def main():
    a = sys.argv[1:]
    if not a:
        die(__doc__)
    cmd, rest = a[0], a[1:]
    tabel = {'list': (cmd_list, 1), 'ekstrak': (cmd_ekstrak, 2), 'bangun': (cmd_bangun, 3), 'uji': (cmd_uji, None)}
    if cmd not in tabel or (tabel[cmd][1] is not None and len(rest) != tabel[cmd][1]) or not rest:
        die(__doc__)
    tabel[cmd][0](rest)


if __name__ == '__main__':
    run(main)
