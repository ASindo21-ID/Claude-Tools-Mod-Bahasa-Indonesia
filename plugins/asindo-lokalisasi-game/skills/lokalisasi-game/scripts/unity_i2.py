#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tabel bahasa I2 Localization (Unity) yang TIDAK punya typetree.

Banyak game Unity (terutama IL2CPP) menyimpan semua teksnya di satu MonoBehaviour bernama
`I2Languages` (LanguageSourceAsset). Di build pemain, objek itu tidak membawa typetree, jadi
UnityPy tidak bisa membacanya sebagai dict. Skrip ini membaca susunan binernya langsung:

    ... kepala MonoBehaviour ...
    mTerms   : u32 jumlah, lalu per term:
               Term (string), TermType (u32), [Description (string) - hanya versi lama],
               Languages (u32 n + n string), Flags (u32 n + n byte, rata 4),
               Languages_Touch (u32 n + n string)
    ... CaseInsensitiveTerms, OnMissingTranslation, mTerm_AppName ...
    mLanguages : u32 jumlah, lalu per bahasa: Name (string), Code (string), Flags (u32)
    ... sisanya (Google sheet, Assets) tidak disentuh ...

String Unity = u32 panjang + byte UTF-8 + nol sampai kelipatan 4.

Cara menulis: hanya string kolom bahasa yang diganti; SEMUA byte lain disalin apa adanya
(penyambungan rentang), jadi bagian yang tidak dipahami pun tetap utuh.

Perintah:
  cari  FOLDER_DATA
        Cari objek I2 di semua file (*.assets, level*, bundle). Tampilkan file, path_id, bahasa.
  dump  FILE out.json [--path-id N]
        Tulis {"bahasa":[...], "term":[{"term","tipe","teks":[per bahasa]}]}.
  build FILE PETA.json OUT --bahasa NAMA_ATAU_INDEKS [--path-id N] [--lewati-cek]
        PETA.json = {"Nama/Term": "teks baru", ...}. Kolom bahasa itu diganti, lalu file hasil
        dimuat ulang dan dibandingkan (bahasa lain & objek lain harus identik).
  uji   FILE [--path-id N]
        Round-trip: susun ulang tanpa perubahan, harus identik byte per byte.

FILE boleh berupa .assets, bundle, atau data.unity3d (game yang semua datanya dikemas dalam satu file). Di data.unity3d,
N boleh ditulis bersama nama bagiannya: --path-id resources.assets:123.

