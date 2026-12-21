# -*- coding: utf-8 -*-
"""Bantuan baca/tulis file Unity (UnityPy). Dipakai skrip unity_*.py dan tekstur.py."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, guard_not_same  # noqa: E402


def load(path):
    import UnityPy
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
