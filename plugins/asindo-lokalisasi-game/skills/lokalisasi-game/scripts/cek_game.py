# -*- coding: utf-8 -*-
"""Kenali engine dan letak teks sebuah game (hanya MEMBACA, tidak mengubah apa pun).

Pemakaian:
  python3 -I cek_game.py FOLDER_GAME
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import die, run  # noqa: E402
import unity_util  # noqa: E402


def human(n):
    for u in ('B', 'KB', 'MB', 'GB'):
        if n < 1024:
            return f'{n:.0f} {u}'
        n /= 1024
    return f'{n:.1f} TB'


def unreal_info(paks, tocs, files):
    """Ringkasan game Unreal: IoStore/pak, enkripsi, tanda tangan, versi, metode kompresi."""
    out = ['Unreal Engine -> baca references/unreal.md. Alat: unreal_pak.py, unreal_iostore.py, '
           'unreal_locres.py, unreal_tekstur.py']
    try:
        import unreal_util as UU
    except Exception as e:  # pragma: no cover
        return out + [f'  (unreal_util gagal dimuat: {e})']
    if tocs:
        out.append('  IoStore (UE5): aset .uasset ada di .utoc/.ucas; .pak berisi .locres/font/film/.ini')
    # buka tiap .utoc sekali saja
    toc_rows = []          # (path, toc_or_None, pesan)
    any_signed = False
    gsigned = False
    for p in sorted(tocs)[:8]:
        try:
            t = UU.Toc(str(p))
            toc_rows.append((p, t))
            if t.signed:
                any_signed = True
                if p.name.lower() == 'global.utoc':
                    gsigned = True
        except Exception as e:
            toc_rows.append((p, e))
    sigs = [p for p in files if p.suffix.lower() == '.sig']
    if sigs or any_signed:
        detail = []
        if sigs:
            detail.append(f'{len(sigs)} file .sig')
        if any_signed:
            detail.append('ada .utoc signed' + (' termasuk global.utoc' if gsigned else ''))
        out.append(f'  [PERHATIAN] penandatanganan terdeteksi ({", ".join(detail)}). '
                   'File yang diubah bisa ditolak game.')
        out.append('    Jalankan:  python3 -I scripts/unreal_sig.py cek "<folder game>"  untuk pohon keputusan '
                   '(apakah signing ditegakkan, dan apa yang bisa / tidak bisa dilakukan tanpa kunci developer).')
    for p in sorted(paks)[:8]:
        try:
            k = UU.Pak(str(p))
            loc = sum(1 for n in k.files if n.endswith('.locres'))
            out.append(f'  {p.name}: pak v{k.ver}, {len(k.files)} file, {loc} .locres, '
                       f'kompresi {[m for m in (k.methods or []) if m]}')
            k.close()
        except Exception as e:
            out.append(f'  {p.name}: {e}')
    for p, t in toc_rows:
        if p.name.lower() == 'global.utoc' and not (isinstance(t, UU.Toc) and t.signed):
            continue
        if isinstance(t, UU.Toc):
            out.append(f'  {p.name}: utoc v{t.ver}, {len(t.files)} file, partisi {t.pcount}, '
                       f'kompresi {[m for m in t.methods if m]}, signed={t.signed}')
        else:
            out.append(f'  {p.name}: {t}')
    return out


def marmalade_info(dzs, files):
    """Ringkasan game Marmalade SDK: isi arsip .dz, tabel bahasa, layout, dan kunci checksum loader."""
    out = ['Marmalade SDK (s3e) -> baca references/marmalade.md. Alat: marmalade_dz.py, marmalade_teks.py, '
           'marmalade_grup.py']
    try:
        import marmalade_dz as MD
    except Exception as e:  # pragma: no cover
        return out + [f'  (marmalade_dz gagal dimuat: {e})']
    for p in sorted(dzs)[:4]:
        try:
            dz = MD.Dz(p)
        except Exception as e:
            out.append(f'  {p.name}: {e}')
            continue
        nama = [f[0] for f in dz.files]
        loca = sorted(n for n in nama if n.lower().endswith('.mofloloca'))
        flag = sorted({MD.flag_str(c[3]) for c in dz.chunks})
        out.append(f'  {p.name}: {len(nama)} file, kompresi {flag}')
        if loca:
            out.append(f'  Tabel bahasa (.mofloloca): {", ".join(loca)}')
            if not any(n.lower().startswith('id.') for n in loca):
                out.append('    Belum ada bahasa Indonesia -> ganti isi en.mofloloca (slot Inggris).')
        n_gui = sum(1 for n in nama if n.lower().endswith('.mogui'))
        n_grp = sum(1 for n in nama if n.lower().endswith('.group.bin'))
        if n_gui:
            out.append(f'  Layout .mogui: {n_gui} file (cek teks hardcode: marmalade_teks.py mogui-scan)')
        if n_grp:
            out.append(f'  Resource .group.bin: {n_grp} file (tekstur/sprite/font: marmalade_grup.py list)')
    kunci = False
    for p in files:
        if p.suffix.lower() == '.exe' and p.stat().st_size < 64 * 2**20:
            try:
                if b'does not match stored checksum' in p.read_bytes():
                    kunci = True
            except OSError:
                pass
    if kunci:
        out.append('  [PERHATIAN] Loader (.exe) mengunci binary game (.s86) dengan checksum. Teks hardcode di .s86 '
                   'TIDAK boleh/bisa diubah (jangan menambal loader). Kerjakan lewat .dz saja.')
    return out


def stingray_ada(files):
    """True kalau ada indeks bundles.nxa, atau paket Stingray (nama 16 digit heksa, magic 0xF0000011)."""
    n = 0
    for p in files:
        if p.name.lower() == 'bundles.nxa':
            return True
        if len(p.name) == 16 and all(c in '0123456789abcdef' for c in p.name) and n < 20:
            n += 1
            try:
                with open(p, 'rb') as f:
                    if f.read(4) == b'\x11\x00\x00\xf0':
                        return True
            except OSError:
                pass
    return False


ANTI_CHEAT = (('Easy Anti-Cheat', ('easyanticheat',)), ('BattlEye', ('battleye', 'beservice')),
              ('nProtect GameGuard', ('gameguard',)), ('XIGNCODE3', ('xigncode',)))


def anti_cheat(files, root):
    """Nama anti-cheat yang terlihat dari nama file/folder."""
    ada = set()
    for p in files:
        t = str(p.relative_to(root)).lower()
        for nama, kata in ANTI_CHEAT:
            if any(k in t for k in kata):
                ada.add(nama)
    return sorted(ada)


def pak_unreal(p):
    """True kalau .pak punya magic footer Unreal (0x5A6F12E1). File .pak Chromium/CEF tidak punya."""
    try:
        with open(p, 'rb') as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - 512))
            return b'\xe1\x12\x6f\x5a' in f.read()
    except OSError:
        return False


def i2_ada(d):
    """Cari nama objek I2Languages di file aset utama (tanpa memuat UnityPy)."""
    for nama in ('resources.assets', 'sharedassets0.assets', 'data.unity3d'):
        f = d / nama
        try:
            if f.is_file() and f.stat().st_size < (1 << 30) and b'I2Languages' in f.read_bytes():
                return True
        except OSError:
            pass
    return False


def main():
    if len(sys.argv) != 2:
        die(__doc__)
    root = Path(sys.argv[1])
    if not root.is_dir():
        die(f'bukan folder: {root}')
    files = [p for p in root.rglob('*') if p.is_file() and not p.is_symlink()]
    names = {p.name.lower() for p in files}
    found = []

    data_dirs = [d for d in root.rglob('*_Data') if d.is_dir() and ((d / 'globalgamemanagers').exists() or (d / 'data.unity3d').exists())]
    for d in data_dirs:
        kind = 'Unity'
        if (d / 'Managed' / 'Assembly-CSharp.dll').exists():
            kind += ' (Mono: teks hardcode bisa di-patch di Managed/Assembly-CSharp.dll)'
        elif any(p.name == 'GameAssembly.dll' for p in d.parent.iterdir()):
            kind += ' (IL2CPP: teks hardcode ada di global-metadata.dat, lebih sulit)'
        ver = ''
        try:
            import UnityPy
            gg = d / 'globalgamemanagers'
            if gg.exists():
                ver = UnityPy.load(str(gg)).file.unity_version
        except Exception:
            pass
        satu = d / 'data.unity3d'
        dikemas = satu.is_file() and not (d / 'globalgamemanagers').exists()
        if dikemas:
            ver = unity_util.versi_game(d) or ''
        found.append(f'{kind} {ver} -> folder data: {d}')
        if dikemas:
            found.append(f'  Semua data dikemas dalam satu data.unity3d ({human(satu.stat().st_size)}). teks_ui.py, unity_string_mb.py, dan '
                         'tekstur.py cukup diberi folder datanya;')
            found.append('  unity_teks.py (TextAsset) dan unity_i2.py (tabel I2) diberi file data.unity3d itu; "unity_i2.py cari" diberi '
                         'foldernya. Lihat bagian B4 di references/unity.md.')
        aa = d / 'StreamingAssets' / 'aa'
        if (aa / 'catalog.json').exists() or (aa / 'catalog.bin').exists():
            found.append('  Addressables ditemukan (StreamingAssets/aa). Bundle yang diubah perlu CRC di katalog dinolkan.')
            loc = sorted(p.name for p in aa.rglob('localization-string-tables-*'))
            if loc:
                found.append('  Unity Localization: ' + ', '.join(loc[:12]) + (' ...' if len(loc) > 12 else ''))
        if (d / 'resources.assets').exists():
            found.append('  Cek TextAsset & MonoBehaviour (I2 Languages, tabel JSON/CSV) di resources.assets / sharedassets*.assets')
        found.append('  Label antarmuka di scene/prefab: teks_ui.py daftar (lalu teks_ui.py cek setelah diterjemahkan)')
        if i2_ada(d):
            found.append('  I2 Localization ditemukan (objek "I2Languages"). Tanpa typetree -> unity_i2.py cari/dump/build.')
        ba = d / 'Resources' / 'browser_assets'
        if ba.is_file():
            try:
                with open(ba, 'rb') as fh:
                    kepala = fh.read(10)
            except OSError:
                kepala = b''
            if kepala[1:] == b'zfbRes_v1':
                found.append(f'  Halaman web tertanam (ZFBrowser): Resources/browser_assets, {ba.stat().st_size // (1 << 20)} MB. '
                             f'Bongkar dengan zfb_res.py list/ekstrak; teks bisa berupa HTML atau gambar halaman.')

    semua_pak = [p for p in files if p.suffix.lower() == '.pak']
    paks = [p for p in semua_pak if pak_unreal(p)]
    cef = [p for p in semua_pak if p not in paks]
    if cef:
        found.append(f'  {len(cef)} file .pak milik Chromium/CEF (browser tertanam, mis. cef.pak, locales/*.pak): '
                     f'BUKAN Unreal, diabaikan.')
    tocs = [p for p in files if p.suffix.lower() == '.utoc']
    if paks or tocs:
        found.extend(unreal_info(paks, tocs, files))
    dzs = [p for p in files if p.suffix.lower() == '.dz']
    if dzs or 's3e.icf' in names or any(n.endswith('.s86') for n in names):
        found.extend(marmalade_info(dzs, files))
    if stingray_ada(files):
        found.append('Stingray/Bitsquid (Autodesk) -> baca references/stingray.md. Alat: stingray_teks.py, stingray_tekstur.py')
        patch = sorted(p.name for p in files if '.patch_' in p.name)
        if patch:
            found.append(f'  Sudah ada file patch (mod lain?): {", ".join(patch[:6])}. Pakai nomor berikutnya yang kosong.')
    if any(n.endswith('.pck') for n in names):
        found.append('Godot (.pck) - teks biasanya .csv/.translation/.tres di dalam .pck.')
    if 'data.win' in names:
        found.append('GameMaker (data.win) - perlu alat khusus GameMaker (mis. UndertaleModTool).')
    if any(n.endswith('.rpa') or n.endswith('.rpy') or n.endswith('.rpyc') for n in names):
        found.append("Ren'Py - teks di .rpy/.rpyc (Ren'Py punya sistem terjemahan bawaan: folder game/tl/).")
    if any(n in ('rpg_core.js', 'rmmz_core.js') for n in names):
        found.append('RPG Maker MV/MZ - teks di data/*.json (bisa langsung diedit).')
    if any(n.endswith('.rgss3a') or n.endswith('.rgss2a') or n.endswith('.rgssad') for n in names):
        found.append('RPG Maker VX/Ace/XP - teks di arsip RGSS (perlu dekripsi arsip).')
    if not found:
        found.append('Engine belum dikenali. Lihat file terbesar & file teks di bawah.')

    ac = anti_cheat(files, root)
    if ac:
        found.append(f'[PERHATIAN] Anti-cheat terdeteksi: {", ".join(ac)}. Mod bisa ditolak game atau berisiko pada akun. '
                     'Beri tahu pengguna sebelum mulai, tulis di BACA DULU, dan jangan membuat cara melewatinya.')

    print('== ENGINE ==')
    for f in found:
        print(f)
    print('\n== 20 FILE TERBESAR ==')
    for p in sorted(files, key=lambda p: -p.stat().st_size)[:20]:
        print(f'{human(p.stat().st_size):>9}  {p.relative_to(root)}')
    txt = [p for p in files if p.suffix.lower() in ('.txt', '.json', '.csv', '.xml', '.ini', '.loc', '.locres', '.po', '.tsv')]
    print(f'\n== FILE TEKS POLOS ({len(txt)}) ==')
    for p in txt[:60]:
        print(f'{human(p.stat().st_size):>9}  {p.relative_to(root)}')
    exe = [p for p in files if p.suffix.lower() in ('.exe', '.bat', '.cmd', '.ps1', '.sh', '.vbs')]
    if exe:
        print(f'\n[INGAT] Ada {len(exe)} file program/skrip. JANGAN dijalankan; game diperlakukan sebagai data saja.')


if __name__ == '__main__':
    run(main)
