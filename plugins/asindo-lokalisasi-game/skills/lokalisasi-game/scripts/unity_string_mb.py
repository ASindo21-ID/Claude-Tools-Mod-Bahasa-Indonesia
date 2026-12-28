# -*- coding: utf-8 -*-
"""Cari & ganti string di MonoBehaviour Unity (teks UI/TextMeshPro statis di scene, dll),
termasuk file tanpa type tree (build game biasa).

Perintah:
  scan  FOLDER_DATA KELUARAN.json [--min 3] [--kata]
        Pindai level*, sharedassets*.assets, resources.assets: ambil string ber-prefix panjang
        yang terlihat seperti teks. Hasil: daftar {file, path_id, offset, lama, baru}.
        Isi kolom "baru" HANYA untuk entri yang memang teks tampil; hapus/abaikan sisanya.
        --kata: ikutkan string satu kata (QUIT, OPTIONS, OK, ...). Hasilnya lebih banyak noise
        (nama trigger animasi, nama field), jadi pilih dengan teliti.
        Untuk teks antarmuka, lebih baik pakai "teks_ui.py daftar": hanya label sungguhan, tanpa noise, lengkap
        dengan jalur objeknya. scan ini tetap berguna untuk teks di komponen data (dialog, dokumen, daftar barang).
  apply FOLDER_DATA PETA.json FOLDER_KELUARAN
        Ganti string sesuai PETA (entri yang "baru"-nya diisi dan berbeda dari "lama").
        Byte di offset dicek dulu harus sama persis dengan "lama". Panjang boleh berbeda
        (padding 4 byte Unity disesuaikan). Panjang sama -> patch byte langsung (file lain tak tersentuh).
        Entri boleh diberi "overflow": true (UI Text dan TextMeshPro): teks satu baris yang lebih
        panjang dari kotaknya dibiarkan melebar, bukan terlipat ke baris kedua.

FOLDER_DATA = folder <Game>_Data. Kalau semua datanya dikemas dalam satu data.unity3d, bagian di dalamnya (level0,
resources.assets, ...) dipindai dan diganti langsung di situ. Boleh juga menunjuk satu file (data.unity3d / bundle / .assets).

Hasil ditulis ke FOLDER_KELUARAN dengan nama file yang sama. File asli tidak diubah.
"""
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, check_rel, die, out_dir, read_json, run, write_json  # noqa: E402
import unity_ui_util as Q  # noqa: E402
import unity_util as U  # noqa: E402

# Huruf Latin, Kiril, dan Thai minimal dua berurutan (membuang noise). Aksara Jepang/Mandarin/Korea cukup satu,
# karena label seperti "否" atau "1月" memang satu aksara.
LETTERS = re.compile(r'[A-Za-z\u00C0-\u024F\u0400-\u04FF\u0E01-\u0E5B]{2,}|[\u3040-\u30FF\u3400-\u9FFF\uAC00-\uD7AF]')


def files_of(data_dir):
    d = Path(data_dir)
    if d.is_file():
        return [d]
    fs = sorted(list(d.glob('level*')) + list(d.glob('sharedassets*.assets')) + list(d.glob('resources.assets')))
    fs = [f for f in fs if f.suffix not in ('.resS', '.resource') and f.is_file()]
    if not fs and (d / 'data.unity3d').is_file():                # semua data dikemas dalam satu file
        return [d / 'data.unity3d']
    if not fs:
        die(f'{d}: tidak ada level*, sharedassets*.assets, resources.assets, atau data.unity3d di sini. '
            'Arahkan ke folder <Game>_Data.')
    return fs