Status: susunan "baru" (I2 2.8.x, tanpa Description) teruji di satu game (Unity 2022.3, IL2CPP).
Susunan "lama" (dengan Description) dikenali tetapi belum teruji di game.
File asli tidak pernah ditimpa: OUT harus berbeda dari FILE.
"""
import json
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import die, atomic_write, guard_not_same  # noqa: E402
import unity_util  # noqa: E402

MAKS_TERM = 2_000_000
MAKS_BAHASA = 512


class Rusak(Exception):
    pass


def _u32(d, p):
    if p + 4 > len(d):
        raise Rusak('habis')
    return struct.unpack_from('<I', d, p)[0]


def _str(d, p):
    """Kembalikan (teks, posisi_setelah, (awal, akhir_termasuk_padding))."""
    n = _u32(d, p)
    if n > len(d) - p - 4:
        raise Rusak('string melebihi data')
    raw = d[p + 4:p + 4 + n]
    try:
        s = raw.decode('utf-8')
    except UnicodeDecodeError:
        raise Rusak('bukan UTF-8')
    q = (p + 4 + n + 3) & ~3
    if q > len(d) or any(d[p + 4 + n:q]):
        raise Rusak('padding bukan nol')
    return s, q, (p, q)


def _enc(s):
    b = s.encode('utf-8')
    return struct.pack('<I', len(b)) + b + b'\0' * (-len(b) % 4)


def _terms(d, p, lama):
    """Parse daftar term mulai p. Kembalikan (terms, posisi_setelah)."""
    n = _u32(d, p)
    if not 1 <= n <= MAKS_TERM:
        raise Rusak('jumlah term tidak wajar')
    p += 4
    out = []
    nl0 = None
    for _ in range(n):
        term, p, _sp = _str(d, p)
        if not term or len(term) > 512 or '\x00' in term:
            raise Rusak('nama term tidak wajar')
        tipe = _u32(d, p)
        if tipe > 64:
            raise Rusak('TermType tidak wajar')
        p += 4
        if lama:
            _desc, p, _sp = _str(d, p)
        nl = _u32(d, p)
        if not 1 <= nl <= MAKS_BAHASA or (nl0 is not None and nl != nl0):
            raise Rusak('jumlah bahasa tidak konsisten')
        nl0 = nl
        p += 4
        teks, rent = [], []
        for _i in range(nl):
            s, p, sp = _str(d, p)
            teks.append(s)
            rent.append(sp)
        nf = _u32(d, p)
        if nf > MAKS_BAHASA:
            raise Rusak('Flags tidak wajar')
        p = (p + 4 + nf + 3) & ~3
        nt = _u32(d, p)
        if nt > MAKS_BAHASA:
            raise Rusak('Languages_Touch tidak wajar')
        p += 4
        for _i in range(nt):
            _s, p, _sp = _str(d, p)
        out.append({'term': term, 'tipe': tipe, 'teks': teks, 'rentang': rent})
    return out, p


def _bahasa(d, p, n_harap):
    """Cari daftar mLanguages setelah daftar term (dalam 4 KiB berikutnya)."""
    for q in range(p, min(len(d) - 4, p + 4096), 4):
        try:
            if _u32(d, q) != n_harap:
                continue
            r = q + 4
            out = []
            for _ in range(n_harap):
                nama, r, _sp = _str(d, r)
                kode, r, _sp = _str(d, r)
                flags = _u32(d, r)
                r += 4
                if not nama or len(nama) > 64 or len(kode) > 16 or flags > 0xFF:
                    raise Rusak('bahasa tidak wajar')
                out.append({'nama': nama, 'kode': kode, 'flags': flags})
            return out
        except Rusak:
            continue
    return None


def parse(d):
    """Parse data mentah MonoBehaviour. Kembalikan dict atau None bila bukan I2."""
    if len(d) < 64:
        return None
    # kepala: m_GameObject(12) m_Enabled(4) m_Script(12) m_Name(string)
    try:
        nama, p0, _sp = _str(d, 28)
    except Rusak:
        return None
    for lama in (False, True):
        for p in range(p0, min(len(d) - 8, p0 + 512), 4):
            try:
                terms, akhir = _terms(d, p, lama)
            except Rusak:
                continue
            bhs = _bahasa(d, akhir, len(terms[0]['teks']))
            if bhs is None:
                continue
            return {'nama': nama, 'susunan': 'lama' if lama else 'baru', 'awal_term': p,
                    'akhir_term': akhir, 'term': terms, 'bahasa': bhs}
    return None


def susun(d, info, ganti):
    """ganti = {(indeks_term, indeks_bahasa): teks}. Sambung ulang data."""
    potong = []
    for (it, ib), teks in ganti.items():
        a, b = info['term'][it]['rentang'][ib]
        potong.append((a, b, _enc(teks)))
    potong.sort()
    out, pos = [], 0
    for a, b, baru in potong:
        if a < pos:
            raise Rusak('rentang tumpang tindih')
        out.append(d[pos:a])
        out.append(baru)
        pos = b
    out.append(d[pos:])
    return b''.join(out)


# ---------- akses file ----------

def _objek(env):
    return [o for o in env.objects if o.type.name == 'MonoBehaviour']


def _di(o):
    """' [resources.assets]' kalau filenya berisi beberapa bagian (data.unity3d, bundle scene)."""
    b = o.assets_file.parent
    banyak = hasattr(b, 'version_engine') and len([f for f in b.files.values() if hasattr(f, 'externals')]) > 1
    return f' [{o.assets_file.name}]' if banyak else ''


def _ambil(env, path_id=None):
    """Cari objek I2 di env. Kembalikan (obj, data, info). path_id = "123" atau "resources.assets:123" (data.unity3d)."""
    kandidat = []
    di, _titik, nomor = (path_id or '').rpartition(':')
    for o in _objek(env):
        if path_id is not None and (str(o.path_id) != nomor or di and o.assets_file.name != di):
            continue
        d = bytes(o.get_raw_data())
        if path_id is None and b'I2Languages' not in d[:96] and len(d) < 4096:
            continue
        info = parse(bytes(d))
        if info:
            kandidat.append((o, bytes(d), info))
    if not kandidat:
        die('tidak ada objek I2 (LanguageSource tanpa typetree) di file ini')
    if len(kandidat) > 1:
        for o, _d, info in kandidat:
            print(f"  path_id={o.path_id}{_di(o)} nama={info['nama']} term={len(info['term'])}")
        die('lebih dari satu objek I2; pilih dengan --path-id' + (
            ' BAGIAN:N, mis. --path-id resources.assets:123' if _di(kandidat[0][0]) else ''))
    return kandidat[0]


def _idx_bahasa(info, pilih):
    if pilih.isdigit():
        i = int(pilih)
        if not 0 <= i < len(info['bahasa']):
            die(f'indeks bahasa {i} di luar 0..{len(info["bahasa"]) - 1}')
        return i
    for i, b in enumerate(info['bahasa']):
        if pilih.lower() in (b['nama'].lower(), b['kode'].lower()):
            return i
    die(f'bahasa {pilih!r} tidak ada. Pilihan: ' + ', '.join(f"{i}={b['nama']}" for i, b in enumerate(info['bahasa'])))


POLA = re.compile(r'<[^<>]*>|\{[^{}]*\}|%[A-Za-z_]+%|&#\d+;|\\n|\n|\t')


def tanda(s):
    """Tag dan placeholder yang wajib sama (urutan tidak wajib sama)."""
    return sorted(POLA.findall(s))


def cmd_cari(folder):
    if not os.path.isdir(folder):
        die('folder tidak ada')
    n = 0
    for root, _dirs, files in os.walk(folder):
        for fn in sorted(files):
            if fn.endswith(('.resS', '.resource', '.manifest', '.dll', '.exe', '.dat', '.json', '.xml',
                            '.txt', '.mp4', '.webm', '.png', '.jpg', '.wav', '.ogg', '.bank', '.info')):
                continue
            path = os.path.join(root, fn)
            try:
                with open(path, 'rb') as f:
                    blob = f.read(8)
                    if b'UnityFS' not in blob:         # bundle terkompresi tidak bisa dicek sekilas, jadi tetap dimuat
                        blob += f.read()
            except OSError:
                continue
            if b'UnityFS' not in blob[:8] and b'I2Languages' not in blob and b'mTerm' not in blob:
                continue
            del blob
            try:
                env = unity_util.load(path)
            except Exception:
                continue
            for o in _objek(env):
                try:
                    d = bytes(o.get_raw_data())
                except Exception:
                    continue
                if b'I2Languages' not in d[:96]:
                    continue
                info = parse(d)
                if not info:
                    print(f'[?] {os.path.relpath(path, folder)}{_di(o)} path_id={o.path_id}: bernama I2Languages '
                          f'tetapi susunannya tidak dikenali')
                    continue
                n += 1
                print(f"{os.path.relpath(path, folder)}{_di(o)}  path_id={o.path_id}  term={len(info['term'])}  "
                      f"susunan={info['susunan']}")
                for i, b in enumerate(info['bahasa']):
                    isi = sum(1 for t in info['term'] if t['teks'][i].strip())
                    print(f"    {i}: {b['nama']} [{b['kode']}] flags={b['flags']} terisi={isi}")
    print(f'{n} objek I2 ditemukan')


def cmd_dump(path, out, path_id):
    env = unity_util.load(path)
    o, _d, info = _ambil(env, path_id)
    hasil = {'file': os.path.basename(path), 'path_id': o.path_id, 'susunan': info['susunan'],
             'bahasa': info['bahasa'],
             'term': [{'term': t['term'], 'tipe': t['tipe'], 'teks': t['teks']} for t in info['term']]}
    atomic_write(out, json.dumps(hasil, ensure_ascii=False, indent=1).encode('utf-8'))
    print(f"{len(info['term'])} term, {len(info['bahasa'])} bahasa -> {out}")


def cmd_uji(path, path_id):
    env = unity_util.load(path)
    _o, d, info = _ambil(env, path_id)
    semua = {(i, j): t['teks'][j] for i, t in enumerate(info['term']) for j in range(len(t['teks']))}
    if susun(d, info, semua) != d:
        die('round-trip TIDAK identik: susunan belum dipahami benar, jangan dipakai menulis')
    print(f"ROUND-TRIP OK: {len(semua)} string disusun ulang, {len(d)} byte identik")


def cmd_build(path, peta_path, out, pilih, path_id, lewati):
    guard_not_same(path, out)
    with open(peta_path, encoding='utf-8') as f:
        peta = json.load(f)
    if not isinstance(peta, dict):
        die('PETA harus objek JSON {term: teks}')
    env = unity_util.load(path)
    o, d, info = _ambil(env, path_id)
    ib = _idx_bahasa(info, pilih)
    idx = {}
    for i, t in enumerate(info['term']):
        idx.setdefault(t['term'], []).append(i)
    ganti, salah, tak_ada = {}, [], []
    for term, baru in peta.items():
        if not isinstance(baru, str):
            die(f'nilai untuk {term!r} bukan string')
        if term not in idx:
            tak_ada.append(term)
            continue
        for i in idx[term]:
            lama = info['term'][i]['teks'][ib]
            if lama and not baru:
                # string kosong membuat I2 jatuh ke bahasa cadangan; spasi saja boleh (disengaja)
                salah.append((term, 'terjemahan kosong'))
            elif tanda(lama) != tanda(baru):
                salah.append((term, f'tag/placeholder beda: {tanda(lama)} -> {tanda(baru)}'))
            if baru != lama:
                ganti[(i, ib)] = baru
    if tak_ada:
        print(f'[!] {len(tak_ada)} term di PETA tidak ada di tabel, contoh: {tak_ada[:5]}')
    if salah:
        for term, sebab in salah[:40]:
            print(f'  [beda] {term}: {sebab}')
        if not lewati:
            die(f'{len(salah)} entri gagal cek tag/placeholder. Perbaiki terjemahannya '
                f'(atau --lewati-cek bila memang disengaja).')
    baru_d = susun(d, info, ganti)
    # periksa hasil susun sebelum ditulis
    cek = parse(baru_d)
    if not cek or len(cek['term']) != len(info['term']):
        die('hasil susun tidak bisa diparse ulang')
    for i, (a, b) in enumerate(zip(info['term'], cek['term'])):
        for j in range(len(a['teks'])):
            harap = ganti.get((i, j), a['teks'][j])
            if b['teks'][j] != harap:
                die(f"verifikasi gagal di term {a['term']!r} bahasa {j}")
    nm = next(nm for nm, sf in unity_util.bagian(env, path).items() if sf is o.assets_file)
    sebelum = unity_util.sidik(env, path)
    o.set_raw_data(baru_d)
    unity_util.save(env, path, out)
    # muat ulang dari disk
    env2 = unity_util.load(out)
    beda = unity_util.periksa_hasil(env2, path, sebelum, {(nm, o.path_id): baru_d})
    if beda:
        die(f'{len(beda)} objek tidak sesuai setelah disimpan (contoh {beda[:5]})')
    info2 = parse(bytes(unity_util.bagian(env2, path)[nm].objects[o.path_id].get_raw_data()))
    if not info2:
        die('objek I2 hasil tidak terbaca setelah dimuat ulang')
    n_lain = 0
    for i, (a, b) in enumerate(zip(info['term'], info2['term'])):
        for j in range(len(a['teks'])):
            if j == ib:
                if b['teks'][j] != ganti.get((i, j), a['teks'][j]):
                    die(f"kolom target salah di term {a['term']!r}")
            else:
                n_lain += 1
                if b['teks'][j] != a['teks'][j]:
                    die(f"bahasa lain berubah di term {a['term']!r} kolom {j}")
    if info2['bahasa'] != info['bahasa']:
        die('daftar bahasa berubah')
    terisi = sum(1 for t in info['term'] if t['teks'][ib].strip())
    print(f"bahasa target: {ib} = {info['bahasa'][ib]['nama']} [{info['bahasa'][ib]['kode']}]")
    print(f"diganti {len(ganti)} dari {terisi} string terisi ({len(info['term'])} term)")
    print(f"objek I2: {len(d)} -> {len(baru_d)} byte; {len([k for k in sebelum if k[1] is not None]) - 1} objek lain identik; "
          f"{n_lain} string bahasa lain identik")
    print(f'VERIFIKASI OK -> {out}')


def main(a):
    def opsi(nama, default=None):
        if nama in a:
            i = a.index(nama)
            v = a[i + 1]
            del a[i:i + 2]
            return v
        return default
    pid = opsi('--path-id')
    if pid is not None and not re.fullmatch(r'(.+:)?-?\d+', pid):
        die(f'--path-id {pid!r}: isi angka, atau BAGIAN:angka')
    bahasa = opsi('--bahasa')
    lewati = '--lewati-cek' in a
    if lewati:
        a.remove('--lewati-cek')
    if len(a) == 2 and a[0] == 'cari':
        cmd_cari(a[1])
    elif len(a) == 3 and a[0] == 'dump':
        cmd_dump(a[1], a[2], pid)
    elif len(a) == 2 and a[0] == 'uji':
        cmd_uji(a[1], pid)
    elif len(a) == 4 and a[0] == 'build' and bahasa is not None:
        cmd_build(a[1], a[2], a[3], bahasa, pid, lewati)
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == '__main__':
    main(sys.argv[1:])
