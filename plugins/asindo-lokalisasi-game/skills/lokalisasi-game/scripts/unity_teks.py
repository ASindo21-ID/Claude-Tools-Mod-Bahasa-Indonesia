# -*- coding: utf-8 -*-
"""TextAsset di file Unity (.assets / .bundle): daftar, ambil, dan ganti isinya.

Perintah:
  list  FILE_UNITY                      daftar TextAsset (path_id, nama, ukuran, cuplikan)
  dump  FILE_UNITY FOLDER_KELUARAN      simpan tiap TextAsset ke file <nama>__<path_id>.txt (byte apa adanya)
  build FILE_UNITY PETA.json FILE_KELUARAN
        PETA.json: {"<path_id>": "path/file_baru.txt", ...}  (path relatif terhadap lokasi PETA.json)
        Isi TextAsset diganti dengan isi file baru, lalu disimpan ke FILE_KELUARAN (bukan file asli).

Contoh pemakaian umum: tabel bahasa berbentuk JSON/CSV/XML di TextAsset (mis. I2 Localization
yang diekspor, tabel {"e":[{"k":..,"v":..}]}, dll).
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, die, out_dir, read_json, run, safe_join  # noqa: E402
import unity_util as U  # noqa: E402


def clean(name):
    return re.sub(r'[^A-Za-z0-9._-]+', '_', name)[:80] or 'tanpa_nama'


def textassets(env):
    for o in env.objects:
        if o.type.name == 'TextAsset':
            yield o, o.read()


def as_bytes(d):
    s = d.m_Script
    return s.encode('utf-8', 'surrogateescape') if isinstance(s, str) else bytes(s)


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == 'list':
        env = U.load(a[1])
        for o, d in textassets(env):
            b = as_bytes(d)
            prev = b[:200].decode('utf-8', 'replace')[:60].replace('\n', ' ')
            print(f'{o.path_id:>22}  {len(b):>9}  {d.m_Name[:40]:40s}  {prev}')
    elif len(a) == 3 and a[0] == 'dump':
        env = U.load(a[1])
        od = out_dir(a[2], not_inside=[Path(a[1]).parent])
        n = 0
        for o, d in textassets(env):
            atomic_write(od / f'{clean(d.m_Name)}__{o.path_id}.txt', as_bytes(d))
            n += 1
        print(f'{n} TextAsset -> {od}')
    elif len(a) == 4 and a[0] == 'build':
        src, peta, out = a[1], a[2], a[3]
        mp = read_json(peta)
        base = Path(peta).resolve().parent
        env = U.load(src)
        objs = {str(o.path_id): o for o in env.objects}
        for pid, rel in mp.items():
            if pid not in objs or objs[pid].type.name != 'TextAsset':
                die(f'path_id {pid} bukan TextAsset di {src}')
            new = safe_join(base, rel).read_bytes()
            d = objs[pid].read()
            d.m_Script = new.decode('utf-8', 'surrogateescape')
            d.save()
            print(f'{pid} {d.m_Name}: {len(new)} byte')
        size = U.save(env, src, out)
        # verifikasi: muat ulang hasil dan bandingkan isinya
        env2 = U.load(out)
        o2 = {str(o.path_id): o for o in env2.objects}
        for pid, rel in mp.items():
            if as_bytes(o2[pid].read()) != safe_join(base, rel).read_bytes():
                die(f'verifikasi gagal untuk {pid}')
        print(f'OK -> {out} ({size} byte), isi sudah dicek ulang')
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