def strings_in(raw, minlen, kata=False):
    """Cari string ber-prefix panjang di data mentah MonoBehaviour.

    kata=True ikut mengambil string satu kata (QUIT, OPTIONS, ...) yang biasanya dibuang karena
    mirip nama field/trigger. Dipakai untuk menu yang labelnya satu kata.
    """
    i, n, out = 0, len(raw), []
    while i + 4 <= n:
        L = struct.unpack_from('<i', raw, i)[0]
        if minlen <= L <= 20000 and i + 4 + L <= n:
            b = raw[i + 4:i + 4 + L]
            try:
                t = b.decode('utf-8')
            except UnicodeDecodeError:
                t = None
            # karakter kontrol nyasar di AKHIR teks (mis. "CONTINUE\x03") tetap diterima
            inti = t.rstrip(''.join(map(chr, range(1, 32)))) if t else t
            if inti and len(inti) <= 3 and any(raw[i + 4 + L:(i + 4 + L + 3) & ~3]):
                inti = None          # string sangat pendek: byte perataannya harus nol, kalau tidak berarti kebetulan
            if t and inti and LETTERS.search(t) and all(c.isprintable() or c in '\n\r\t' for c in inti) \
                    and (kata or ' ' in t or '\n' in t or not re.fullmatch(r'[A-Za-z0-9_./\\:-]+', t)):
                out.append((i, t))
                # String Unity dirata ke 4 byte. Tanpa perataan ini, semua string SETELAH string
                # yang panjangnya bukan kelipatan 4 terlewat (mis. m_Text pada UI Text, yang
                # letaknya setelah nama tipe event "UnityEngine.UI.MaskableGraphic+...").
                i = (i + 4 + L + 3) & ~3
                continue
        i += 4
    return out


def cmd_scan(data_dir, out, minlen, kata=False):
    res, terbaca = [], 0
    for f in files_of(data_dir):
        try:
            env = U.load(f)
        except Exception as e:
            print(f'[LEWAT] {f.name}: {e}')
            continue
        S = U.bagian(env, f)
        if not S:
            print(f'[LEWAT] {f.name}: bukan file data Unity')
            continue
        terbaca += 1
        for nm, sf in S.items():
            if nm.startswith('globalgamemanagers'):            # pengaturan mesin, bukan teks game (di file lepas juga tidak dipindai)
                continue
            for o in sf.objects.values():
                if o.type.name != 'MonoBehaviour':
                    continue
                for off, t in strings_in(bytes(o.get_raw_data()), minlen, kata):
                    res.append({'file': nm, 'path_id': o.path_id, 'offset': off, 'lama': t, 'baru': ''})
    if not terbaca:
        die(f'{data_dir}: tidak ada file yang bisa dibaca')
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


def _tmp_wrap_pos(raw, off):
    """Cadangan (cara v1.3.0) untuk susunan yang belum dikenal unity_ui_util: cari m_enableWordWrapping setelah m_text.

    Susunan yang dicek: m_fontSize == m_fontSizeBase (float), m_fontWeight (kelipatan 100),
    m_enableAutoSizing (0/1), ... lalu 60 byte setelah m_fontSize: m_enableWordWrapping (0/1),
    m_wordWrappingRatios (0..1), m_overflowMode (0..7). Kalau tidak cocok persis -> None.
    """
    n = struct.unpack_from('<i', raw, off)[0]
    end = off + 4 + n
    end += (-end) % 4
    for i in range(end, min(len(raw) - 72, end + 400), 4):
        a, b = struct.unpack_from('<ff', raw, i)
        w, auto = struct.unpack_from('<ii', raw, i + 8)
        if not (a == b and 1 <= a <= 500 and w in range(100, 1000, 100) and auto in (0, 1)):
            continue
        wrap = struct.unpack_from('<i', raw, i + 60)[0]
        ratio = struct.unpack_from('<f', raw, i + 64)[0]
        mode = struct.unpack_from('<i', raw, i + 68)[0]
        if wrap in (0, 1) and 0 <= ratio <= 1 and 0 <= mode <= 7:
            return i + 60
        return None
    return None


