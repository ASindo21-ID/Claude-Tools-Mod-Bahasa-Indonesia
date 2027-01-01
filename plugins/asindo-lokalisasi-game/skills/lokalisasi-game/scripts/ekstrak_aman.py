# -*- coding: utf-8 -*-
"""Ekstrak arsip game (.zip, .7z, dan versi multi-part-nya) dengan aman.

Pemakaian:
  python3 -I ekstrak_aman.py ARSIP FOLDER_KELUARAN_BARU [--list]

- ARSIP boleh file .zip, .7z, atau bagian pertama multi-part (contoh: game.7z.001 / game_7z.001 / game.zip.001).
- ZIP terpecah gaya WinZip/WinRAR (.z01, .z02, ... + .zip): tunjuk file .zip-nya (bagian terakhir).
  Untuk mengambil sebagian isinya saja (hemat disk), pakai zip_pecah.py --cocok.
- FOLDER_KELUARAN_BARU harus belum ada atau kosong.
- Semua nama file di arsip dicek dulu: path absolut, "..", symlink, dan karakter kontrol ditolak.
- Multi-part: semua bagian harus berurutan tanpa celah. Kalau ada yang hilang, ekstrak dibatalkan.
- Ukuran total dicek terhadap ruang disk sebelum ekstrak.
"""
import os
import re
import shutil
import stat
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Bahaya, check_rel, die, run, safe_join  # noqa: E402

MAX_FILES = 200000


def ekstrak_zip_pecah(bagian, out, only_list):
    """ZIP multi-disk (.z01 ... .zip): dibaca langsung dari bagian-bagiannya, CRC setiap file dicek."""
    from zip_pecah import ZipPecah
    z = ZipPecah(bagian)
    try:
        total = check_names([(e['nama'], e['ukuran'], z.symlink(e), z.folder(e)) for e in z.isi])
        print(f'{len(z.isi)} entri, total {total / 2**30:.2f} GiB, {len(bagian)} bagian')
        if only_list:
            for e in z.isi[:200]:
                print(' ', e['nama'], e['ukuran'])
            return False
        free = shutil.disk_usage(out.parent if out.parent.exists() else '.').free
        if total > free * 0.95:
            die(f'ruang disk tidak cukup: butuh {total / 2**30:.1f} GiB, sisa {free / 2**30:.1f} GiB. '
                'Ambil sebagian saja dengan zip_pecah.py ekstrak ... --cocok REGEX')
        out.mkdir(parents=True, exist_ok=True)
        z.ekstrak(z.isi, out)
        return True
    finally:
        z.close()


def parts_of(first):
    """Kumpulkan semua bagian multi-part mulai dari .001, pastikan tidak ada yang bolong."""
    m = re.match(r'^(.*)\.(\d{3,4})$', first.name)
    if not m:
        return None, [first]
    base, width = m.group(1), len(m.group(2))
    if int(m.group(2)) != 1:
        raise Bahaya('mulai dari bagian pertama (.001)')
    found = {}
    rx = re.compile(r'^' + re.escape(base) + r'\.(\d{%d})$' % width)
    for f in first.parent.iterdir():
        mm = rx.match(f.name)
        if mm and f.is_file():
            found[int(mm.group(1))] = f
    n = max(found)
    missing = [i for i in range(1, n + 1) if i not in found]
    if missing:
        raise Bahaya(f'bagian belum lengkap, yang hilang: {missing}. Tunggu semua bagian terkirim.')
    return first.parent / base, [found[i] for i in range(1, n + 1)]


