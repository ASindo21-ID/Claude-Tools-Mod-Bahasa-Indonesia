# -*- coding: utf-8 -*-
"""IoStore Unreal Engine 5 (.utoc + .ucas): daftar, ambil, cari teks, dan patch.

Perintah:
  list  FILE.utoc [--cari kata1,kata2]
        Daftar paket/chunk: indeks, jenis, ukuran, path.
  ambil FILE.utoc FOLDER_KELUARAN [--cari kata1,kata2]
        Simpan isi chunk (mis. .uasset paket Zen) ke folder keluaran, dengan path aslinya.
  cari  FILE.utoc "teks yang terlihat di game" [--cari kata1,kata2]
        Cari teks (ASCII & UTF-16) di semua chunk untuk menemukan paket mana yang menyimpan teks itu.
  patch FILE.utoc FOLDER_GANTI FOLDER_KELUARAN
        FOLDER_GANTI berisi file pengganti dengan path relatif yang SAMA dengan hasil "list"
        (mis. FOLDER_GANTI/MyGame/Content/Text/DT_Text.uasset).
        Hasil: .utoc baru + .ucas baru di FOLDER_KELUARAN. Data pengganti ditambahkan di akhir .ucas
        sebagai blok tanpa kompresi; offset, tabel blok, dan hash chunk diperbarui. Data lain tidak berubah.
        Hasil diverifikasi otomatis (semua chunk pengganti dibaca ulang, chunk lain dicek identik).
        Tambahkan --signed-eksperimen untuk mengedit container yang ditandatangani (signed); lihat di bawah.

File game asli tidak diubah. Container TERENKRIPSI ditolak (butuh AES key; tidak didukung).

Container DITANDATANGANI (signed): secara default ditolak. Dua tanda tangan RSA di dalam .utoc
(TocSignature, BlockSignature) ditandatangani PRIVATE KEY developer dan tidak bisa dibuat ulang;
skill ini tidak menambal exe, tidak mengganti public key, dan tidak mencari key. Pada game yang
BENAR-BENAR menegakkan signing, hasil editan apa pun akan ditolak -- itu memang tidak bisa dilewati.
Jalankan dulu  unreal_sig.py cek <folder game>  untuk tahu kondisinya. Kalau yakin game TIDAK
menegakkan signing, flag --signed-eksperimen mengizinkan edit in-place: tabel hash SHA1 per-blok di
.utoc dihitung ulang supaya cocok dengan .ucas hasil, sedangkan dua tanda tangan RSA dipertahankan
apa adanya. Hanya termuat di game non-enforced; WAJIB diuji di game. Belum teruji pada game signed.
Kompresi Oodle butuh paket opsional pyooz (requirements-unreal.txt).
"""
import hashlib
import os
import random
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Bahaya, atomic_write, check_rel, copy_file, die, out_dir, run, safe_join  # noqa: E402
import unreal_util as UU  # noqa: E402


def open_toc(path):
    try:
        return UU.Toc(path)
    except UU.UnrealError as e:
        die(str(e))


def cmd_list(utoc, kata):
    t = open_toc(utoc)
    print(f'utoc v{t.ver}, {len(t.ol)} chunk, {len(t.files)} berpath, partisi {t.pcount}, '
          f'kompresi {[m for m in t.methods if m]}, signed={t.signed}')
    n = 0
    for path, i in sorted(t.files.items()):
        if UU.match(path, kata):
            print(f'{i:>7}  {UU.CHUNK_TYPES.get(t.chunk_type(i), t.chunk_type(i)):<14} {t.ol[i][1]:>11}  {path}')
            n += 1
    print(f'-- {n} file')


def cmd_ambil(utoc, folder, kata):
    t = open_toc(utoc)
    od = out_dir(folder, not_inside=[Path(utoc).parent])
    n = 0
    for path, i in sorted(t.files.items()):
        if not UU.match(path, kata):
            continue
        dst = safe_join(od, path)
        atomic_write(dst, t.read(i))
        n += 1
    t.close()
    print(f'{n} file -> {od}')


def cmd_cari(utoc, teks, kata):
    t = open_toc(utoc)
    pats = [teks.encode('utf-8'), teks.encode('utf-16-le')]
    hit = 0
    items = [(p, i) for p, i in sorted(t.files.items()) if UU.match(p, kata)]
    for k, (path, i) in enumerate(items):
        if k and k % 500 == 0:
            print(f'  ... {k}/{len(items)}', file=sys.stderr)
        d = t.read(i)
        for enc, pat in zip(('utf8', 'utf16'), pats):
            pos = d.find(pat)
            if pos >= 0:
                print(f'{path}  [{enc} @ {pos}]')
                hit += 1
    t.close()
    print(f'-- {hit} temuan')


