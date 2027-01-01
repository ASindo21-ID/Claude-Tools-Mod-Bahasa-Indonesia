# -*- coding: utf-8 -*-
"""Teks game Stingray/Bitsquid (teksnya teruji di game: Helldivers 2): daftar bahasa, dump, bangun patch, verifikasi.

Pemakaian:
  python3 -I stingray_teks.py info  DATA
      Semua bahasa di game: hash, jumlah bank, jumlah string, contoh teks. Juga semua kamus XAML (lihat bawah).
  python3 -I stingray_teks.py cari  DATA "kata" [--bahasa 0xHASH]
      Cari teks (tanpa peduli besar/kecil huruf). Berguna untuk menemukan ID label nama bahasa.
  python3 -I stingray_teks.py dump  DATA KERJA.json --bahasa 0xHASH [--lewati ID_BANK,ID_BANK] [--kamus KODE|ID,...]
      Tulis semua teks unik bahasa itu. Isi kolom "id" dengan terjemahan.
  python3 -I stingray_teks.py build DATA KERJA.json FOLDER_KELUARAN [--label ID=TEKS]
                              [--label-juga 0xHASH,0xHASH] [--nomor N] [--kamus KODE|ID,...]
      Buat <paket>.patch_N (default 0) berisi bank yang berubah saja. File game tidak disentuh.
  python3 -I stingray_teks.py cek   DATA FILE.patch_N
      Baca ulang patch lalu bandingkan dengan aslinya: jumlah string, tag, cap waktu, karakter baru.

DATA = folder game atau folder "data" di dalamnya.

Kamus XAML: game dengan antarmuka NoesisGUI menyimpan sebagian label (misalnya judul panel) di kamus kedua yang terpisah dari
bank teks. Kalau terlewat, label itu tetap bahasa Inggris walaupun teks yang sama sudah diterjemahkan di bank. Lihat daftarnya
dengan info, lalu sertakan yang bahasanya diganti dengan --kamus (misalnya --kamus us).

Aturan di KERJA.json:
- Tag <...>, #NAMA, {..}, %s, dan jumlah baris baru harus sama dengan aslinya.
- Cap waktu subtitle seperti {0.00->3.15} ditampilkan sebagai tanda pipa putus (U+00A6). Jumlah tandanya
  harus sama; letaknya boleh digeser. Waktu aslinya dipasang kembali saat build.
- Teks yang di game juga muncul dalam versi HURUF BESAR semua cukup diterjemahkan sekali
  (versi kapitalnya dibuat otomatis).
- "id" kosong = dibiarkan asli.
"""
import collections
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stingray_util as SU  # noqa: E402
from common import Bahaya, atomic_write, die, is_inside, out_dir, read_json, run, write_json  # noqa: E402

PIPA = '\u00a6'
WAKTU = re.compile(r'\{\d[\d.]*->[\d.]+\}')
TAG = re.compile(r'<[^>]*>|#[A-Z_0-9]+|%[sd]|' + PIPA + r'|\$\([^)]*\)|\{[^}]*\}|\[/?style[^\]]*\]')


def kunci(s):
    return WAKTU.sub(PIPA, s).replace('\r', '')


def kapital(s):
    x = TAG.sub('', s)
    return bool(re.search('[A-Za-z]{2}', x)) and x.upper() == x


def jadikan_kapital(s):
    out, p = [], 0
    for m in TAG.finditer(s):
        out += [s[p:m.start()].upper(), m.group()]
        p = m.end()
    return ''.join(out) + s[p:].upper()


def periksa(asli, t):
    """Pesan masalah, atau '' kalau aman. asli & t dalam bentuk kunci (cap waktu = pipa)."""
    a, b = collections.Counter(TAG.findall(asli)), collections.Counter(TAG.findall(t))
    if a != b:
        return f'tag berbeda: hilang {list((a - b).elements())[:4]}, lebih {list((b - a).elements())[:4]}'
    if asli.count('\n') != t.count('\n'):
        return f'jumlah baris baru berbeda ({asli.count(chr(10))} -> {t.count(chr(10))})'
    return ''


def opsi(a, nama, butuh=True):
    if nama not in a:
        return None
    i = a.index(nama)
    if i + 1 >= len(a):
        die(f'{nama} butuh nilai')
    v = a[i + 1]
    del a[i:i + 2]
    return v


