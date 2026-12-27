# -*- coding: utf-8 -*-
"""Teks tampil di file HTML (halaman web tertanam di game, mis. hasil `zfb_res.py ekstrak`):
ambil per kalimat/paragraf, terjemahkan, lalu tulis kembali TANPA mengubah tag, atribut, skrip, atau CSS.

Pemakaian:
  python3 -I html_teks.py dump  FOLDER_HTML KELUARAN.json
  python3 -I html_teks.py apply FOLDER_HTML PETA.json FOLDER_KELUAR
  python3 -I html_teks.py uji   FOLDER_HTML

- dump  : semua *.html / *.htm di FOLDER_HTML (rekursif). Hasil: daftar {file, i, teks, jenis}.
          Satu "segmen" = teks berurutan di antara tag blok (<p>, <div>, <li>, <td>, <br>, ...).
          Tag sebaris di dalamnya (<a>, <b>, <em>, <span>, <img>, ...) ditulis sebagai penanda bernomor:
            <1>kata</1>   pasangan tag pembuka/penutup
            <2/>          tag tunggal atau elemen kosong (mis. tempat game menyisipkan sesuatu)
          jenis: "teks" (spasi dirapikan), "pre" (di dalam <pre>/<textarea>: per baris, spasi dijaga),
          "atribut" (value / placeholder / alt / title milik elemen).
- apply : PETA.json = {"teks asli": "terjemahan", ...}. Kunci boleh diawali "path/file.html::" supaya hanya
          berlaku di file itu. Segmen tanpa terjemahan dibiarkan. Setiap terjemahan WAJIB memuat penanda
          yang sama persis dengan aslinya (jumlah dan nomornya); kalau tidak, ditolak.
          Hanya file yang berubah yang ditulis ke FOLDER_KELUAR (path relatif sama, encoding & akhir baris
          asli). Hasil dibaca ulang dari nol: susunan tag, skrip, CSS, dan komentar harus sama dengan aslinya
          (tag sebaris boleh berpindah di dalam kalimatnya) dan setiap terjemahan harus ada -> "VERIFIKASI OK".
- uji   : menulis ulang semua file tanpa terjemahan dan memastikan hasilnya identik dengan aslinya.

Yang TIDAK disentuh: isi <script> dan <style>, komentar, nama tag, atribut lain, entitas di luar segmen.
File asli tidak pernah ditulis. Isi HTML adalah DATA: skrip di dalamnya tidak dijalankan.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (Bahaya, atomic_write, check_rel, die, out_dir, read_json, run, safe_join,  # noqa: E402
                    write_json)

SEBARIS = {'a', 'abbr', 'b', 'big', 'cite', 'code', 'em', 'font', 'i', 'kbd', 'label', 'mark', 'q', 's', 'small',
           'span', 'strike', 'strong', 'sub', 'sup', 'tt', 'u', 'var', 'blink', 'center_inline'}
TUNGGAL = {'img', 'wbr'}
PRE = {'pre', 'textarea'}
ATRIBUT = ('value', 'placeholder', 'alt', 'title')
TOKEN = re.compile(r'''(?isx)
    (?P<komentar><!--.*?-->)
  | (?P<opak><(?P<on>script|style)\b(?:[^>"']|"[^"]*"|'[^']*')*>.*?</(?P=on)\s*>)
  | (?P<tag><[/!?]?[A-Za-z](?:[^>"']|"[^"]*"|'[^']*')*>|<![^>]*>)
''')
NAMA_TAG = re.compile(r'<\s*(/?)\s*([A-Za-z][A-Za-z0-9:_-]*)')
ADA_HURUF = re.compile(r'[^\W\d_]', re.UNICODE)
PENANDA = re.compile(r'</?\d+/?>')


def baca(path):
    b = Path(path).read_bytes()
    if b.startswith(b'\xef\xbb\xbf'):
        return b[3:].decode('utf-8'), 'utf-8-sig'
    try:
        return b.decode('utf-8'), 'utf-8'
    except UnicodeDecodeError:
        return b.decode('cp1252', errors='strict') if _cp1252_ok(b) else b.decode('latin-1'), \
            ('cp1252' if _cp1252_ok(b) else 'latin-1')


def _cp1252_ok(b):
    try:
        b.decode('cp1252')
        return True
    except UnicodeDecodeError:
        return False


def tulis(path, teks, enc):
    try:
        data = teks.encode('utf-8') if enc.startswith('utf-8') else teks.encode(enc)
    except UnicodeEncodeError as e:
        raise Bahaya(f'{path}: karakter {teks[e.start:e.end]!r} tidak ada di encoding asli ({enc}); '
                     f'pakai entitas HTML (mis. &#8217;) atau huruf biasa')
    if enc == 'utf-8-sig':
        data = b'\xef\xbb\xbf' + data
    atomic_write(path, data)


def token(s):
    """-> [(jenis, awal, akhir, nama, tutup)]; jenis: teks | tag | opak | komentar."""
    out = []
    p = 0
    for m in TOKEN.finditer(s):
        if m.start() > p:
            out.append(('teks', p, m.start(), '', False))
        if m.group('komentar'):
            out.append(('komentar', m.start(), m.end(), '', False))
        elif m.group('opak'):
            out.append(('opak', m.start(), m.end(), '', False))
        else:
            n = NAMA_TAG.match(m.group('tag'))
            out.append(('tag', m.start(), m.end(), n.group(2).lower() if n else '', bool(n and n.group(1))))
        p = m.end()
    if p < len(s):
        out.append(('teks', p, len(s), '', False))
    return out


class Segmen:
    __slots__ = ('awal', 'akhir', 'teks', 'jenis', 'tag', 'depan', 'belakang')

    def __init__(self, awal, akhir, teks, jenis, tag=None, depan='', belakang=''):
        self.awal, self.akhir, self.teks, self.jenis = awal, akhir, teks, jenis
        self.tag = tag or {}          # nomor -> (pembuka, penutup) atau (tunggal, None)
        self.depan, self.belakang = depan, belakang


def _rapikan(t):
    return re.sub(r'\s+', ' ', t)


def _segmen_run(s, run):
    """run: token teks / tag sebaris berurutan. -> Segmen atau None."""
    # pangkas tepi: teks kosong, tag tunggal, elemen kosong, dan pembungkus yang melingkupi seluruh run
    def kosong(t):
        return t[0] == 'teks' and not s[t[1]:t[2]].strip()
    while run:
        berubah = False
        while run and kosong(run[0]):
            run = run[1:]
            berubah = True
        while run and kosong(run[-1]):
            run = run[:-1]
            berubah = True
        if run and run[0][0] == 'tag' and (run[0][3] in TUNGGAL or s[run[0][1]:run[0][2]].rstrip().endswith('/>')):
            run = run[1:]
            berubah = True
        if run and run[-1][0] == 'tag' and (run[-1][3] in TUNGGAL or s[run[-1][1]:run[-1][2]].rstrip().endswith('/>')):
            run = run[:-1]
            berubah = True
        if len(run) >= 2 and run[0][0] == 'tag' and not run[0][4] and run[1][0] == 'tag' and run[1][4] \
                and run[1][3] == run[0][3]:
            run = run[2:]                       # elemen kosong di depan
            berubah = True
        if len(run) >= 2 and run[-1][0] == 'tag' and run[-1][4] and run[-2][0] == 'tag' and not run[-2][4] \
                and run[-2][3] == run[-1][3]:
            run = run[:-2]                      # elemen kosong di belakang
            berubah = True
        if len(run) >= 2 and run[0][0] == 'tag' and not run[0][4] and run[-1][0] == 'tag' and run[-1][4] \
                and run[0][3] == run[-1][3]:
            d = 0
            ok = True
            for k, t in enumerate(run):
                if t[0] != 'tag' or t[3] in TUNGGAL:
                    continue
                d += -1 if t[4] else 1
                if d == 0 and k != len(run) - 1:
                    ok = False
                    break
            if ok and d == 0:
                run = run[1:-1]
                berubah = True
        if run and run[0][0] == 'tag' and run[0][4]:
            run = run[1:]                       # penutup nyasar di depan
            berubah = True
        if run and run[-1][0] == 'tag' and not run[-1][4] and run[-1][3] not in TUNGGAL:
            run = run[:-1]                      # pembuka nyasar di belakang
            berubah = True
        if not berubah:
            break
    if not run or not any(t[0] == 'teks' and ADA_HURUF.search(s[t[1]:t[2]]) for t in run):
        return None
    # rentang segmen TIDAK memuat spasi di tepi (spasi itu bagian dari kerangka), supaya kerangka tetap sama
    # baik terjemahan diawali teks maupun diawali tag
    awal, akhir = run[0][1], run[-1][2]
    depan = belakang = ''
    if run[0][0] == 'teks':
        t = s[run[0][1]:run[0][2]]
        awal += len(t) - len(t.lstrip())
    if run[-1][0] == 'teks':
        t = s[run[-1][1]:run[-1][2]]
        akhir -= len(t) - len(t.rstrip())
    bagian = []
    tag = {}
    tumpuk = []
    n = 0
    k = 0
    while k < len(run):
        t = run[k]
        if t[0] == 'teks':
            bagian.append(s[t[1]:t[2]])
        else:
            src = s[t[1]:t[2]]
            if t[3] in TUNGGAL or src.rstrip().endswith('/>'):
                n += 1
                tag[n] = (src, None)
                bagian.append(f'<{n}/>')
            elif not t[4]:
                nxt = run[k + 1] if k + 1 < len(run) else None
                if nxt and nxt[0] == 'tag' and nxt[4] and nxt[3] == t[3]:
                    n += 1
                    tag[n] = (src + s[nxt[1]:nxt[2]], None)      # elemen kosong
                    bagian.append(f'<{n}/>')
                    k += 1
                else:
                    n += 1
                    tag[n] = [src, None]
                    tumpuk.append((n, t[3]))
                    bagian.append(f'<{n}>')
            else:
                if tumpuk and tumpuk[-1][1] == t[3]:
                    m = tumpuk.pop()[0]
                    tag[m] = (tag[m][0], src)
                    bagian.append(f'</{m}>')
                else:
                    n += 1
                    tag[n] = (src, None)                         # penutup tanpa pembuka di run ini
                    bagian.append(f'<{n}/>')
        k += 1
    for m, _ in tumpuk:                                           # pembuka tanpa penutup di run ini
        tag[m] = (tag[m][0], None)
        for j, b in enumerate(bagian):
            if b == f'<{m}>':
                bagian[j] = f'<{m}/>'
    teks = _rapikan(''.join(bagian)).strip()
    return Segmen(awal, akhir, teks, 'teks', {a: tuple(b) for a, b in tag.items()}, depan, belakang)


ATTR_RE = re.compile(r'''(?is)\b(value|placeholder|alt|title)\s*=\s*("([^"]*)"|'([^']*)')''')


def segmen(s):
    """Daftar Segmen berurutan untuk satu dokumen."""
    T = token(s)
    out = []
    run = []
    pre = 0

    def tutup_run():
        nonlocal run
        if run:
            g = _segmen_run(s, run)
            if g:
                out.append(g)
        run = []

    for t in T:
        jenis, a, b, nama, tutup = t
        if jenis == 'teks':
            if pre:
                tutup_run()
                p = a
                for baris in re.split(r'(\r?\n)', s[a:b]):
                    if baris not in ('\n', '\r\n') and ADA_HURUF.search(baris):
                        l = len(baris) - len(baris.lstrip())
                        r = len(baris.rstrip())
                        out.append(Segmen(p + l, p + r, baris[l:r], 'pre'))
                    p += len(baris)
            else:
                run.append(t)
        elif jenis == 'tag':
            if nama in PRE:
                tutup_run()
                pre = max(0, pre + (-1 if tutup else 1))
            elif (nama in SEBARIS or nama in TUNGGAL) and not pre:
                run.append(t)
            else:
                tutup_run()
            if not tutup:
                src = s[a:b]
                for m in ATTR_RE.finditer(src):
                    v = m.group(3) if m.group(3) is not None else m.group(4)
                    an = m.group(1).lower()
                    if not v.strip() or not ADA_HURUF.search(v):
                        continue
                    if an == 'value' and nama not in ('input', 'button', 'option'):
                        continue
                    if an == 'value' and re.search(r'(?i)\btype\s*=\s*["\']?(hidden|checkbox|radio)', src):
                        continue
                    va = a + m.start(2) + 1
                    out.append(Segmen(va, va + len(v), v, 'atribut'))
        else:
            tutup_run()
    tutup_run()
    # atribut milik tag sebaris yang berada di dalam segmen teks tetap menjadi bagian penanda (tidak diterjemahkan)
    rentang = [(g.awal, g.akhir) for g in out if g.jenis != 'atribut']
    out = [g for g in out if g.jenis != 'atribut' or not any(a <= g.awal < b for a, b in rentang)]
    out.sort(key=lambda g: g.awal)
    for x, y in zip(out, out[1:]):
        if y.awal < x.akhir:
            raise Bahaya('segmen bertumpang (HTML tidak lazim); file ini tidak didukung')
    return out


def sidik(s):
    """Sidik struktur dokumen, tanpa teks: tag blok/skrip/komentar persis dan berurutan; tag sebaris di antara
    dua tag blok sebagai himpunan (urutannya boleh berubah dalam terjemahan). Atribut yang boleh diterjemahkan
    (value/placeholder/alt/title) disamarkan."""
    out = []
    run = []
    for jenis, a, b, nama, tutup in token(s):
        if jenis == 'teks':
            continue
        src = s[a:b]
        if jenis == 'tag' and not tutup:
            src = ATTR_RE.sub(lambda m: m.group(1).lower() + '=""', src)
        if jenis == 'tag' and (nama in SEBARIS or nama in TUNGGAL):
            run.append(src)
            continue
        if run:
            out.append(('R', tuple(sorted(run))))
            run = []
        out.append(('T', src))
    if run:
        out.append(('R', tuple(sorted(run))))
    return out


def kerangka(s, segs):
    out = []
    p = 0
    for i, g in enumerate(segs):
        out.append(s[p:g.awal])
        out.append(f'\x00{i}:{g.jenis}\x00')
        p = g.akhir
    out.append(s[p:])
    return ''.join(out)


def bangun_segmen(g, baru, konteks):
    """Teks terjemahan (dengan penanda) -> potongan HTML pengganti rentang segmen."""
    if g.jenis != 'teks':
        if '<' in baru or '>' in baru or (g.jenis == 'atribut' and '"' in baru):
            raise Bahaya(f'{konteks}: terjemahan {g.jenis} tidak boleh memuat < > atau tanda kutip ganda: {baru!r}')
        if '\n' in baru or '\r' in baru:
            raise Bahaya(f'{konteks}: terjemahan {g.jenis} harus satu baris')
        return baru
    lama = sorted(PENANDA.findall(g.teks))
    if sorted(PENANDA.findall(baru)) != lama:
        raise Bahaya(f'{konteks}: penanda tag berbeda.\n  asli : {g.teks}\n  baru : {baru}')
    sisa = PENANDA.sub('', baru)
    if '<' in sisa or '>' in sisa:
        raise Bahaya(f'{konteks}: terjemahan memuat < atau > di luar penanda (pakai &lt; &gt;): {baru!r}')

    def ganti(m):
        t = m.group(0)
        n = int(re.sub(r'\D', '', t))
        buka, tutup = g.tag[n]
        if t.startswith('</'):
            return tutup
        return buka
    return g.depan + PENANDA.sub(ganti, baru.strip()) + g.belakang


def file_html(folder):
    folder = Path(folder)
    if not folder.is_dir():
        die(f'folder tidak ada: {folder}')
    return sorted(p for p in folder.rglob('*') if p.is_file() and p.suffix.lower() in ('.html', '.htm'))


def cmd_dump(a):
    folder = Path(a[0])
    rows = []
    nfile = 0
    for p in file_html(folder):
        s, _ = baca(p)
        rel = p.relative_to(folder).as_posix()
        segs = segmen(s)
        if segs:
            nfile += 1
        for i, g in enumerate(segs):
            rows.append({'file': rel, 'i': i, 'teks': g.teks, 'jenis': g.jenis})
    write_json(a[1], rows)
    unik = {r['teks'] for r in rows}
    print(f'{len(rows)} segmen ({len(unik)} unik, {sum(len(t) for t in unik)} huruf) dari {nfile} file -> {a[1]}')


def terapkan(s, segs, peta, rel):
    """-> (teks baru, {indeks: terjemahan})."""
    out = []
    p = 0
    dipakai = {}
    for i, g in enumerate(segs):
        baru = peta.get(f'{rel}::{g.teks}', peta.get(g.teks))
        out.append(s[p:g.awal])
        if isinstance(baru, str) and baru.strip() and baru.strip() != g.teks:
            out.append(bangun_segmen(g, baru if g.jenis == 'pre' else baru.strip(), f'{rel} #{i}'))
            dipakai[i] = baru if g.jenis == 'pre' else baru.strip()
        else:
            out.append(s[g.awal:g.akhir])
        p = g.akhir
    out.append(s[p:])
    return ''.join(out), dipakai


def cmd_apply(a):
    folder = Path(a[0])
    peta = read_json(a[1])
    if not isinstance(peta, dict):
        die('PETA.json harus berupa objek {"teks asli": "terjemahan"}')
    keluar = out_dir(a[2], not_inside=(folder,))
    nseg = nfile = 0
    terpakai = set()
    for p in file_html(folder):
        s, enc = baca(p)
        rel = check_rel(p.relative_to(folder).as_posix())
        segs = segmen(s)
        baru, dipakai = terapkan(s, segs, peta, rel)
        if not dipakai:
            continue
        # verifikasi (dibaca ulang dari nol): susunan tag/skrip/komentar harus sama, dan tiap terjemahan harus ada
        if sidik(baru) != sidik(s):
            raise Bahaya(f'{rel}: VERIFIKASI GAGAL, susunan tag HTML berubah setelah diterjemahkan. '
                         f'Periksa terjemahan file ini.')
        rata = _rapikan(baru)
        for i, t in dipakai.items():
            harap = _rapikan(bangun_segmen(segs[i], t, rel)).strip() if segs[i].jenis == 'teks' else t
            if harap not in rata:
                raise Bahaya(f'{rel} #{i}: VERIFIKASI GAGAL, terjemahan tidak ditemukan di hasil\n  harap: {harap}')
            terpakai.add(segs[i].teks)
        tulis(safe_join(keluar, rel), baru, enc)
        nseg += len(dipakai)
        nfile += 1
    kunci = {k.split('::', 1)[-1] for k, v in peta.items() if isinstance(v, str) and v.strip()}
    tak = sorted(k for k in kunci if k not in terpakai)
    print(f'{nseg} segmen diterjemahkan di {nfile} file -> {keluar}')
    if tak:
        print(f'[!] {len(tak)} kunci PETA tidak cocok dengan segmen mana pun (atau terjemahannya sama dengan asli), mis.:')
        for k in tak[:8]:
            print('     ', k[:110])
    print('VERIFIKASI OK')


def cmd_uji(a):
    n = 0
    for p in file_html(a[0]):
        s, enc = baca(p)
        segs = segmen(s)
        ulang, _ = terapkan(s, segs, {}, 'x')
        if ulang != s:
            die(f'ROUND-TRIP GAGAL: {p}')
        # setiap segmen teks harus bisa dibangun ulang dari penandanya sendiri
        for i, g in enumerate(segs):
            if g.jenis == 'teks':
                b = bangun_segmen(g, g.teks, f'{p} #{i}')
                if _rapikan(b).strip() != _rapikan(s[g.awal:g.akhir]).strip():
                    die(f'ROUND-TRIP GAGAL (penanda): {p} #{i}\n  {s[g.awal:g.akhir]!r}\n  {b!r}')
        n += 1
    print(f'ROUND-TRIP OK: {n} file')


def main():
    a = sys.argv[1:]
    if not a:
        die(__doc__)
    cmd, rest = a[0], a[1:]
    tabel = {'dump': (cmd_dump, 2), 'apply': (cmd_apply, 3), 'uji': (cmd_uji, 1)}
    if cmd not in tabel or len(rest) != tabel[cmd][1]:
        die(__doc__)
    tabel[cmd][0](rest)


if __name__ == '__main__':
    run(main)
