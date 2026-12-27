# -*- coding: utf-8 -*-
"""Arsip halaman web milik plugin ZFBrowser (Embedded Browser) di game Unity:
file  <Game>_Data/Resources/browser_assets  (penanda "zfbRes_v1"). Isinya HTML, CSS, JS, gambar, font.

Pemakaian:
  python3 -I zfb_res.py list    browser_assets
  python3 -I zfb_res.py ekstrak browser_assets FOLDER_KELUAR
  python3 -I zfb_res.py bangun  browser_assets FOLDER_PENGGANTI KELUARAN
  python3 -I zfb_res.py uji     browser_assets

- ekstrak : semua file ditulis ke FOLDER_KELUAR (struktur folder sama dengan di arsip).
- bangun  : FOLDER_PENGGANTI berisi file yang DIUBAH, dengan path relatif yang sama persis (huruf
            besar/kecil harus sama). Boleh juga folder hasil ekstrak utuh yang sebagian filenya sudah
            diedit: file yang isinya sama dengan arsip dilewati. Urutan dan nama entri tidak diubah,
            file yang tidak diganti disalin apa adanya; hanya ukuran dan offset yang disesuaikan.
            File yang TIDAK ada di arsip ditolak (arsip ini tidak ditambah entri baru).
            Hasil diverifikasi: arsip keluaran dibaca ulang dan SETIAP file dicocokkan.
- uji     : menyusun ulang arsip tanpa perubahan dan membandingkannya byte per byte dengan aslinya.

Format (little-endian): string "zfbRes_v1" (awalan panjang 7-bit ala .NET BinaryWriter), int32
jumlah entri, lalu per entri: string nama ("/folder/file"), int64 offset mutlak, int32 panjang.
Data file mengikuti indeks, berurutan tanpa sela. Bentuk lain ditolak dengan pesan jelas.

Arsip asli tidak pernah ditulis. Isi arsip adalah DATA: jangan menjalankan skrip di dalamnya.
"""
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (Bahaya, atomic_write, check_rel, die, guard_not_same, out_dir, run,  # noqa: E402
                    safe_join)

MAGIC = 'zfbRes_v1'


def _baca_str(d, p):
    n = 0
    geser = 0
    while True:
        if p >= len(d) or geser > 28:
            raise Bahaya('indeks rusak (panjang string)')
        b = d[p]
        p += 1
        n |= (b & 0x7F) << geser
        if not b & 0x80:
            break
        geser += 7
    if p + n > len(d):
        raise Bahaya('indeks rusak (string melewati akhir file)')
    return d[p:p + n].decode('utf-8'), p + n


def _tulis_str(s):
    b = s.encode('utf-8')
    n = len(b)
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n:
            out.append(x | 0x80)
        else:
            out.append(x)
            break
    return bytes(out) + b


class Zfb:
    """Pembaca arsip browser_assets. Hanya membaca; tidak pernah menulis ke file sumber."""

    def __init__(self, path):
        self.path = Path(path)
        d = self.data = self.path.read_bytes()
        try:
            magic, p = _baca_str(d, 0)
        except (Bahaya, UnicodeDecodeError):
            magic, p = '', 0
        if magic != MAGIC:
            raise Bahaya(f'{path}: bukan arsip browser_assets ZFBrowser (penanda {d[:10]!r})')
        (n,) = struct.unpack_from('<i', d, p)
        p += 4
        if not 0 <= n <= 1_000_000:
            raise Bahaya(f'jumlah entri tidak masuk akal: {n}')
        self.entri = []      # (nama, offset, panjang)
        for _ in range(n):
            nama, p = _baca_str(d, p)
            off, ln = struct.unpack_from('<qi', d, p)
            p += 12
            if off < 0 or ln < 0 or off + ln > len(d):
                raise Bahaya(f'entri {nama!r} menunjuk ke luar file')
            self.entri.append((nama, off, ln))
        self.akhir_indeks = p
        # bentuk yang didukung: data berurutan tanpa sela, mulai tepat setelah indeks
        q = p
        for nama, off, ln in self.entri:
            if off != q:
                raise Bahaya(f'tata letak tidak dikenal: {nama!r} di offset {off}, seharusnya {q}')
            q += ln
        if q != len(d):
            raise Bahaya(f'ada {len(d) - q} byte tak dikenal di akhir arsip')
        nama_set = [e[0] for e in self.entri]
        if len(set(nama_set)) != len(nama_set):
            raise Bahaya('ada nama entri kembar; tidak didukung')

    def isi(self, i):
        _, off, ln = self.entri[i]
        return self.data[off:off + ln]

    @staticmethod
    def rel(nama):
        """Nama entri ('/a/b.html') -> path relatif yang sudah divalidasi ('a/b.html')."""
        return check_rel(nama.lstrip('/'))


