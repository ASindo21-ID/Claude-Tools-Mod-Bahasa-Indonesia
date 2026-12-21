# -*- coding: utf-8 -*-
"""Bungkus hasil mod menjadi ZIP siap bagikan (+ BACA DULU.txt), dipecah otomatis per batas ukuran.

Pemakaian:
  python3 -I buat_paket.py FOLDER_MOD BACA_DULU.txt NAMA_DASAR [--maks-mib 400] [--folder-keluaran .]

- FOLDER_MOD: isinya disusun seperti folder game (mis. Game_Data/...), dimasukkan apa adanya.
- BACA_DULU.txt ditulis ulang sebagai Windows-1252 + CRLF (aman dibuka Notepad lama) dan ikut di setiap bagian.
  Karakter yang tidak ada di cp1252 akan ditolak (ganti dulu).
- Kalau total > batas, file dibagi ke NAMA_DASAR_Bagian1.zip, _Bagian2.zip, ... (tiap bagian bisa
  diekstrak sendiri, isinya tidak saling menimpa). Satu file yang sendirian melebihi batas -> gagal
  (pakai patch_rentang.py supaya kecil).
"""
import os
import sys
import zipfile
import zlib
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import check_rel, die, run  # noqa: E402

LEVEL = 6


def deflated_size(p):
    c = zlib.compressobj(LEVEL, zlib.DEFLATED, -15)
    n = 0
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            n += len(c.compress(b))
    return n + len(c.flush()) + 200 + 2 * len(str(p))


def main():
    a = sys.argv[1:]

    def opt(k, d):
        if k in a:
            i = a.index(k)
            v = a[i + 1]
            del a[i:i + 2]
            return v
        return d
    maks = int(float(opt('--maks-mib', 400)) * 2**20)
    outdir = Path(opt('--folder-keluaran', '.'))
    if len(a) != 3:
        die(__doc__)
    mod, baca, base = Path(a[0]), Path(a[1]), a[2]
    txt = baca.read_text(encoding='utf-8')
    try:
        baca_bytes = txt.replace('\r\n', '\n').replace('\n', '\r\n').encode('cp1252')
    except UnicodeEncodeError as e:
        die(f'BACA DULU berisi karakter di luar cp1252: {txt[e.start:e.end]!r} (posisi {e.start})')
    files = []
    for p in sorted(mod.rglob('*')):
        if p.is_file() and not p.is_symlink():
            rel = check_rel(p.relative_to(mod).as_posix())
            if rel.lower() in ('baca dulu.txt',):
                continue
            files.append((rel, p, deflated_size(p)))
    total = sum(s for _, _, s in files) + len(baca_bytes)
    budget = maks - len(baca_bytes) - 4096
    big = [r for r, _, s in files if s > budget]
    if big:
        die(f'file terlalu besar untuk satu bagian walau dikompres: {big}')
    if total <= maks:
        groups = [files]
    else:
        groups = []
        for f in sorted(files, key=lambda x: -x[2]):  # first-fit decreasing
            for g in groups:
                if sum(x[2] for x in g) + f[2] <= budget:
                    g.append(f)
                    break
            else:
                groups.append([f])
    outdir.mkdir(parents=True, exist_ok=True)
    outs = []
    for i, g in enumerate(groups, 1):
        name = f'{base}.zip' if len(groups) == 1 else f'{base}_Bagian{i}.zip'
        out = outdir / name
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=LEVEL) as z:
            z.writestr('BACA DULU.txt', baca_bytes)
            for rel, p, _ in sorted(g):
                z.write(p, rel)
        with zipfile.ZipFile(out) as z:
            bad = z.testzip()
            if bad:
                die(f'zip rusak: {out} ({bad})')
        sz = out.stat().st_size
        if sz > maks:
            die(f'{out} melebihi batas ({sz / 2**20:.1f} MiB)')
        outs.append(out)
        print(f'{out}  {sz / 2**20:.1f} MiB  {len(g)} file')
    print('OK, semua zip sudah dites.')


if __name__ == '__main__':
    run(main)
