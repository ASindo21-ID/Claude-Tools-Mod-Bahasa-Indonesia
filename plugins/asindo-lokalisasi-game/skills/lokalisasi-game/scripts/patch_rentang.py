# -*- coding: utf-8 -*-
"""Patch kecil untuk distribusi mod: hanya byte yang berubah yang disimpan, bukan file game utuh.
(Mod tekstur di file .resS ratusan MB biasanya jadi patch beberapa MB saja.)

Perintah:
  buat       FOLDER_ASLI FOLDER_MOD PATCH.zip
             FOLDER_MOD berisi file hasil mod dengan susunan folder yang sama seperti game.
             File berukuran sama -> disimpan rentang byte yang berbeda saja.
             File yang membesar dengan data tambahan di ujung (mis. .ucas hasil unreal_iostore.py patch)
             -> disimpan rentang yang berbeda + ekor tambahannya saja.
             data.unity3d (dan UnityFS lain) yang sebagian besar bloknya masih sama dengan aslinya
             -> disimpan daftar salinan dari file asli + blok yang berubah saja, walaupun letaknya bergeser.
             File lain yang berukuran beda / file baru -> disimpan utuh (biasanya kecil: dll, bundle teks, katalog).
             File game yang terpaksa disimpan utuh ditandai [CEK]: patch-nya berisi file game, jangan diunggah ke publik.
  pasang     FOLDER_GAME PATCH.zip [--backup FOLDER_BACKUP]
             1) Semua file asli dicek SHA-256 dulu (versi game harus sama persis); kalau ada satu saja
                yang beda, TIDAK ADA file yang diubah.
             2) File asli disalin ke folder backup (default: <FOLDER_GAME>_backup_asindo).
             3) Hasil ditulis ke file sementara, dicek SHA-256-nya, baru menggantikan file asli.
             Kalau gagal di tengah jalan (mis. patch rusak), file yang sempat diganti dikembalikan.
  kembalikan FOLDER_GAME FOLDER_BACKUP
             Kembalikan file dari backup (yang dibuat perintah pasang).

Keamanan: path di dalam patch divalidasi (tidak boleh absolut / ".." / keluar folder game),
hanya anggota zip yang tercantum di manifest yang dibaca, ukuran dicek, tidak ada kode yang dijalankan.
"""
import io
import json
import os
import struct
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Bahaya, check_rel, copy_file, die, guard_not_same, run, safe_join, sha256_file  # noqa: E402

FORMAT = 'asindo-patch-1'
CHUNK = 1 << 22
GAP = 64
MAX_MANIFEST = 4 << 20
BARU = (1 << 64) - 1          # mode 'susun': langkah ini mengambil data dari patch, bukan dari file asli
MAKS_LANGKAH = 1 << 22


def diff_ranges(a, b, limit=None):
    """Rentang (offset, panjang) yang berbeda antara dua file (sampai `limit` byte pertama)."""
    out = []
    if limit is None:
        limit = Path(a).stat().st_size
    with open(a, 'rb') as fa, open(b, 'rb') as fb:
        base = 0
        while base < limit:
            n = min(CHUNK, limit - base)
            ca, cb = fa.read(n), fb.read(n)
            if not ca:
                break
            if ca != cb:
                import numpy as np
                x = np.frombuffer(ca, np.uint8) != np.frombuffer(cb, np.uint8)
                idx = np.flatnonzero(x)
                start = prev = int(idx[0])
                for i in idx[1:]:
                    i = int(i)
                    if i - prev > GAP:
                        out.append((base + start, prev - start + 1))
                        start = i
                    prev = i
                out.append((base + start, prev - start + 1))
            base += len(ca)
    merged = []
    for off, ln in out:
        if merged and off - (merged[-1][0] + merged[-1][1]) <= GAP:
            merged[-1] = (merged[-1][0], off + ln - merged[-1][0])
        else:
            merged.append((off, ln))
    return merged


def grow_worth(o, p):
    """Mode 'grow' hanya dipakai bila bagian awal file hampir sama (perubahan < 25% ukuran)."""
    osz = o.stat().st_size
    changed = sum(ln for _, ln in diff_ranges(o, p, osz))
    return changed + (p.stat().st_size - osz) < 0.25 * p.stat().st_size


