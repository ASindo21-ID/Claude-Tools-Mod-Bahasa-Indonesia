# -*- coding: utf-8 -*-
"""Teks game Marmalade SDK: tabel bahasa .mofloloca (+ TagText.id) dan teks hardcode di layout .mogui.

Pemakaian:
  python3 -I marmalade_teks.py loca-dump  TagText.id en.mofloloca kerja/en.json
  python3 -I marmalade_teks.py loca-build en.mofloloca kerja/en.json kerja/ganti/en.mofloloca
  python3 -I marmalade_teks.py loca-panjang kerja/en.json FOLDER_BERISI_LOCA_RESMI
  python3 -I marmalade_teks.py mogui-scan  FOLDER_GUI TagText.id kerja/mogui.json
  python3 -I marmalade_teks.py mogui-apply FOLDER_GUI kerja/mogui.json kerja/ganti/GUI

Tabel bahasa (.mofloloca): UTF-8, satu entri per baris, pemisah CR (\\r). Baris ke-N berpasangan
dengan ID ke-N di TagText.id (pemisah CRLF). Ganti baris di dalam entri bisa berupa LF sungguhan
ATAU tulisan dua karakter backslash+n; keduanya harus dipertahankan persis seperti aslinya.
  loca-dump  -> JSON [{"i","id","asli","teks"}]; isi kolom "teks".
  loca-build -> menolak bila jumlah entri beda, ada \\r, atau placeholder ([var=..], [x], {0}, %s,
                jumlah \\n) tidak sama dengan aslinya.

  loca-panjang -> daftar entri yang LEBIH PANJANG dari teks asli dan dari SEMUA terjemahan resmi
                (de/fr/es/...). Kalau tidak melebihi terjemahan resmi terpanjang, teks itu muat di kotaknya
                sebaik bahasa resmi. Ringkas yang selisihnya besar (terutama tombol dan judul kartu).

Layout (.mogui): properti "Text = ...;" di dalam <View>. Statusnya:
  hardcode  : tidak punya TextID -> yang tampil adalah Text itu sendiri (atau diisi kode game).
  id-hilang : punya TextID tapi ID-nya TIDAK ada di TagText.id -> game jatuh ke Text.
  tabel     : TextID ada di tabel -> Text hanya contoh; TIDAK perlu diubah.
  mogui-scan  -> JSON baris {"file","n","nama","status","id","asli","baru"}; isi "baru" hanya untuk
                 yang memang tampil ke pemain (lewati angka, nama contoh, teks debug).
  mogui-apply -> menulis HANYA file yang berubah ke folder keluaran (struktur sama).
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (Bahaya, atomic_write, check_rel, die, out_dir, read_json, run, safe_join,  # noqa: E402
                    write_json)

RE_PH = re.compile(r'\[[^\[\]\n]{1,40}\]|\{[^{}\n]{0,20}\}|%[sdiuf]|<[^<>\n]{1,40}>')
RE_TEXT = re.compile(r'(?m)^([ \t]*Text[ \t]*=[ \t]?)([^\r\n]*?)(;?[ \t]*)(\r?)$')
RE_TAG = re.compile(r'(<[^>]+>)')


def placeholder(s):
    # LF sungguhan dan tulisan dua karakter "\\n" dihitung terpisah: tabel yang sama bisa memakai keduanya
    return sorted(RE_PH.findall(s)) + ['<LF>'] * s.count('\n') + ['\\n'] * s.count('\\n')


def baca_id(path):
    return Path(path).read_bytes().decode('utf-8-sig').replace('\r\n', '\n').replace('\r', '\n').split('\n')


def baca_loca(path):
    raw = Path(path).read_bytes()
    bom = raw[:3] == b'\xef\xbb\xbf'
    return raw[3 if bom else 0:].decode('utf-8').split('\r'), bom


def cmd_loca_dump(a):
    ids, (rows, _bom) = baca_id(a[0]), baca_loca(a[1])
    if len(ids) != len(rows):
        print(f'[PERINGATAN] jumlah ID ({len(ids)}) != jumlah baris ({len(rows)}); ID dipasang sejauh ada.')
    out = [{'i': i, 'id': ids[i] if i < len(ids) else '', 'asli': t, 'teks': t} for i, t in enumerate(rows)]
    write_json(a[2], out)
    isi = sum(1 for t in rows if t.strip() and t.strip() != 'EMPTY TEXT')
    print(f'{len(rows)} entri ({isi} berisi teks) -> {a[2]}')


def cmd_loca_build(a):
    asli, bom = baca_loca(a[0])
    data = read_json(a[1])
    if os.path.abspath(a[0]) == os.path.abspath(a[2]):
        raise Bahaya('keluaran tidak boleh menimpa file asli')
    if len(data) != len(asli):
        raise Bahaya(f'jumlah entri beda: asli {len(asli)}, terjemahan {len(data)}')
    out, salah, sama = [], [], 0
    for i, (row, src) in enumerate(zip(data, asli)):
        if row.get('i', i) != i:
            raise Bahaya(f'urutan berubah di entri {i} (kolom "i" = {row.get("i")})')
        if row.get('asli', src) != src:
            raise Bahaya(f'entri {i}: kolom "asli" tidak cocok dengan file sumber (salah file?)')
        t = row['teks']
        if '\r' in t:
            salah.append(f'{i}: mengandung \\r')
        if placeholder(t) != placeholder(src):
            salah.append(f'{i} [{row.get("id", "")}]: placeholder/baris beda  {placeholder(src)} -> {placeholder(t)}')
        if (src[:1] == ' ') != (t[:1] == ' ') or (src[-1:] == ' ') != (t[-1:] == ' '):
            if src.strip() and src.strip() != 'EMPTY TEXT':
                print(f'  [cek] {i}: spasi di awal/akhir berbeda dari asli ({src!r} -> {t!r})')
        sama += t == src
        out.append(t)
    if salah:
        raise Bahaya('terjemahan ditolak:\n  ' + '\n  '.join(salah))
    blob = ('\ufeff' if bom else '').encode('utf-8') + '\r'.join(out).encode('utf-8')
    atomic_write(a[2], blob)
    cek, _ = baca_loca(a[2])
    if cek != out:
        raise Bahaya('verifikasi baca-ulang gagal')
    print(f'OK: {len(out)} entri ditulis ({len(out) - sama} berubah, {sama} sama dengan asli) -> {a[2]}')


def cmd_loca_panjang(a):
    data = read_json(a[0])
    lain = {}
    for p in sorted(Path(a[1]).glob('*.mofloloca')):
        rows, _ = baca_loca(p)
        # hanya bahasa berhuruf Latin yang bisa dibandingkan panjangnya
        if len(rows) == len(data) and sum(ord(c) > 0x24F for c in ''.join(rows)) < len(''.join(rows)) * 0.05:
            lain[p.stem] = rows
    if not lain:
        raise Bahaya('tidak ada tabel resmi berhuruf Latin dengan jumlah entri yang sama')
    lebih = []
    for i, r in enumerate(data):
        batas = max([len(r['asli'])] + [len(v[i]) for v in lain.values()])
        if r['teks'] != r['asli'] and len(r['teks']) > batas:
            lebih.append((len(r['teks']) - batas, i, batas, r['teks']))
    print(f'Pembanding: asli + {", ".join(sorted(lain))}. {len(lebih)} entri lebih panjang dari semuanya:')
    for sel, i, batas, t in sorted(lebih, reverse=True):
        print(f'  +{sel:<3} #{i:<4} (batas {batas}, sekarang {len(t)})  {t[:90]!r}')


def pindai_mogui(teks):
    """Daftar (n, nama_view, id, asli) untuk tiap properti Text. n = urutan kemunculan di file."""
    hasil = []
    n = 0
    bagian = RE_TAG.split(teks)
    for k, b in enumerate(bagian):
        if RE_TAG.fullmatch(b) or k == 0:
            continue
        # b = isi langsung setelah sebuah tag (properti milik view tsb. sampai tag berikutnya)
        props = dict(re.findall(r'(?m)^[ \t]*(\w+)[ \t]*=[ \t]?([^\r\n]*?);?[ \t]*\r?$', b))
        for m in RE_TEXT.finditer(b):
            hasil.append((n, props.get('Name', ''), props.get('TextID', props.get('TextId', '')), m.group(2)))
            n += 1
    return hasil


def cmd_mogui_scan(a):
    root = Path(a[0])
    ids = set(baca_id(a[1]))
    rows = []
    for p in sorted(root.rglob('*.mogui')):
        t = p.read_bytes().decode('utf-8-sig')
        if len(RE_TEXT.findall(t)) != len(pindai_mogui(t)):
            raise Bahaya(f'{p}: jumlah properti Text tidak konsisten (format belum dikenal)')
        for n, nama, tid, asli in pindai_mogui(t):
            st = 'hardcode' if not tid else ('tabel' if tid in ids else 'id-hilang')
            rows.append({'file': p.relative_to(root).as_posix(), 'n': n, 'nama': nama, 'status': st,
                         'id': tid, 'asli': asli, 'baru': ''})
    write_json(a[2], rows)
    from collections import Counter
    c = Counter(r['status'] for r in rows)
    print(f'{len(rows)} properti Text di {len({r["file"] for r in rows})} file: {dict(c)} -> {a[2]}')
    print('Isi "baru" untuk status hardcode / id-hilang yang tampil ke pemain. Status "tabel" biarkan kosong.')


def cmd_mogui_apply(a):
    root, out = Path(a[0]), out_dir(a[2], not_inside=[a[0]])
    rows = [r for r in read_json(a[1]) if r.get('baru')]
    per = {}
    for r in rows:
        if any(ch in r['baru'] for ch in ';\r\n'):
            raise Bahaya(f'{r["file"]} #{r["n"]}: teks baru tidak boleh berisi ";" atau ganti baris')
        if placeholder(r['baru']) != placeholder(r['asli']):
            raise Bahaya(f'{r["file"]} #{r["n"]}: placeholder beda {r["asli"]!r} -> {r["baru"]!r}')
        per.setdefault(check_rel(r['file']), {})[r['n']] = r
    total = 0
    for rel, peta in sorted(per.items()):
        src = safe_join(root, rel)
        raw = src.read_bytes()
        bom = raw[:3] == b'\xef\xbb\xbf'
        t = raw[3 if bom else 0:].decode('utf-8')
        hit = [0]
        n = [-1]

        def ganti(m):
            n[0] += 1
            r = peta.get(n[0])
            if r is None:
                return m.group(0)
            if m.group(2) != r['asli']:
                raise Bahaya(f'{rel} #{n[0]}: teks asli tidak cocok ({m.group(2)!r} vs {r["asli"]!r})')
            hit[0] += 1
            return m.group(1) + r['baru'] + m.group(3) + m.group(4)
        baru = RE_TEXT.sub(ganti, t)
        if hit[0] != len(peta):
            raise Bahaya(f'{rel}: {len(peta) - hit[0]} entri tidak ditemukan')
        # verifikasi: selain nilai Text yang diganti, file harus identik
        a_scan, b_scan = pindai_mogui(t), pindai_mogui(baru)
        if len(a_scan) != len(b_scan) or RE_TEXT.sub('', t) != RE_TEXT.sub('', baru):
            raise Bahaya(f'{rel}: struktur berubah setelah penggantian')
        atomic_write(safe_join(out, rel), (b'\xef\xbb\xbf' if bom else b'') + baru.encode('utf-8'))
        total += hit[0]
    print(f'OK: {total} teks diganti di {len(per)} file -> {out}')


def main():
    a = sys.argv[1:]
    tabel = {'loca-dump': (cmd_loca_dump, 3), 'loca-build': (cmd_loca_build, 3),
             'loca-panjang': (cmd_loca_panjang, 2),
             'mogui-scan': (cmd_mogui_scan, 3), 'mogui-apply': (cmd_mogui_apply, 3)}
    if not a or a[0] not in tabel or len(a) - 1 != tabel[a[0]][1]:
        die(__doc__)
    tabel[a[0]][0](a[1:])


if __name__ == '__main__':
    run(main)
