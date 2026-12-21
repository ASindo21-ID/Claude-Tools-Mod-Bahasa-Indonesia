# -*- coding: utf-8 -*-
"""Cari & ganti string di MonoBehaviour Unity (teks UI/TextMeshPro statis di scene, dll),
termasuk file tanpa type tree (build game biasa).

Perintah:
  scan  FOLDER_DATA KELUARAN.json [--min 3]
        Pindai level*, sharedassets*.assets, resources.assets: ambil string ber-prefix panjang
        yang terlihat seperti teks. Hasil: daftar {file, path_id, offset, lama, baru}.
        Isi kolom "baru" HANYA untuk entri yang memang teks tampil; hapus/abaikan sisanya.
  apply FOLDER_DATA PETA.json FOLDER_KELUARAN
        Ganti string sesuai PETA (entri yang "baru"-nya diisi dan berbeda dari "lama").
        Byte di offset dicek dulu harus sama persis dengan "lama". Panjang boleh berbeda
        (padding 4 byte Unity disesuaikan). Panjang sama -> patch byte langsung (file lain tak tersentuh).

Hasil ditulis ke FOLDER_KELUARAN dengan nama file yang sama. File asli tidak diubah.
"""
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, check_rel, die, out_dir, read_json, run, write_json  # noqa: E402
import unity_util as U  # noqa: E402

LETTERS = re.compile(r'[A-Za-z\u00C0-\u024F\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]{2,}')


def files_of(data_dir):
    d = Path(data_dir)
    fs = sorted(list(d.glob('level*')) + list(d.glob('sharedassets*.assets')) + list(d.glob('resources.assets')))
    return [f for f in fs if f.suffix not in ('.resS', '.resource') and f.is_file()]


def strings_in(raw, minlen):
    i, n, out = 0, len(raw), []
    while i + 4 <= n:
        L = struct.unpack_from('<i', raw, i)[0]
        if minlen <= L <= 20000 and i + 4 + L <= n:
            b = raw[i + 4:i + 4 + L]
            try:
                t = b.decode('utf-8')
            except UnicodeDecodeError:
                t = None
            if t and LETTERS.search(t) and all(c.isprintable() or c in '\n\r\t' for c in t) \
                    and (' ' in t or '\n' in t or not re.fullmatch(r'[A-Za-z0-9_./\\:-]+', t)):
                out.append((i, t))
                i += 4 + L
                continue
        i += 4
    return out


def cmd_scan(data_dir, out, minlen):
    res = []
    for f in files_of(data_dir):
        try:
            env = U.load(f)
        except Exception as e:
            print(f'[LEWAT] {f.name}: {e}')
            continue
        for o in env.objects:
            if o.type.name != 'MonoBehaviour':
                continue
            for off, t in strings_in(o.get_raw_data(), minlen):
                res.append({'file': f.name, 'path_id': o.path_id, 'offset': off, 'lama': t, 'baru': ''})
    write_json(out, res)
    print(f'{len(res)} string -> {out}')


def replace_one(raw, off, old, new):
    ob, nb = old.encode('utf-8'), new.encode('utf-8')
    L = struct.unpack_from('<i', raw, off)[0]
    if L != len(ob) or raw[off + 4:off + 4 + L] != ob:
        die(f'isi di offset {off} tidak cocok dengan "lama" ({old[:40]!r}); peta basi/salah file')
    pad_old = (-(4 + len(ob))) % 4
    pad_new = (-(4 + len(nb))) % 4
    end_old = off + 4 + len(ob) + pad_old
    if any(raw[off + 4 + len(ob):end_old]):
        die(f'padding setelah string di offset {off} tidak nol; struktur tidak dikenali, dibatalkan')
    return raw[:off] + struct.pack('<i', len(nb)) + nb + b'\0' * pad_new + raw[end_old:]


def cmd_apply(data_dir, peta, outd):
    od = out_dir(outd, not_inside=[data_dir])
    items = [e for e in read_json(peta) if e.get('baru') and e['baru'] != e['lama']]
    by = {}
    for e in items:
        by.setdefault(check_rel(e['file']), []).append(e)
    for fname, es in by.items():
        src = Path(data_dir, fname)
        dst = od / fname
        if all(len(e['baru'].encode()) == len(e['lama'].encode()) for e in es):
            # panjang sama: patch byte langsung, sisa file identik
            env = U.load(src)
            objs = {o.path_id: o for o in env.objects}
            data = bytearray(src.read_bytes())
            for e in es:
                o = objs[e['path_id']]
                start = o.byte_start + e['offset']
                ob = e['lama'].encode()
                if data[start:start + 4] != struct.pack('<i', len(ob)) or data[start + 4:start + 4 + len(ob)] != ob:
                    die(f'{fname}: isi tidak cocok di path_id {e["path_id"]} offset {e["offset"]}')
                data[start + 4:start + 4 + len(ob)] = e['baru'].encode()
            atomic_write(dst, bytes(data))
        else:
            env = U.load(src)
            objs = {o.path_id: o for o in env.objects}
            per = {}
            for e in es:
                per.setdefault(e['path_id'], []).append(e)
            for pid, lst in per.items():
                raw = objs[pid].get_raw_data()
                for e in sorted(lst, key=lambda e: -e['offset']):  # dari belakang agar offset tetap
                    raw = replace_one(raw, e['offset'], e['lama'], e['baru'])
                objs[pid].set_raw_data(raw)
            U.save(env, src, dst)
        print(f'{fname}: {len(es)} string diganti -> {dst}')


def main():
    a = [x for x in sys.argv[1:]]
    minlen = 3
    if '--min' in a:
        k = a.index('--min')
        minlen = int(a[k + 1])
        del a[k:k + 2]
    if len(a) == 3 and a[0] == 'scan':
        cmd_scan(a[1], a[2], minlen)
    elif len(a) == 4 and a[0] == 'apply':
        cmd_apply(a[1], a[2], a[3])
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