def langkah_unityfs(o, p):
    """Cara menyusun p dari blok-blok milik o: [(letak di o atau BARU, letak di p, panjang)]. None kalau bukan UnityFS."""
    with open(o, 'rb') as fo, open(p, 'rb') as fp:
        if fo.read(8) != b'UnityFS\0' or fp.read(8) != b'UnityFS\0':
            return None
        import hashlib
        import data_unity3d as D3
        a, b = D3.peta(o), D3.peta(p)
        if not a or not b:
            return None

        def sidik(f, letak, n):
            f.seek(letak)
            return n, hashlib.sha256(f.read(n)).digest()
        kamus = {}
        for letak, n, _u, _fl in a['blok']:
            kamus.setdefault(sidik(fo, letak, n), letak)
        out, pos = [], 0

        def tambah(dari, letak, n):
            if n and out and out[-1][0] == BARU == dari:
                out[-1] = (BARU, out[-1][1], out[-1][2] + n)
            elif n and out and BARU not in (dari, out[-1][0]) and out[-1][0] + out[-1][2] == dari:
                out[-1] = (*out[-1][:2], out[-1][2] + n)
            elif n:
                out.append((dari, letak, n))
        for letak, n, _u, _fl in b['blok']:
            tambah(BARU, pos, letak - pos)
            tambah(kamus.get(sidik(fp, letak, n), BARU), letak, n)
            pos = letak + n
        tambah(BARU, pos, p.stat().st_size - pos)
    return out


def cmd_buat(asli, mod, out):
    asli, mod = Path(asli), Path(mod)
    files = []
    zbuf = zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6)
    with zbuf as z:
        for p in sorted(mod.rglob('*')):
            if not p.is_file() or p.is_symlink():
                continue
            rel = check_rel(p.relative_to(mod).as_posix())
            o = asli / rel
            ent = {'path': rel, 'result_sha256': sha256_file(p), 'result_size': p.stat().st_size}
            if o.is_file():
                ent['orig_sha256'] = sha256_file(o)
                ent['orig_size'] = o.stat().st_size
                if ent['orig_sha256'] == ent['result_sha256']:
                    continue
            else:
                ent['orig_sha256'] = None
            k = len(files)
            susun = langkah_unityfs(o, p) if o.is_file() else None
            baru = sum(n for dari, _l, n in susun if dari == BARU) if susun else 0
            if susun and baru < 0.7 * p.stat().st_size and len(susun) <= MAKS_LANGKAH:
                ent.update(mode='susun', member=f'data/{k}.bin', langkah=len(susun), member_size=16 * len(susun) + baru)
                zi = zipfile.ZipInfo(ent['member'])
                zi.compress_type = zipfile.ZIP_DEFLATED
                with z.open(zi, 'w', force_zip64=True) as fz, open(p, 'rb') as fp:
                    fz.write(b''.join(struct.pack('<QQ', dari, n) for dari, _l, n in susun))
                    for dari, letak, n in susun:
                        if dari == BARU:
                            fp.seek(letak)
                            while n:
                                d = fp.read(min(CHUNK, n))
                                fz.write(d)
                                n -= len(d)
            elif o.is_file() and o.stat().st_size == p.stat().st_size:
                rs = diff_ranges(o, p)
                buf = io.BytesIO()
                with open(p, 'rb') as fp:
                    for off, ln in rs:
                        fp.seek(off)
                        buf.write(struct.pack('<QI', off, ln))
                        buf.write(fp.read(ln))
                ent.update(mode='ranges', member=f'data/{k}.bin', ranges=len(rs), member_size=buf.tell())
                z.writestr(ent['member'], buf.getvalue())
            elif o.is_file() and p.stat().st_size > o.stat().st_size and grow_worth(o, p):
                osz = o.stat().st_size
                rs = diff_ranges(o, p, osz)
                buf = io.BytesIO()
                with open(p, 'rb') as fp:
                    for off, ln in rs:
                        fp.seek(off)
                        buf.write(struct.pack('<QI', off, ln))
                        buf.write(fp.read(ln))
                    fp.seek(osz)
                    buf.write(fp.read())
                ent.update(mode='grow', member=f'data/{k}.bin', ranges=len(rs), member_size=buf.tell())
                z.writestr(ent['member'], buf.getvalue())
            else:
                ent.update(mode='full', member=f'data/{k}.bin', member_size=p.stat().st_size)
                z.write(p, ent['member'])
            files.append(ent)
            print(f"{ent['mode']:6s} {rel}  ({ent['member_size']:,} byte)")
            if ent['mode'] == 'full' and ent['orig_sha256'] and p.stat().st_size > 20 << 20:
                print('       [CEK] disimpan utuh, jadi patch ini berisi file game. Jangan diunggah ke publik.')
        z.writestr('manifest.json', json.dumps({'format': FORMAT, 'files': files}, indent=1))
    print(f'{len(files)} file -> {out} ({Path(out).stat().st_size:,} byte)')