def _teks_ui_turunan(raw, off):
    """Cara v1.3.0 untuk kelas turunan UI Text, yang punya kolom sendiri setelah m_Text (m_Text bukan string terakhir)."""
    if off < 44 or b'MaskableGraphic+CullStateChangedEvent' not in raw[:off]:
        return False
    ho, vo = struct.unpack_from('<ii', raw, off - 12)
    ls = struct.unpack_from('<f', raw, off - 4)[0]
    fs = struct.unpack_from('<i', raw, off - 44)[0]
    return ho in (0, 1) and vo in (0, 1) and 0.1 <= ls <= 10 and 1 <= fs <= 500


def set_overflow(raw, off):
    """Teks satu baris yang lebih panjang dari kotaknya dibiarkan melebar (bukan terlipat/terpotong).

    - UI Text: m_HorizontalOverflow (int tepat 12 byte sebelum m_Text) diubah dari Wrap(0) ke Overflow(1).
    - TextMeshPro: m_enableWordWrapping dimatikan. Kalau mode potongnya Ellipsis/Masking/Truncate, diganti Overflow.
      Letaknya beda per versi (TMP 1.x, 2.0, 2.1 ke atas) dan dicari oleh unity_ui_util.
    Susunan dicek dulu (nilai-nilainya harus wajar); kalau tidak cocok, dibatalkan.
    """
    r = Q.cari_teks_ui(raw)
    if (r and r[0] == off) or _teks_ui_turunan(raw, off):
        return raw[:off - 12] + struct.pack('<i', 1) + raw[off - 8:]
    k = Q.cari_ukuran_tmp(raw)
    pos = k[2] if k and k[0] > off else None
    if pos is None and b'MaskableGraphic+CullStateChangedEvent' in raw[:off]:
        pos = _tmp_wrap_pos(raw, off)
    if pos is None:
        die(f'overflow: susunan teks di offset {off} tidak dikenali (bukan UI Text maupun TextMeshPro yang dikenal)')
    mode = struct.unpack_from('<i', raw, pos + 8)[0]
    return raw[:pos] + struct.pack('<i', 0) + raw[pos + 4:pos + 8] + struct.pack('<i', 0 if mode in (1, 2, 3) else mode) + raw[pos + 12:]


def ganti(raw, e):
    """Terapkan satu entri PETA ke data mentah objeknya."""
    raw = replace_one(raw, e['offset'], e['lama'], e['baru'])
    return set_overflow(raw, e['offset']) if e.get('overflow') else raw


def sama_panjang(e):
    return len(e['baru'].encode()) == len(e['lama'].encode()) and not e.get('overflow')


def _cocok(o, e):
    """True kalau di objek o, tepat di offset-nya, memang ada string "lama"."""
    b = e['lama'].encode()
    b = struct.pack('<i', len(b)) + b
    return bytes(o.get_raw_data())[e['offset']:e['offset'] + len(b)] == b


def apply_wadah(src, dst, by):
    """Ganti string di dalam data.unity3d / bundle. by = {nama bagian: [entri]}. Kembalikan {(bagian, path_id): byte baru}."""
    env = U.load(src)
    S = U.bagian(env, src)
    sebelum, per = U.sidik(env, src), {}
    for fname, es in by.items():
        nama = next((n for n in (fname, Path(fname).name) if n in S), None)
        if not nama and Path(fname).name != src.name:
            die(f'{fname}: tidak ada di {src.name} (isinya: {", ".join(S)[:200]})')
        for e in es:                       # PETA boleh menyebut nama bundle-nya; bagiannya dicari dari path_id dan teksnya
            calon = [n for n in ([nama] if nama else S) if e['path_id'] in S[n].objects and _cocok(S[n].objects[e['path_id']], e)]
            if len(calon) != 1:
                die(f'{fname}: path_id {e["path_id"]} offset {e["offset"]} ' + (
                    f'ada di beberapa bagian ({", ".join(calon)}); isi "file" dengan nama bagiannya' if calon else
                    f'tidak berisi "lama" ({e["lama"][:40]!r}); peta basi/salah file'))
            per.setdefault((calon[0], e['path_id']), []).append(e)
    for (nm, pid), lst in per.items():
        o = S[nm].objects[pid]
        raw = bytes(o.get_raw_data())
        for e in sorted(lst, key=lambda e: -e['offset']):      # dari belakang agar offset tetap
            if sama_panjang(e):                                # panjang sama: byte di sekitarnya tidak disentuh
                p = e['offset'] + 4
                raw = raw[:p] + e['baru'].encode() + raw[p + len(e['lama'].encode()):]
            else:
                raw = ganti(raw, e)
        o.set_raw_data(raw)
        per[nm, pid] = raw
    U.save(env, src, dst)
    del env, S
    periksa(dst, src, sebelum, per)
    return per


