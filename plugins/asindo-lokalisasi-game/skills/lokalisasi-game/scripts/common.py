# -*- coding: utf-8 -*-
"""Fungsi bantu bersama untuk semua skrip ASindo.

Prinsip keamanan yang dijaga di sini:
- Skrip TIDAK PERNAH mengubah file game asli. Semua hasil ditulis ke folder keluaran terpisah.
- Path relatif dari data luar (arsip, patch, peta) dicek: tidak boleh absolut, tidak boleh "..",
  tidak boleh keluar dari folder tujuan.
- Tidak ada akses jaringan, tidak ada eval/exec, tidak ada pickle, tidak ada shell.
"""
import hashlib
import os
import sys
import tempfile
from pathlib import Path, PurePosixPath, PureWindowsPath


class Bahaya(Exception):
    """Dilempar saat input berpotensi berbahaya (path traversal, menimpa file asli, dll)."""


def die(msg, code=2):
    print(f"[GAGAL] {msg}", file=sys.stderr)
    sys.exit(code)


def real(p):
    return Path(os.path.realpath(os.fspath(p)))


def is_inside(child, parent):
    c, p = real(child), real(parent)
    return c == p or p in c.parents


def check_rel(rel):
    """Validasi path relatif dari sumber tak tepercaya. Kembalikan bentuk POSIX yang bersih."""
    if not isinstance(rel, str) or not rel or '\x00' in rel:
        raise Bahaya(f"path tidak sah: {rel!r}")
    if any(ord(ch) < 32 for ch in rel):
        raise Bahaya(f"path mengandung karakter kontrol: {rel!r}")
    norm = rel.replace('\\', '/')
    if norm.startswith('/') or PureWindowsPath(rel).drive or PureWindowsPath(rel).is_absolute():
        raise Bahaya(f"path absolut ditolak: {rel!r}")
    parts = PurePosixPath(norm).parts
    if any(part in ('..', '') for part in parts):
        raise Bahaya(f"path dengan '..' ditolak: {rel!r}")
    return str(PurePosixPath(*parts))


def safe_join(root, rel):
    """Gabungkan root + rel dan pastikan hasilnya tetap di dalam root (juga setelah symlink)."""
    rel = check_rel(rel)
    out = Path(root, *PurePosixPath(rel).parts)
    if not is_inside(out, root):
        raise Bahaya(f"path keluar dari folder tujuan: {rel!r}")
    return out


def out_dir(path, *, not_inside=()):
    """Siapkan folder keluaran. Tolak kalau folder itu berada di dalam folder game/sumber."""
    p = Path(path)
    for g in not_inside:
        if g and (is_inside(p, g) or is_inside(g, p)):
            raise Bahaya(f"folder keluaran {p} tidak boleh berada di/berisi folder sumber {g}")
    p.mkdir(parents=True, exist_ok=True)
    return p


def guard_not_same(src, dst):
    if Path(dst).exists() and os.path.samefile(src, dst):
        raise Bahaya(f"keluaran {dst} sama dengan file sumber; file asli tidak boleh ditimpa")


def sha256_file(path, bufsize=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(bufsize), b''):
            h.update(chunk)
    return h.hexdigest()


def atomic_write(path, data):
    """Tulis ke file sementara di folder yang sama lalu ganti nama (tidak meninggalkan file setengah jadi)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.tmp_', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def copy_file(src, dst, bufsize=1 << 22):
    """Salin file (tanpa mengikuti tujuan yang sama dengan sumber)."""
    guard_not_same(src, dst)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.tmp_', dir=Path(dst).parent)
    try:
        with open(src, 'rb') as fi, os.fdopen(fd, 'wb') as fo:
            for chunk in iter(lambda: fi.read(bufsize), b''):
                fo.write(chunk)
        os.chmod(tmp, 0o644)
        os.replace(tmp, dst)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_json(path):
    import json
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def write_json(path, obj):
    import json
    atomic_write(path, json.dumps(obj, ensure_ascii=False, indent=1).encode('utf-8'))


def run(main):
    """Jalankan main() dengan pesan galat yang ramah (tanpa traceback panjang untuk kasus umum)."""
    try:
        main()
    except Bahaya as e:
        die(str(e))
    except FileNotFoundError as e:
        die(f'file/folder tidak ditemukan: {e.filename or e}')
    except KeyboardInterrupt:
        die('dibatalkan', 130)
