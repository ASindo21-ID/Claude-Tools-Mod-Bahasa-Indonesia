# -*- coding: utf-8 -*-
"""Bantuan baca/tulis file Unity (UnityPy). Dipakai skrip unity_*.py dan tekstur.py."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, guard_not_same  # noqa: E402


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
    return UnityPy.load(os.fspath(path))


def is_bundle(env):
    return type(env.file).__name__ == 'BundleFile'


def save(env, src_path, out_path):
    """Simpan env ke out_path (tidak boleh sama dengan file sumber). Bundle disimpan ulang dengan LZ4."""
    guard_not_same(src_path, out_path)
    data = env.file.save(packer='lz4') if is_bundle(env) else env.file.save()
    atomic_write(out_path, data)
    return len(data)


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