def susun(entri_isi):
    """entri_isi: [(nama, bytes)] -> bytes arsip."""
    kepala = _tulis_str(MAGIC) + struct.pack('<i', len(entri_isi))
    ukuran_indeks = len(kepala) + sum(len(_tulis_str(n)) + 12 for n, _ in entri_isi)
    out = bytearray(kepala)
    off = ukuran_indeks
    for nama, b in entri_isi:
        out += _tulis_str(nama) + struct.pack('<qi', off, len(b))
        off += len(b)
    assert len(out) == ukuran_indeks
    for _, b in entri_isi:
        out += b
    return bytes(out)


def cmd_list(a):
    z = Zfb(a[0])
    for nama, off, ln in z.entri:
        print(f'{ln:>10}  {nama}')
    print(f'{len(z.entri)} file, {len(z.data)} byte')


def cmd_ekstrak(a):
    z = Zfb(a[0])
    tujuan = out_dir(a[1], not_inside=(z.path.parent,))
    for i, (nama, off, ln) in enumerate(z.entri):
        atomic_write(safe_join(tujuan, z.rel(nama)), z.isi(i))
    print(f'{len(z.entri)} file diekstrak -> {tujuan}')


def cmd_bangun(a):
    z = Zfb(a[0])
    ganti_dir = Path(a[1])
    keluar = Path(a[2])
    if not ganti_dir.is_dir():
        die(f'folder pengganti tidak ada: {ganti_dir}')
    guard_not_same(z.path, keluar)
    if keluar.exists() and keluar.is_dir():
        die(f'KELUARAN harus nama file, bukan folder: {keluar}')
    indeks = {z.rel(nama): i for i, (nama, _, _) in enumerate(z.entri)}
    baru = {}
    for f in sorted(ganti_dir.rglob('*')):
        if not f.is_file():
            continue
        rel = check_rel(f.relative_to(ganti_dir).as_posix())
        if rel not in indeks:
            raise Bahaya(f'{rel}: tidak ada di arsip (nama harus sama persis; entri baru tidak didukung)')
        b = f.read_bytes()
        if b != z.isi(indeks[rel]):
            baru[indeks[rel]] = b
    if not baru:
        die('tidak ada file yang berbeda dari isi arsip; tidak ada yang dibangun')
    hasil = susun([(nama, baru.get(i, z.isi(i))) for i, (nama, _, _) in enumerate(z.entri)])
    atomic_write(keluar, hasil)
    # verifikasi: baca ulang, cocokkan SEMUA entri
    v = Zfb(keluar)
    if [e[0] for e in v.entri] != [e[0] for e in z.entri]:
        die('VERIFIKASI GAGAL: daftar nama berubah')
    for i, (nama, _, _) in enumerate(z.entri):
        harap = baru.get(i, z.isi(i))
        if v.isi(i) != harap:
            die(f'VERIFIKASI GAGAL: isi {nama} tidak cocok')
    for i in sorted(baru):
        print(f'  diganti: {z.entri[i][0]}  ({z.entri[i][2]} -> {len(baru[i])} byte)')
    print(f'{len(baru)} file diganti, {len(z.entri) - len(baru)} file lain identik -> {keluar} ({len(hasil)} byte)')
    print('VERIFIKASI OK')


def cmd_uji(a):
    z = Zfb(a[0])
    ulang = susun([(nama, z.isi(i)) for i, (nama, _, _) in enumerate(z.entri)])
    if ulang != z.data:
        die('ROUND-TRIP GAGAL: susunan ulang tidak identik dengan arsip asli (format belum dipahami penuh)')
    print(f'ROUND-TRIP OK: {len(z.entri)} file, {len(z.data)} byte identik')


def main():
    a = sys.argv[1:]
    if not a:
        die(__doc__)
    cmd, rest = a[0], a[1:]
    tabel = {'list': (cmd_list, 1), 'ekstrak': (cmd_ekstrak, 2), 'bangun': (cmd_bangun, 3), 'uji': (cmd_uji, 1)}
    if cmd not in tabel or len(rest) != tabel[cmd][1]:
        die(__doc__)
    tabel[cmd][0](rest)


if __name__ == '__main__':
    run(main)