def hash_bahasa(s):
    try:
        return int(s, 16)
    except ValueError:
        die(f'hash bahasa salah: {s} (contoh: 0x3f97b57, lihat perintah info)')


def cmd_info(data):
    L = {}
    for p, _, e, b, _ in SU.semua_bank(data, print):
        x = L.setdefault(b.bahasa, dict(bank=0, n=0, paket=set(), contoh=[]))
        x['bank'] += 1
        x['n'] += len(b.teks)
        x['paket'].add(p)
        if len(x['contoh']) < 3:
            x['contoh'] += [s for s in b.teks.values() if 25 < len(s) < 70 and '<' not in s][:1]
    print(f'{len(data.nama())} paket, bentuk data: {"slim (.nxa)" if data.slim else "biasa"}')
    for h, x in sorted(L.items(), key=lambda k: -k[1]['n']):
        print(f'\n{h:#010x}: {x["bank"]} bank, {x["n"]} string, paket {", ".join(sorted(x["paket"]))}')
        for c in x['contoh']:
            print('    ' + c.replace('\n', ' / '))
    K = list(SU.semua_kamus(data))
    if K:
        print(f'\n{len(K)} kamus XAML (label antarmuka di luar bank teks; pakai --kamus saat dump/build):')
        for p, _, e, k, kode, _ in K:
            print(f'  {kode or "?":>2}  {e.id:>20}  {len(k.teks)} string, paket {p}, contoh: {"; ".join(list(k.teks.values())[1:4])[:90]}')


def cmd_cari(data, kata, bahasa):
    k, n = kata.lower(), 0
    for p, _, e, b, _ in SU.semua_bank(data):
        if bahasa is not None and b.bahasa != bahasa:
            continue
        for i, s in b.teks.items():
            if k in s.lower():
                n += 1
                if n <= 200:
                    print(f'{b.bahasa:#010x} bank {e.id} id {i}: {s[:160]!r}')
    for p, _, e, x, kode, _ in SU.semua_kamus(data):
        for i, s in x.teks.items():
            if k in s.lower():
                n += 1
                print(f'kamus XAML {kode or "?"} {e.id} kunci {i}: {s[:160]!r}')
    print(f'{n} cocok')


def pilih_kamus(data, mau):
    """mau = 'us' atau 'ID,ID'. Kembalikan [(paket, header, Entri, Kamus, byte asli)]."""
    mau = [x.strip().lower() for x in str(mau or '').split(',') if x.strip()]
    if not mau:
        return []
    out = [(p, h, e, k, b) for p, h, e, k, kode, b in SU.semua_kamus(data) if str(e.id) in mau or (kode and kode in mau)]
    if len(out) != len(set(mau)):
        die(f'kamus XAML tidak ditemukan semua: {", ".join(mau)} (lihat perintah info)')
    return out


def cmd_dump(data, out, bahasa, lewati, kamus=''):
    if Path(out).exists():
        die(f'{out} sudah ada; tidak ditimpa (bisa berisi terjemahan)')
    urut, bank, kosong = {}, [], 0
    for p, _, e, b, _ in SU.semua_bank(data):
        if b.bahasa != bahasa or e.id in lewati:
            continue
        bank.append(str(e.id))
        for i in sorted(b.teks):
            s = kunci(b.teks[i])
            if not s.strip():
                kosong += 1
                continue
            urut.setdefault(s, None)
    for _, _, _, k, _ in pilih_kamus(data, kamus):
        for s in k.teks.values():
            if s.strip():
                urut.setdefault(kunci(s), None)
    if not urut:
        die('tidak ada teks untuk bahasa itu (cek hash dengan perintah info)')
    kecil = {s.lower() for s in urut if not kapital(s)}
    pakai = [s for s in urut if not (kapital(s) and s.lower() in kecil)]
    write_json(out, dict(bahasa=f'{bahasa:#x}', bank=bank, lewati=[str(x) for x in lewati], kamus=kamus or '',
                         teks=[dict(asli=s, id='') for s in pakai]))
    print(f'{len(pakai)} teks unik dari {len(bank)} bank -> {out} ({sum(map(len, pakai))} karakter)')


