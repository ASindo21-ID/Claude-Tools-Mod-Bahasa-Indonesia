# -*- coding: utf-8 -*-
"""Tabel teks paket "Unity Localization" (com.unity.localization) di bundle Addressables.

Perintah:
  dump  BUNDLE_TABEL BUNDLE_SHARED KELUARAN.json
        Ambil semua string dari bundle tabel satu bahasa (mis. ...string-tables-english(en)_assets_all.bundle)
        beserta nama kuncinya dari bundle shared (localization-assets-shared_assets_all.bundle).
  build BUNDLE_TABEL TERJEMAHAN.json BUNDLE_KELUARAN
        Tulis teks dari JSON (format sama dengan hasil dump, kolom "teks") ke salinan bundle.
        Jumlah & id entri harus cocok; tag <...> dan {0} dicek supaya tidak hilang
        (beda = dibatalkan, kecuali ditambah --paksa).
  crc   CATALOG.json BUNDLE_KELUARAN... --out CATALOG_KELUARAN.json
        Nolkan m_Crc bundle yang diubah di katalog Addressables (panjang file tetap sama).
        Tanpa ini, game menolak bundle yang sudah dimodifikasi.

Bundle asli TIDAK diubah. Hasil ditulis ke file keluaran yang Anda tentukan.
"""
import base64
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, die, guard_not_same, read_json, run, write_json  # noqa: E402
import unity_util as U  # noqa: E402

TAG = re.compile(r'<[^>]+>|\{[^}]*\}')


def shared_keys(path):
    env = U.load(path)
    keys = {}
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            t = o.read_typetree()
        except Exception:
            continue
        if 'm_Entries' in t and 'm_TableCollectionName' in t:
            keys[t['m_TableCollectionName']] = {e['m_Id']: e['m_Key'] for e in t['m_Entries']}
    return keys


def tables(env):
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            t = o.read_typetree()
        except Exception as e:
            die(f'tidak bisa membaca typetree (bundle tanpa type tree?): {e}')
        if 'm_TableData' in t and 'm_LocaleId' in t:
            yield o, t


def cmd_dump(bundle, shared, out):
    keys = shared_keys(shared)
    env = U.load(bundle)
    res = {}
    for o, t in tables(env):
        coll = t['m_Name'].rsplit('_', 1)[0]
        km = keys.get(coll, {})
        res[t['m_Name']] = [{'id': e['m_Id'], 'key': km.get(e['m_Id'], ''), 'asli': e['m_Localized'], 'teks': e['m_Localized']}
                            for e in t['m_TableData']]
    write_json(out, res)
    n = sum(len(v) for v in res.values())
    print(f'{len(res)} tabel, {n} string -> {out}')
    print('Isi kolom "teks" dengan terjemahan. Kolom "asli" untuk referensi saja.')


def check_entry(tab, e_old, e_new):
    a, b = e_old['m_Localized'], e_new['teks']
    if not isinstance(b, str):
        die(f'{tab} id {e_old["m_Id"]}: teks bukan string')
    if sorted(TAG.findall(a)) != sorted(TAG.findall(b)):
        print(f'[CEK] {tab} id {e_old["m_Id"]}: tag/placeholder berbeda\n   asli: {a[:120]!r}\n   baru: {b[:120]!r}')
        return 1
    return 0


def cmd_build(bundle, tr_json, out, force=False):
    guard_not_same(bundle, out)
    tr = read_json(tr_json)
    env = U.load(bundle)
    n = warn = 0
    for o, t in tables(env):
        name = t['m_Name']
        if name not in tr:
            print(f'[LEWAT] tabel {name} tidak ada di JSON')
            continue
        new = {e['id']: e for e in tr[name]}
        if set(new) != {e['m_Id'] for e in t['m_TableData']}:
            die(f'tabel {name}: id entri di JSON tidak cocok dengan bundle')
        for e in t['m_TableData']:
            warn += check_entry(name, e, new[e['m_Id']])
            e['m_Localized'] = new[e['m_Id']]['teks']
            n += 1
        o.save_typetree(t)
    if warn and not force:
        die(f'{warn} entri dengan tag/placeholder berbeda. Perbaiki dulu (atau tambah --paksa bila memang disengaja). Tidak ada file yang ditulis.')
    size = U.save(env, bundle, out)
    print(f'{n} string ditulis, {warn} peringatan tag -> {out} ({size} byte)')
    print(f'Nama bundle internal: {U.bundle_name(env)} (dipakai perintah crc)')


def cmd_crc(catalog, bundles, out):
    guard_not_same(catalog, out)
    names = []
    for b in bundles:
        n = U.bundle_name(U.load(b))
        if not n:
            die(f'nama AssetBundle tidak ditemukan di {b}')
        names.append(n)
    raw = open(catalog, 'r', encoding='utf-8').read()
    cat = json.loads(raw)
    if 'm_ExtraDataString' not in cat:
        die('format katalog tidak dikenali (catalog.bin / Addressables 2.x belum didukung)')
    ex = bytearray(base64.b64decode(cat['m_ExtraDataString']))
    for n in names:
        key = ('"m_BundleName":"%s"' % n).encode('utf-16le')
        j = bytes(ex).find(key)
        if j < 0:
            die(f'bundle {n} tidak ada di katalog')
        pat = '"m_Crc":'.encode('utf-16le')
        i = bytes(ex).rfind(pat, 0, j)
        if i < 0 or j - i > 1000:
            die(f'm_Crc untuk {n} tidak ditemukan')
        k = e = i + len(pat)
        while ex[e] in b'0123456789' and ex[e + 1] == 0:
            e += 2
        old = ex[k:e].decode('utf-16le')
        if not old.isdigit():
            die(f'nilai m_Crc tidak terbaca untuk {n}')
        ex[k:e] = ('0' + ' ' * (len(old) - 1)).encode('utf-16le')
        print(f'{n}: m_Crc {old} -> 0')
    new_b64 = base64.b64encode(bytes(ex)).decode()
    if raw.count(cat['m_ExtraDataString']) != 1:
        die('m_ExtraDataString tidak bisa diganti dengan aman (format teks katalog tidak terduga)')
    out_raw = raw.replace(cat['m_ExtraDataString'], new_b64)
    if len(out_raw) != len(raw) or json.loads(out_raw)['m_ExtraDataString'] != new_b64:
        die('hasil katalog tidak konsisten, dibatalkan')
    atomic_write(out, out_raw.encode('utf-8'))
    print(f'katalog -> {out}')


def main():
    a = sys.argv[1:]
    force = '--paksa' in a
    a = [x for x in a if x != '--paksa']
    if len(a) == 4 and a[0] == 'dump':
        cmd_dump(*a[1:])
    elif len(a) == 4 and a[0] == 'build':
        cmd_build(*a[1:], force=force)
    elif len(a) >= 5 and a[0] == 'crc' and a[-2] == '--out':
        cmd_crc(a[1], a[2:-2], a[-1])
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