def periksa(dst, src, sebelum, berubah):
    salah = U.periksa_hasil(dst, src, sebelum, berubah)
    if salah:
        os.unlink(dst)
        die(f'{Path(src).name}: verifikasi gagal pada {salah[:5]}, tidak ada file yang ditulis')


def sumber(d, fname):
    """(file yang memuat bagian itu, True kalau bagiannya ada di dalam data.unity3d/bundle)"""
    p = d if d.is_file() else d / fname
    if not p.is_file():
        p = d / 'data.unity3d'
        if not p.is_file():
            die(f'{fname}: tidak ada di {d}')
    with open(p, 'rb') as f:
        wadah = f.read(5) == b'Unity'
    if not wadah and p.name != Path(fname).name:
        die(f'{fname}: PETA ini bukan untuk {p.name}')
    return p, wadah


def cmd_apply(data_dir, peta, outd):
    d = Path(data_dir)
    od = out_dir(outd, not_inside=[d if d.is_dir() else None])
    items = [e for e in read_json(peta) if e.get('baru') and (e['baru'] != e['lama'] or e.get('overflow'))]
    by, dalam = {}, {}
    for e in items:
        by.setdefault(check_rel(e['file']), []).append(e)
    for fname, es in by.items():
        src, wadah = sumber(d, fname)
        dst = od / (src.relative_to(d) if d.is_dir() else src.name)
        if wadah:                                              # ditulis sekaligus di bawah: satu file, banyak bagian
            dalam.setdefault((src, dst), {})[fname] = es
            continue
        env = U.load(src)
        objs = {o.path_id: o for o in env.objects}
        if all(sama_panjang(e) for e in es):
            # panjang sama: patch byte langsung, sisa file identik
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
            sebelum, per, baru = U.sidik(env, src), {}, {}
            for e in es:
                per.setdefault(e['path_id'], []).append(e)
            for pid, lst in per.items():
                raw = bytes(objs[pid].get_raw_data())
                for e in sorted(lst, key=lambda e: -e['offset']):  # dari belakang agar offset tetap
                    raw = ganti(raw, e)
                objs[pid].set_raw_data(raw)
                baru[src.name, pid] = raw
            U.save(env, src, dst)
            del env, objs
            periksa(dst, src, sebelum, baru)
        print(f'{fname}: {len(es)} string diganti -> {dst}')
    for (src, dst), isi in dalam.items():
        apply_wadah(src, dst, isi)
        for fname, es in isi.items():
            print(f'{fname}: {len(es)} string diganti')
        print(f'-> {dst} (VERIFIKASI OK, objek lain identik)')


def main():
    a = [x for x in sys.argv[1:]]
    minlen = 2 if '--kata' in a else 3          # --kata: ikutkan juga OK, No, ON
    if '--min' in a:
        k = a.index('--min')
        minlen = int(a[k + 1])
        del a[k:k + 2]
    kata = '--kata' in a
    if kata:
        a.remove('--kata')
    if len(a) == 3 and a[0] == 'scan':
        cmd_scan(a[1], a[2], minlen, kata)
    elif len(a) == 4 and a[0] == 'apply':
        cmd_apply(a[1], a[2], a[3])
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