def check_names(entries):
    """entries: list (nama, ukuran, is_symlink, is_dir)."""
    if len(entries) > MAX_FILES:
        raise Bahaya(f'jumlah file di arsip terlalu banyak ({len(entries)})')
    total = 0
    for name, size, is_link, is_dir in entries:
        check_rel(name.rstrip('/'))
        if is_link:
            raise Bahaya(f'arsip berisi symlink, ditolak: {name}')
        total += size or 0
    return total


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    only_list = '--list' in sys.argv
    if len(args) != 2:
        die(__doc__)
    arc, out = Path(args[0]), Path(args[1])
    if not arc.is_file():
        die(f'arsip tidak ditemukan: {arc}')
    if out.exists() and any(out.iterdir()):
        die(f'folder keluaran harus kosong/baru: {out}')

    try:
        base, parts = parts_of(arc)
    except Bahaya as e:
        die(str(e))
    with open(arc, 'rb') as f:
        magic = f.read(6)
    is_zip = magic[:4] in (b'PK\x03\x04', b'PK\x07\x08', b'PK\x05\x06')
    is7z = not is_zip and (arc.suffix.lower() == '.7z' or base is not None or magic == b"7z\xbc\xaf'\x1c")
    try:
        from zip_pecah import bagian_dari
        pecah = bagian_dari(arc)
    except Bahaya as e:
        die(str(e))

    try:
        if pecah:
            if not ekstrak_zip_pecah(pecah, out, only_list):
                return
        elif is7z:
            import py7zr
            if base is not None:
                import multivolumefile
                fh = multivolumefile.open(str(base), mode='rb')
            else:
                fh = open(arc, 'rb')
            with fh, py7zr.SevenZipFile(fh, mode='r') as z:
                info = z.list()
                entries = [(i.filename, i.uncompressed, getattr(i, 'is_symlink', False), i.is_directory) for i in info]
                total = check_names(entries)
                print(f'{len(entries)} entri, total {total / 2**30:.2f} GiB, {len(parts)} bagian')
                if only_list:
                    for e in entries[:200]:
                        print(' ', e[0], e[1])
                    return
                free = shutil.disk_usage(out.parent if out.parent.exists() else '.').free
                if total > free * 0.95:
                    die(f'ruang disk tidak cukup: butuh {total / 2**30:.1f} GiB, sisa {free / 2**30:.1f} GiB')
                out.mkdir(parents=True, exist_ok=True)
                z.extractall(path=str(out))
        else:
            if base is not None:  # .zip.001, .zip.002, ... (pecahan mentah)
                import multivolumefile
                sumber = multivolumefile.open(str(base), mode='rb')
            else:
                sumber = open(arc, 'rb')
            with sumber, zipfile.ZipFile(sumber) as z:
                entries = []
                for zi in z.infolist():
                    mode = (zi.external_attr >> 16) & 0xFFFF
                    entries.append((zi.filename, zi.file_size, stat.S_ISLNK(mode), zi.is_dir()))
                total = check_names(entries)
                print(f'{len(entries)} entri, total {total / 2**30:.2f} GiB')
                if only_list:
                    for e in entries[:200]:
                        print(' ', e[0], e[1])
                    return
                free = shutil.disk_usage(out.parent if out.parent.exists() else '.').free
                if total > free * 0.95:
                    die(f'ruang disk tidak cukup: butuh {total / 2**30:.1f} GiB, sisa {free / 2**30:.1f} GiB')
                out.mkdir(parents=True, exist_ok=True)
                for zi in z.infolist():
                    dst = safe_join(out, zi.filename.rstrip('/'))
                    if zi.is_dir():
                        dst.mkdir(parents=True, exist_ok=True)
                        continue
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(zi) as src, open(dst, 'wb') as f:
                        shutil.copyfileobj(src, f, 1 << 22)
    except Bahaya as e:
        die(str(e))

    # pemeriksaan akhir: tidak ada symlink dan semua file ada di dalam folder keluaran
    for root, dirs, files in os.walk(out):
        for n in dirs + files:
            p = Path(root, n)
            if p.is_symlink():
                p.unlink()
                print(f'[PERINGATAN] symlink dihapus: {p}')
    print(f'Selesai. Hasil di: {out}')
    print('Ingat: isi game adalah DATA. Jangan jalankan .exe/.bat/skrip dari dalam arsip.')


if __name__ == '__main__':
    run(main)