def read_manifest(z):
    info = z.getinfo('manifest.json')
    if info.file_size > MAX_MANIFEST:
        raise Bahaya('manifest terlalu besar')
    m = json.loads(z.read(info).decode('utf-8'))
    if m.get('format') != FORMAT:
        raise Bahaya('format patch tidak dikenal')
    for e in m['files']:
        e['path'] = check_rel(e['path'])
        check_rel(e['member'])
        if e['mode'] not in ('ranges', 'full', 'grow', 'susun'):
            raise Bahaya('mode tidak dikenal')
        if not isinstance(e.get('result_size'), int) or not 0 <= e['result_size'] < 1 << 40:
            raise Bahaya('ukuran hasil tidak sah')
        if e['mode'] == 'grow' and not (isinstance(e.get('orig_size'), int) and 0 <= e['orig_size'] < e['result_size']):
            raise Bahaya('ukuran asli tidak sah')
        if e['mode'] == 'susun' and not (isinstance(e.get('langkah'), int) and 0 < e['langkah'] <= MAKS_LANGKAH):
            raise Bahaya('jumlah langkah tidak sah')
        if z.getinfo(e['member']).file_size != e['member_size']:
            raise Bahaya(f"ukuran anggota zip tidak cocok: {e['member']}")
    return m


def terapkan_susun(z, e, src, tmp):
    """Susun hasil dari potongan file asli + data baru di dalam patch."""
    size, total = Path(src).stat().st_size, 0
    with z.open(e['member']) as fi, open(src, 'rb') as fs, open(tmp, 'wb') as fo:
        kepala = fi.read(16 * e['langkah'])
        if len(kepala) != 16 * e['langkah']:
            raise Bahaya('data patch terpotong')
        for dari, n in struct.iter_unpack('<QQ', kepala):
            total += n
            if total > e['result_size'] or dari != BARU and dari + n > size:
                raise Bahaya('langkah patch di luar ukuran file')
            f = fi if dari == BARU else fs
            if dari != BARU:
                fs.seek(dari)
            while n:
                d = f.read(min(CHUNK, n))
                if not d:
                    raise Bahaya('data patch terpotong')
                fo.write(d)
                n -= len(d)
        if fi.read(1):
            raise Bahaya('data patch berlebih')


def apply_one(z, e, src, tmp):
    if e['mode'] == 'susun':
        return terapkan_susun(z, e, src, tmp)
    if e['mode'] == 'full':
        with z.open(e['member']) as fi, open(tmp, 'wb') as fo:
            while True:
                b = fi.read(CHUNK)
                if not b:
                    break
                fo.write(b)
        return
    copy_file(src, tmp)
    size = Path(tmp).stat().st_size
    with z.open(e['member']) as fi, open(tmp, 'r+b') as fo:
        for _ in range(e['ranges']):
            hdr = fi.read(12)
            off, ln = struct.unpack('<QI', hdr)
            if off + ln > size:
                raise Bahaya('rentang patch di luar ukuran file')
            data = fi.read(ln)
            if len(data) != ln:
                raise Bahaya('data patch terpotong')
            fo.seek(off)
            fo.write(data)
        if e['mode'] == 'grow':
            if e.get('orig_size') is None or size != e['orig_size']:
                raise Bahaya('ukuran file asli tidak cocok')
            fo.seek(size)
            want = e['result_size'] - size
            got = 0
            while got < want:
                b = fi.read(min(CHUNK, want - got))
                if not b:
                    raise Bahaya('data patch terpotong')
                fo.write(b)
                got += len(b)
        if fi.read(1):
            raise Bahaya('data patch berlebih')