def cmd_build(data, kerja, out, label, label_juga, nomor, kamus=''):
    K = read_json(kerja)
    bahasa, lewati = int(K['bahasa'], 16), {int(x) for x in K.get('lewati', [])}
    T, kecil, salah = {}, {}, 0
    for x in K['teks']:
        a, t = x['asli'], x.get('id') or ''
        if not t:
            continue
        m = periksa(a, t)
        if m:
            salah += 1
            if salah <= 30:
                print(f'[SALAH] {a[:70]!r}: {m}')
        T[a] = t
        kecil.setdefault(a.lower(), t)
    if salah:
        die(f'{salah} terjemahan bermasalah; perbaiki dulu (tidak ada file yang ditulis)')

    def terjemah(s):
        k = kunci(s)
        t = T.get(k)
        if t is None:
            t = kecil.get(k.lower())
            if t is None:
                return s
            if kapital(k):
                t = jadikan_kapital(t)
        w = WAKTU.findall(s)
        if w:
            q = t.split(PIPA)
            t = q[0] + ''.join(a + b for a, b in zip(w, q[1:]))
        return t.replace('\n', '\r\n') if '\r\n' in s else t

    hasil, hdr, n_ubah, n_semua = {}, {}, 0, 0
    for p, h, e, b, asli in SU.semua_bank(data):
        lama = dict(b.teks)
        if b.bangun() != asli:
            raise Bahaya(f'bank {e.id}: susun ulang tidak identik; format berbeda, dihentikan')
        if b.bahasa == bahasa and e.id not in lewati:
            b.teks = {i: terjemah(s) if s else s for i, s in lama.items()}
            n_semua += len(lama)
        elif b.bahasa not in label_juga:
            continue
        for i, t in label.items():
            if i in b.teks:
                b.teks[i] = t
        beda = sum(b.teks[i] != lama[i] for i in lama)
        if beda:
            n_ubah += beda
            hdr[p] = h
            hasil.setdefault(p, []).append((e.id, SU.TIPE_TEKS, b.bangun(), b'', b''))
    if not hasil:
        die('tidak ada teks yang berubah')
    K = pilih_kamus(data, kamus or K.get('kamus'))
    utama = max(hasil, key=lambda p: len(hasil[p]))          # semua isi tambahan ikut patch paket utama
    for p, h, e, k, asli in K:
        if k.bangun() != asli:
            raise Bahaya(f'kamus XAML {e.id}: susun ulang tidak identik; dihentikan')
        lama = dict(k.teks)
        k.teks = {i: terjemah(s) for i, s in lama.items()}
        sisa = [s for i, s in lama.items() if k.teks[i] == s and re.search('[A-Za-z]{2}', s)]
        n_ubah += sum(k.teks[i] != lama[i] for i in lama)
        n_semua += len(lama)
        hasil[utama].append((e.id, SU.TIPE_XAML, k.bangun(), b'', b''))
        print(f'kamus XAML {e.id}: {len(lama)} string, {len(sisa)} tetap asli' + (f': {sisa[:5]}' if sisa else ''))
    if not K and any(True for _ in SU.semua_kamus(data)):
        print('[CEK] game ini punya kamus XAML yang belum disertakan; sebagian label akan tetap bahasa asli. '
              'Lihat perintah info, lalu pakai --kamus.')
    out_dir(out, not_inside=(data.dir,))
    for p, isi in hasil.items():
        f, st, gp = SU.bangun_patch(hdr[p], isi)
        tujuan = Path(out) / f'{p}.patch_{nomor}'
        atomic_write(tujuan, f)
        print(f'{tujuan}: {len(isi)} bank/kamus, {len(f)} byte')
    print(f'{n_ubah} string berubah (bahasa target berisi {n_semua} string)')
    for p in hasil:
        cmd_cek(data, Path(out) / f'{p}.patch_{nomor}')