def cmd_patch(utoc, folder_ganti, folder_out, signed_ok=False):
    t = open_toc(utoc)
    if t.signed and not signed_ok:
        die('container ini ditandatangani (signed). Pada game yang MENEGAKKAN signing, hasil editan '
            'akan ditolak dan itu TIDAK bisa dilewati tanpa private key developer (skill ini tidak '
            'menambal exe / mengganti key). Jalankan dulu:  python3 -I unreal_sig.py cek <folder game>. '
            'Kalau yakin game TIDAK menegakkan signing, ulangi dengan flag  --signed-eksperimen.')
    if t.signed and t.sig is None:
        die('flag signed terpasang tapi blok tanda tangan tidak terbaca. Dibatalkan.')
    if not t.files:
        die('container ini tidak punya indeks direktori (nama file). Tidak bisa dipatch per path.')
    if t.meta_size not in (24, 33):
        die(f'format meta chunk ({t.meta_size} byte) tidak dikenal. Dibatalkan.')
    src_dir = Path(utoc).parent
    od = out_dir(folder_out, not_inside=[src_dir, folder_ganti])
    ganti = {}
    root = Path(folder_ganti)
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise Bahaya(f'symlink ditolak: {p}')
        if not p.is_file():
            continue
        rel = check_rel(p.relative_to(root).as_posix())
        if rel not in t.files:
            mirip = [f for f in t.files if f.endswith('/' + p.name)][:5]
            die(f'{rel} tidak ada di container.' + (f' Mungkin maksudnya: {mirip}' if mirip else ''))
        ganti[t.files[rel]] = (rel, p.read_bytes())
    if not ganti:
        die('FOLDER_GANTI kosong')

    hk = t.hash_kind()
    if hk is None:
        print('[CATATAN] cara hash chunk tidak dikenali (atau paket blake3 belum terpasang); '
              'hash lama dibiarkan. Biasanya game tidak memeriksanya.')
    hflag = 20 if t.meta_size == 24 else 32  # posisi byte flag di meta
    hlen = 20 if t.meta_size == 24 else 32

    ec, cbc, seeds, nph, cmc, cml, dis = t.counts
    last = t.pcount - 1 if t.pcount > 1 else 0
    src_ucas = t.ucas_path(last)
    dst_ucas = od / os.path.basename(src_ucas)
    dst_utoc = od / os.path.basename(utoc)
    copy_file(src_ucas, dst_ucas)
    blocks = list(t.blocks)
    ol = list(t.ol)
    metas = bytearray(t.b[t.dir_end:])
    base = last * t.psize if t.pcount > 1 else 0
    newsha = []  # SHA1 tiap blok BARU (untuk tabel tanda tangan per-blok bila signed)
    with open(dst_ucas, 'r+b') as f:
        f.seek(0, 2)
        for idx, (rel, data) in sorted(ganti.items()):
            m = t.meta(idx)
            if m[hflag] & 2:
                die(f'{rel}: chunk memory-mapped belum didukung')
            pos = f.tell()
            pad = (-pos) % 16
            f.write(b'\0' * pad)
            pos += pad
            ol[idx] = (len(blocks) * t.bsize, len(data))
            for o in range(0, max(len(data), 1), t.bsize):
                piece = data[o:o + t.bsize]
                if pos % 16:
                    f.write(b'\0' * ((-pos) % 16))
                    pos += (-pos) % 16
                blocks.append((base + pos, len(piece), len(piece), 0))
                newsha.append(hashlib.sha1(piece).digest())
                f.write(piece)
                pos += len(piece)
            mo = t.meta_size * idx
            if hk:
                metas[mo:mo + hlen] = hk[1](data).ljust(hlen, b'\0')
            metas[mo + hflag] = m[hflag] & ~1  # bukan lagi "compressed"
            print(f'  ganti {rel}  ({t.ol[idx][1]} -> {len(data)} byte)')
        end = f.tell()
        f.write(b'\0' * ((-end) % 16))  # pembaca UE membaca Align(ukuran_blok, 16)
        if t.pcount > 1 and f.tell() > t.psize:
            die('partisi terakhir .ucas akan melebihi batas ukuran partisi. Dibatalkan.')
    if len(blocks) * t.bsize >= 1 << 40 or len(blocks) >= 1 << 32:
        die('container terlalu besar untuk ditambah')

    b = t.b
    o = bytearray(b[:t.hs])
    struct.pack_into('<I', o, 28, len(blocks))
    o += b''.join(t.ids)
    for off, ln in ol:
        o += off.to_bytes(5, 'big') + ln.to_bytes(5, 'big')
    p = t.hs + 22 * ec
    o += b[p:t.blocks_off]  # seed perfect hash + chunk tanpa perfect hash
    for co, cs, us, mth in blocks:
        o += co.to_bytes(5, 'little') + cs.to_bytes(3, 'little') + us.to_bytes(3, 'little') + bytes([mth])
    if t.signed:
        s = t.sig
        o += b[t.blocks_off + 12 * cbc:s['off']]              # nama metode kompresi
        new_tbl = b[s['chunk_sigs']:s['chunk_sigs'] + 20 * cbc] + b''.join(newsha)
        if len(new_tbl) != 20 * len(blocks):
            die('jumlah hash per-blok tidak cocok saat menyusun ulang tanda tangan')
        o += struct.pack('<i', s['hashsize'])
        o += b[s['toc_sig']:s['toc_sig'] + s['hashsize']]     # TocSignature RSA (dipertahankan apa adanya)
        o += b[s['block_sig']:s['block_sig'] + s['hashsize']]  # BlockSignature RSA (dipertahankan apa adanya)
        o += new_tbl                                           # ChunkBlockSignatures (SHA1 per-blok, dihitung ulang)
        o += b[t.dir_off:t.dir_end]                            # indeks direktori
    else:
        o += b[t.blocks_off + 12 * cbc:t.dir_end]  # nama metode + indeks direktori
    o += metas
    atomic_write(dst_utoc, bytes(o))

    # ---- verifikasi
    t2 = UU.Toc(str(dst_utoc))
    if t2.pcount > 1:
        # partisi lain dibaca dari folder asli
        t2.ucas_path = lambda part, _a=t, _o=str(dst_ucas), _l=last: _o if part == _l else _a.ucas_path(part)
    assert t2.files == t.files and t2.ids == t.ids, 'indeks berubah'
    for idx, (rel, data) in ganti.items():
        if t2.read(idx) != data:
            die(f'VERIFIKASI GAGAL: {rel} tidak terbaca ulang dengan benar')
        if hk and t2.meta(idx)[:20] != hk[1](data)[:20]:
            die(f'VERIFIKASI GAGAL: hash {rel}')
    blk_old = set()
    for i, (off, ln) in enumerate(t.ol):
        if i in ganti or not ln:
            continue
        if t2.ol[i] != (off, ln):
            die('VERIFIKASI GAGAL: offset chunk lain berubah')
        blk_old.update(range(off // t.bsize, (off + ln - 1) // t.bsize + 1))
    if any(t2.blocks[k] != t.blocks[k] for k in blk_old):
        die('VERIFIKASI GAGAL: blok chunk lain berubah')
    lain = [i for i in range(len(t.ol)) if i not in ganti and t.ol[i][1]]
    random.seed(1)
    for i in random.sample(lain, min(40, len(lain))):
        if t2.read(i) != t.read(i):
            die('VERIFIKASI GAGAL: isi chunk lain berbeda')
    t.close()
    t2.close()
    print(f'VERIFIKASI OK: {len(ganti)} chunk diganti, chunk lain tidak berubah (40 sampel dibaca ulang identik).')
    print(f'Hasil: {dst_utoc}\n       {dst_ucas}')
    print('Pemain menimpa KEDUA file ini sekaligus. Ukuran .ucas besar karena berisi seluruh data container.')
    if t.signed:
        print('\n[SIGNED - EKSPERIMEN] Tabel hash SHA1 per-blok sudah dihitung ulang, tetapi dua tanda')
        print('tangan RSA (TocSignature, BlockSignature) DIPERTAHANKAN dari aslinya karena butuh private')
        print('key developer. Ini hanya termuat pada game yang TIDAK menegakkan signing. WAJIB diuji di')
        print('game; kalau ditolak, berarti signing ditegakkan dan memang tidak bisa dilewati.')
        sib = os.path.splitext(dst_ucas)[0] + '.sig'
        if os.path.exists(sib) or os.path.exists(os.path.splitext(src_ucas)[0] + '.sig'):
            print('Ada .sig di samping .ucas: samakan tabelnya dengan  unreal_sig.py tabel  bila perlu.')


def main():
    argv = sys.argv[1:]
    signed_ok = '--signed-eksperimen' in argv
    argv = [x for x in argv if x != '--signed-eksperimen']
    a, kata = UU.parse_cari(argv)
    try:
        if len(a) == 2 and a[0] == 'list':
            cmd_list(a[1], kata)
        elif len(a) == 3 and a[0] == 'ambil':
            cmd_ambil(a[1], a[2], kata)
        elif len(a) == 3 and a[0] == 'cari':
            cmd_cari(a[1], a[2], kata)
        elif len(a) == 4 and a[0] == 'patch':
            cmd_patch(a[1], a[2], a[3], signed_ok=signed_ok)
        else:
            die(__doc__)
    except UU.UnrealError as e:
        die(str(e))


if __name__ == '__main__':
    run(main)