def cmd_pasang(game, patch, backup):
    game = Path(game)
    backup = Path(backup) if backup else game.parent / (game.name + '_backup_asindo')
    with zipfile.ZipFile(patch) as z:
        try:
            m = read_manifest(z)
        except (Bahaya, KeyError, ValueError) as ex:
            die(f'patch tidak sah: {ex}')
        # 1) cek semua dulu
        bad = []
        for e in m['files']:
            t = safe_join(game, e['path'])
            if e['orig_sha256'] is None:
                if t.exists() and sha256_file(t) != e['result_sha256']:
                    bad.append(f"{e['path']}: file sudah ada dan berbeda")
                continue
            if not t.is_file():
                bad.append(f"{e['path']}: tidak ditemukan")
            elif sha256_file(t) not in (e['orig_sha256'], e['result_sha256']):
                bad.append(f"{e['path']}: versi berbeda (game sudah di-update / file sudah diubah)")
        if bad:
            die('Patch TIDAK dipasang, tidak ada file yang diubah:\n  ' + '\n  '.join(bad))
        # 2) backup + 3) tulis
        backup.mkdir(parents=True, exist_ok=True)
        log, terganti = [], []
        try:
            for e in m['files']:
                t = safe_join(game, e['path'])
                if t.exists() and sha256_file(t) == e['result_sha256']:
                    print(f"sudah terpasang: {e['path']}")
                    continue
                b = safe_join(backup, e['path']) if t.exists() else None
                if b and (not b.exists() or sha256_file(b) != e['orig_sha256']):      # backup lama bisa dari versi game sebelumnya
                    copy_file(t, b)
                log.append({'path': e['path'], 'existed': b is not None})
                tmp = t.with_name('.' + t.name + '.asindo_tmp')
                t.parent.mkdir(parents=True, exist_ok=True)
                try:
                    apply_one(z, e, t, tmp)
                    if sha256_file(tmp) != e['result_sha256']:
                        raise Bahaya(f"hasil tidak cocok untuk {e['path']}")
                    os.replace(tmp, t)
                except BaseException:
                    if tmp.exists():
                        tmp.unlink()
                    raise
                terganti.append((t, b))
                print(f"terpasang: {e['path']}")
        except BaseException:                                  # gagal di tengah jalan: jangan tinggalkan game setengah terpasang
            for t, b in reversed(terganti):
                copy_file(b, t) if b else t.unlink()
            if terganti:
                print(f'Batal. {len(terganti)} file yang sempat diganti sudah dikembalikan seperti semula.')
            raise
        old = []
        lf = backup / 'backup_asindo.json'
        if lf.exists():
            old = json.loads(lf.read_text(encoding='utf-8'))
        known = {x['path'] for x in old}
        old += [x for x in log if x['path'] not in known]
        lf.write_text(json.dumps(old, indent=1), encoding='utf-8')
    print(f'Selesai. Backup file asli: {backup}')


def cmd_kembalikan(game, backup):
    game, backup = Path(game), Path(backup)
    lf = backup / 'backup_asindo.json'
    if not lf.is_file():
        die('backup_asindo.json tidak ada di folder backup')
    for x in json.loads(lf.read_text(encoding='utf-8')):
        rel = check_rel(x['path'])
        t = safe_join(game, rel)
        if x['existed']:
            b = safe_join(backup, rel)
            guard_not_same(b, t)
            copy_file(b, t)
            print(f'dikembalikan: {rel}')
        elif t.exists():
            t.unlink()
            print(f'dihapus (file tambahan mod): {rel}')
    print('Selesai.')


def main():
    a = sys.argv[1:]
    bk = None
    if '--backup' in a:
        i = a.index('--backup')
        bk = a[i + 1]
        del a[i:i + 2]
    try:
        if len(a) == 4 and a[0] == 'buat':
            cmd_buat(a[1], a[2], a[3])
        elif len(a) == 3 and a[0] == 'pasang':
            cmd_pasang(a[1], a[2], bk)
        elif len(a) == 3 and a[0] == 'kembalikan':
            cmd_kembalikan(a[1], a[2])
        else:
            die(__doc__)
    except Bahaya as e:
        die(str(e))


if __name__ == '__main__':
    run(main)
