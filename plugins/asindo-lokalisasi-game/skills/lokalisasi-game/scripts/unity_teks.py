# -*- coding: utf-8 -*-
"""TextAsset di file Unity (.assets / .bundle / data.unity3d): daftar, ambil, dan ganti isinya.

Perintah:
  list  FILE_UNITY                      daftar TextAsset (path_id, nama, ukuran, cuplikan)
  dump  FILE_UNITY FOLDER_KELUARAN      simpan tiap TextAsset ke file <nama>__<path_id>.txt (byte apa adanya)
  build FILE_UNITY PETA.json FILE_KELUARAN
        PETA.json: {"<path_id>": "path/file_baru.txt", ...}  (path relatif terhadap lokasi PETA.json)
        Isi TextAsset diganti dengan isi file baru, lalu disimpan ke FILE_KELUARAN (bukan file asli).

File yang berisi beberapa bagian (data.unity3d, bundle scene) memakai kunci "<bagian>:<path_id>", mis.
"resources.assets:123", karena path_id hanya unik di dalam satu bagian. `list` menampilkan kuncinya.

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


def textassets(env, path):
    """(bagian, objek) semua TextAsset. bagian kosong kalau filenya cuma berisi satu bagian."""
    S = U.bagian(env, path)
    if not S:
        die(f'{path}: bukan file data Unity')
    for nm, sf in S.items():
        for o in sf.objects.values():
            if o.type.name == 'TextAsset':
                yield nm if len(S) > 1 else '', o


def kunci(nm, o):
    return f'{nm}:{o.path_id}' if nm else str(o.path_id)


def pilih(T, k, src):
    """Objek untuk satu kunci PETA. Kunci tanpa nama bagian diterima kalau path_id-nya hanya ada di satu bagian."""
    if k in T:
        return T[k]
    calon = [x for x in T if x.rpartition(':')[2] == k]
    if len(calon) > 1:
        die(f'path_id {k} ada di beberapa bagian; pakai salah satu: {", ".join(sorted(calon))}')
    if not calon:
        die(f'path_id {k} bukan TextAsset di {src}')
    return T[calon[0]]


def as_bytes(d):
    s = d.m_Script
    return s.encode('utf-8', 'surrogateescape') if isinstance(s, str) else bytes(s)


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == 'list':
        env = U.load(a[1])
        for nm, o in textassets(env, a[1]):
            d = o.read()
            b = as_bytes(d)
            prev = b[:200].decode('utf-8', 'replace')[:60].replace('\n', ' ')
            print(f'{kunci(nm, o):>22}  {len(b):>9}  {d.m_Name[:40]:40s}  {prev}')
    elif len(a) == 3 and a[0] == 'dump':
        env = U.load(a[1])
        od = out_dir(a[2], not_inside=[Path(a[1]).parent])
        n = 0
        for nm, o in textassets(env, a[1]):
            d = o.read()
            atomic_write(od / f"{clean(d.m_Name)}__{clean(nm) + '__' if nm else ''}{o.path_id}.txt", as_bytes(d))
            n += 1
        print(f'{n} TextAsset -> {od}')
    elif len(a) == 4 and a[0] == 'build':
        src, peta, out = a[1], a[2], a[3]
        mp = read_json(peta)
        base = Path(peta).resolve().parent
        env = U.load(src)
        T = {kunci(nm, o): (nm or Path(src).name, o) for nm, o in textassets(env, src)}
        sebelum, berubah, cek = U.sidik(env, src), {}, []
        for k, rel in mp.items():
            nm, o = pilih(T, k, src)
            new = safe_join(base, rel).read_bytes()
            d = o.read()
            d.m_Script = new.decode('utf-8', 'surrogateescape')
            d.save()
            berubah[nm, o.path_id] = o.data
            cek.append((k, nm, o.path_id, new))
            print(f'{k} {d.m_Name}: {len(new)} byte')
        size = U.save(env, src, out)
        # verifikasi: muat ulang hasil, bandingkan isinya, dan pastikan objek lain tidak ikut berubah
        env = U.load(out)
        S = U.bagian(env, src)
        salah = [k for k, nm, pid, new in cek if as_bytes(S[nm].objects[pid].read()) != new] \
            or U.periksa_hasil(env, src, sebelum, berubah)
        if salah:
            os.unlink(out)
            die(f'verifikasi gagal pada {salah[:5]}, tidak ada file yang ditulis')
        print(f'OK -> {out} ({size} byte), isi sudah dicek ulang, objek lain identik')
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
