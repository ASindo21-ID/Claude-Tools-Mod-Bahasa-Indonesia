# -*- coding: utf-8 -*-
"""Bantuan baca/tulis file Unity (UnityPy). Dipakai skrip unity_*.py dan tekstur.py."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, guard_not_same  # noqa: E402
import data_unity3d as D3  # noqa: E402


_VERSI = re.compile(rb'(20\d\d|[3-6])\.\d+\.\d+[abfp]\d+')


def versi_game(path):
    """Cari versi Unity game dari file di folder *_Data terdekat (untuk bundle yang versinya dibuang).

    Bundle hasil build dengan opsi "strip Unity version" berisi versi "0.0.0"; UnityPy lalu
    menolak membacanya ("No valid Unity version found"). Versinya diambil dari
    globalgamemanagers / data.unity3d / *.assets milik game yang sama.
    """
    p = os.path.abspath(os.fspath(path))
    d = p if os.path.isdir(p) else os.path.dirname(p)
    for _ in range(8):
        if d.endswith('_Data') or os.path.exists(os.path.join(d, 'globalgamemanagers')) \
                or os.path.exists(os.path.join(d, 'data.unity3d')):
            for nama in ('globalgamemanagers', 'data.unity3d', 'resources.assets', 'level0',
                         'sharedassets0.assets', 'globalgamemanagers.assets'):
                f = os.path.join(d, nama)
                if os.path.isfile(f):
                    with open(f, 'rb') as fh:
                        m = _VERSI.search(fh.read(4096))
                    if m:
                        return m.group(0).decode('ascii')
        atas = os.path.dirname(d)
        if atas == d:
            break
        d = atas
    return None


def load(path, versi=None):
    """Muat file Unity. Bila versinya dibuang dari bundle, pakai versi game (otomatis atau `versi`)."""
    import UnityPy
    import UnityPy.config
    v = versi or versi_game(path)
    if v:
        UnityPy.config.FALLBACK_UNITY_VERSION = v
    if os.path.basename(path).lower() == 'data.unity3d' and os.path.isfile(path):
        env = D3.muat(path)                                               # gambar dan model dibaca saat diperlukan saja
        if env:
            return env
    return UnityPy.load(os.fspath(path))


def is_bundle(env):
    return hasattr(env.file, 'version_engine')


def save(env, src_path, out_path):
    """Simpan env ke out_path (tidak boleh sama dengan file sumber). Bundle disimpan ulang dengan LZ4; data.unity3d ditulis
    dengan data_unity3d.simpan()."""
    guard_not_same(src_path, out_path)
    packer = 'lz4'
    if is_bundle(env) and ('globalgamemanagers' in env.file.files or os.path.basename(src_path).lower() == 'data.unity3d'):
        if os.path.exists(out_path):                                      # satu file ini menampung hasil semua langkah
            print(f'[CEK] {out_path} sudah ada dan ditimpa. Kalau itu hasil langkah lain, pakai file itu sebagai sumbernya.')
        n = D3.simpan(env, src_path, out_path)
        if n is not None:
            return n
        packer = (int(env.file.dataflags) & 0x200 | 0x43, 3)               # susunan tidak dikenal: ditulis ulang semuanya (LZ4HC)
    if is_bundle(env):
        lama = dict(env.file.files)
        for nm, f in lama.items():                                        # Unity 6: jangan biarkan UnityPy menggeser objeknya
            if hasattr(f, 'externals') and D3.rata16(f):
                env.file.files[nm] = D3.pembaca(D3.susun_sf(f), f.flags) or f
        data = env.file.save(packer=packer)
        env.file.files.update(lama)
    else:
        data = D3.rata16(env.file) and D3.susun_sf(env.file) or env.file.save()
    atomic_write(out_path, data)
    return len(data)


def bagian(env, path):
    """{nama: SerializedFile} isi satu file Unity.

    File lepas = satu bagian, memakai nama filenya. Bundle dan data.unity3d bisa berisi banyak bagian (level0,
    resources.assets, ...), dan path_id hanya unik di dalam satu bagian. `path` = file sumbernya; untuk memuat ulang
    hasil, berikan juga path sumber supaya namanya sama.
    """
    out, antre = {}, [('', env.file)] if hasattr(env, 'file') else list(env.files.items())       # tanpa .file: satu folder
    while antre:
        nm, f = antre.pop()
        if hasattr(f, 'objects') and hasattr(f, 'externals'):
            out[nm] = f
        elif hasattr(f, 'files'):
            antre += list(f.files.items())
    return {os.path.basename(os.fspath(path)): next(iter(out.values()))} if len(out) == 1 else dict(sorted(out.items()))


def sidik(env, path):
    """{(bagian, path_id): sidik} semua objek, ditambah {(nama, None): sidik} untuk isi mentah seperti .resS di dalam bundle."""
    out = {}
    for nm, sf in bagian(env, path).items():
        for pid, o in sf.objects.items():
            out[nm, pid] = D3.sidik(o.get_raw_data())
    for nm, f in (env.file.files.items() if is_bundle(env) else ()):
        if not hasattr(f, 'externals') and not hasattr(f, 'files'):
            out[nm, None] = D3.sidik(D3.isi_mentah(f))
    return out


def periksa_hasil(hasil, src_path, sebelum, berubah):
    """Bandingkan hasil (path, atau env yang baru dimuat dari disk) dengan sidik() sebelum diubah.
    berubah = {(bagian, path_id): byte yang diharapkan}. Kembalikan daftar yang tidak sesuai (kosong = semua objek lain identik)."""
    harap = dict(sebelum)
    harap.update({k: D3.sidik(b) for k, b in berubah.items()})
    kini = sidik(hasil if hasattr(hasil, 'file') else load(hasil), src_path)
    return sorted((k for k in set(harap) | set(kini) if harap.get(k) != kini.get(k)), key=str)


def bundle_name(env):
    """Nama internal AssetBundle (dipakai katalog Addressables sebagai m_BundleName)."""
    for o in env.objects:
        if o.type.name == 'AssetBundle':
            try:
                n = o.read_typetree().get('m_Name', '')
            except Exception:
                n = getattr(o.read(), 'm_Name', '')
            return n[:-7] if n.endswith('.bundle') else n
    return None


def name_of(obj):
    try:
        return obj.peek_name() or ''
    except Exception:
        try:
            return getattr(obj.read(), 'm_Name', '') or ''
        except Exception:
            return ''