def cmd_cek(data, patch):
    nama = Path(patch).name.split('.patch_')[0]
    d = Path(patch).read_bytes()
    h, toc = SU.baca_toc(lambda o, n: d[o:o + n])
    if h[12:72] != data.baca(nama, 0, 72)[12:72]:
        raise Bahaya('header patch tidak sama dengan paket asli (versi game berbeda?)')
    asli = {e.id: SU.Bank(b) for p, _, e, b0, b in ((p, h0, e, b0, b) for p, h0, e, b0, b in SU.semua_bank(data)) if p == nama}
    huruf = set()
    for b in asli.values():
        for s in b.teks.values():
            huruf |= set(s)
    akhir, n, ubah, baru = None, 0, 0, collections.Counter()
    kamus = {e.id: k for _, _, e, k, _, _ in SU.semua_kamus(data)} if any(e.tipe == SU.TIPE_XAML for e in toc) else {}
    n_kamus = 0
    for e in toc:
        if e.tipe == SU.TIPE_XAML:
            from xml.etree import ElementTree
            b, a = SU.Kamus(d[e.toc:e.toc + e.n]), kamus.get(e.id)
            if a is None or list(a.teks) != list(b.teks) or a.kerangka() != b.kerangka():
                raise Bahaya(f'kamus XAML {e.id} tidak cocok dengan game')
            ElementTree.fromstring(b.xml.encode('utf-8'))
            for i, s in b.teks.items():
                m = periksa(kunci(a.teks[i]), kunci(s))
                if m:
                    raise Bahaya(f'kamus XAML {e.id} {i}: {m}')
                n += 1
                ubah += s != a.teks[i]
                baru.update(c for c in s if c not in huruf)
            n_kamus += 1
            continue
        if e.tipe != SU.TIPE_TEKS:
            continue
        if e.toc % 16 or (akhir is not None and e.toc != akhir):
            raise Bahaya(f'offset bank {e.id} salah')
        akhir = e.toc + (e.n + 15) // 16 * 16
        b, a = SU.Bank(d[e.toc:e.toc + e.n]), asli.get(e.id)
        if a is None or a.bahasa != b.bahasa or set(a.teks) != set(b.teks):
            raise Bahaya(f'bank {e.id} tidak cocok dengan game (string bertambah/berkurang, atau versi game lain)')
        for i, s in b.teks.items():
            t = a.teks[i]
            n += 1
            ubah += s != t
            if s != t:
                m = periksa(kunci(t), kunci(s))
                if m or WAKTU.findall(s) != WAKTU.findall(t):
                    raise Bahaya(f'bank {e.id} id {i}: {m or "cap waktu berubah"}')
                baru.update(c for c in s if c not in huruf)
    if akhir is not None and akhir > len(d):
        raise Bahaya('patch terpotong')
    if baru:
        print(f'[PERINGATAN] karakter yang tidak pernah dipakai game (cek font): {dict(baru.most_common(20))}')
    print(f'VERIFIKASI OK: {Path(patch).name}, {n} string, {ubah} berubah' + (f', {n_kamus} kamus XAML' if n_kamus else ''))


def main():
    a = sys.argv[1:]
    bahasa = opsi(a, '--bahasa')
    lewati = opsi(a, '--lewati')
    lab = opsi(a, '--label')
    juga = opsi(a, '--label-juga')
    nomor = opsi(a, '--nomor') or '0'
    kamus = opsi(a, '--kamus') or ''
    if len(a) < 2:
        die(__doc__)
    bahasa = hash_bahasa(bahasa) if bahasa else None
    data = SU.Data(a[1])
    if a[0] == 'info' and len(a) == 2:
        cmd_info(data)
    elif a[0] == 'cari' and len(a) == 3:
        cmd_cari(data, a[2], bahasa)
    elif a[0] == 'dump' and len(a) == 3 and bahasa is not None:
        cmd_dump(data, a[2], bahasa, {int(x) for x in (lewati or '').split(',') if x}, kamus)
    elif a[0] == 'build' and len(a) == 4:
        label = {}
        if lab:
            i, _, t = lab.partition('=')
            if not i.isdigit() or not t:
                die('--label harus berbentuk ID=TEKS')
            label = {int(i): t}
        if not nomor.isdigit():
            die('--nomor harus angka')
        cmd_build(data, a[2], a[3], label, {hash_bahasa(x) for x in (juga or '').split(',') if x}, int(nomor), kamus)
    elif a[0] == 'cek' and len(a) == 3:
        cmd_cek(data, a[2])
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
