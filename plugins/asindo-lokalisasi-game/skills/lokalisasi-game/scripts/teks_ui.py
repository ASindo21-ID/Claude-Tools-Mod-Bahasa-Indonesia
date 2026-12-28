# -*- coding: utf-8 -*-
"""Teks antarmuka Unity (UI Text, TextMeshPro, TextMesh): daftar lengkap, cek muat/bertumpuk, dan atur ukurannya.

DATA = folder <Game>_Data (termasuk yang dikemas dalam data.unity3d), atau satu file (level / .assets / bundle).

Perintah:
  daftar DATA KELUARAN.json
        Semua label di scene/prefab, dibaca dari komponennya (bukan ditebak dari string), jadi label satu kata,
        satu aksara, dan TextMesh ikut. Kolom: file, path_id, offset, lama, baru, kelas, jalur, aktif, kunci.
        "kunci" terisi kalau label punya komponen lokalisasi (teksnya diganti game saat berjalan).
        Hasilnya bisa langsung diisi ("baru") lalu dipakai unity_string_mb.py apply.
  cek   DATA [--mod DATA_MOD] [--teks FILE.json ...] [--out LAPORAN.json] [--semua]
        Cari terjemahan yang terpotong, keluar kotak, mengecil terlalu banyak, keluar dari gambar latar, atau
        menimpa teks lain, padahal teks aslinya tidak. Sumber terjemahan (boleh digabung):
          --mod   folder hasil mod: label yang isi/ukurannya berubah dibandingkan dengan DATA.
          --teks  tabel terjemahan: hasil unity_lokalisasi.py dump (kolom asli/teks), PETA {"lama atau kunci": "baru"},
                  hasil daftar/scan yang sudah diisi, atau hasil unity_i2.py dump (teks aslinya; --bahasa NAMA).
        --semua ikut memeriksa pasangan teks yang salah satunya sedang nonaktif (lebih banyak alarm palsu).
  uji   DATA REGEX_JALUR TEKS [TEKS ...]
        Coba teks tertentu di label yang jalurnya cocok. Untuk teks yang dirakit kode dan tidak ada di tabel.
  atur  DATA PETA.json FOLDER_KELUARAN [--asli DATA_ASLI] [--pakai-saran]
        Ubah ukuran huruf / kotak. DATA = folder mod. File yang belum ada di sana diambil dari --asli. Tiap entri:
        {"file","path_id"} + salah satu/lebih: "ukuran": 22, "auto": [12, 22] (mengecil otomatis), "luber": true,
        "lebar": 240, "tinggi": 40, "geser": [dx, dy], "jarak_baris": 1.0.
        LAPORAN dari cek bisa dipakai langsung: isi "ukuran", atau pakai --pakai-saran (saran yang dihitung dari
        lebar huruf perkiraan dilewati; isi sendiri "ukuran"-nya). Ukuran file .assets/level tidak berubah.

Batasnya: ini perhitungan, bukan rekaman layar. Posisi yang diatur kode, animasi, atau LayoutGroup tidak ditiru, dan
bagian transparan gambar latar tidak dilihat. Tetap minta pengguna mengecek di dalam game.
File asli tidak pernah ditimpa.
"""
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import atomic_write, check_rel, die, guard_not_same, out_dir, read_json, run, write_json  # noqa: E402
import unity_ui_util as Q  # noqa: E402
import unity_util as U  # noqa: E402

LOKAL = re.compile(r'locali|translat|i2\.loc|langtext|languagetext|textlang', re.I)


# ---------------------------------------------------------------- sumber terjemahan

class Peta:
    """Terjemahan dari berbagai bentuk JSON: per kunci/id, per teks asli, dan per objek."""

    def __init__(self, paths=(), bahasa=None):
        self.kunci, self.id, self.teks, self.objek, self.asli = {}, {}, {}, {}, {}
        for p in paths:
            self._muat(read_json(p), p, bahasa)
        for k, (lama, baru) in list(self.kunci.items()):
            if lama is None and k in self.asli:
                self.kunci[k] = (self.asli[k], baru)

    def _muat(self, j, p, bahasa):
        if isinstance(j, dict) and 'term' in j and 'bahasa' in j:                       # hasil unity_i2.py dump
            nama = [str(b.get('nama', b.get('name', ''))) if isinstance(b, dict) else str(b) for b in j['bahasa']]
            cocok = [i for i, n in enumerate(nama) if n.lower().startswith((bahasa or 'english').lower())]
            if not cocok:
                die(f'{p}: bahasa {bahasa or "English"!r} tidak ada. Pilihan: {nama}')
            for t in j['term']:
                if cocok[0] < len(t['teks']):
                    self.asli[t['term']] = t['teks'][cocok[0]]
        elif isinstance(j, dict) and all(isinstance(v, list) for v in j.values()) and j:  # unity_lokalisasi.py dump
            for L in j.values():
                self._daftar(L)
        elif isinstance(j, dict):
            for k, v in j.items():
                if isinstance(v, str) and v:
                    self.kunci.setdefault(k, (None, v))
                    self.teks.setdefault(k, v)
        elif isinstance(j, list):
            self._daftar(j)
        else:
            die(f'{p}: bentuk JSON tidak dikenal')

    def _daftar(self, L):
        for e in L:
            if not isinstance(e, dict):
                continue
            if 'asli' in e and 'teks' in e:
                if e.get('key'):
                    self.kunci[e['key']] = (e['asli'], e['teks'])
                if isinstance(e.get('id'), int) and abs(e['id']) > 0xFFFFFF:
                    self.id[e['id']] = (e['asli'], e['teks'])
                if e['asli']:
                    self.teks.setdefault(e['asli'], e['teks'])
            elif e.get('lama') is not None and e.get('baru'):
                if 'path_id' in e:
                    self.objek[(e.get('file'), e['path_id'])] = (e['lama'], e['baru'])
                else:
                    self.teks.setdefault(e['lama'], e['baru'])


def string_dalam(b):
    """string ber-prefix panjang di byte mentah komponen (untuk mencari kunci lokalisasi)."""
    i, out = 28, []
    while i + 4 <= len(b):
        n = struct.unpack_from('<i', b, i)[0]
        if 1 <= n <= 400 and i + 4 + n <= len(b):
            try:
                t = b[i + 4:i + 4 + n].decode('utf-8')
                if t.isprintable():
                    out.append(t)
                    i += 4 + Q.rapat(n)
                    continue
            except UnicodeDecodeError:
                pass
        i += 4
    return out


def sebelah(A, x):
    """komponen lain di GameObject yang sama yang mungkin berisi kunci: [(kelas, byte)]"""
    return [(k, Q.mentah(o)) for pid, k, o, _ in A.mb.get(x.go, ())
            if pid != x.pid and o.byte_size <= 20000 and k not in Q.KELAS_TEKS + ('Button', 'Image')]


def kunci_label(A, x, peta=None):
    """-> (nama kunci/komponen lokalisasi atau '', (lama, baru) atau None)"""
    nama, hasil = '', None
    for k, b in sebelah(A, x):
        lok = bool(k and LOKAL.search(k))
        S = string_dalam(b)
        if lok:
            nama = nama or next((s for s in reversed(S) if not s.startswith(('GUID:', 'set_')) and ', ' not in s), k)
        if peta and not hasil:
            for s in S:
                if s in peta.kunci:
                    nama, hasil = s, peta.kunci[s]
                    break
        if peta and not hasil and peta.id:
            for p in range(28, len(b) - 7, 4):
                v = struct.unpack_from('<q', b, p)[0]
                if v in peta.id:
                    nama, hasil = nama or str(v), peta.id[v]
                    break
    return nama, hasil


# ---------------------------------------------------------------- daftar

def baca_textmesh(o):
    b = Q.mentah(o)
    t, _ = Q.baca_str(b, 12)
    return Q._q(b, 4), t


def buka(path, cadangan=None, wajib_isi=True):
    """Data yang sudah dipastikan ada isinya. Folder yang salah tidak boleh terlihat seperti "0 temuan"."""
    for p in (path, cadangan):
        if p and not Path(p).exists():
            die(f'tidak ditemukan: {p}')
    D = Q.Data(path, cadangan)
    if wajib_isi and not D.berkas():
        die(f'{path}: tidak ada level*, sharedassets*.assets, resources.assets, atau data.unity3d di sini. Arahkan ke folder <Game>_Data.')
    ingatkan(D)
    return D


def ingatkan(D):
    """tanpa globalgamemanagers.assets nama kelas komponen tidak diketahui dan harus ditebak dari susunannya"""
    if D.path.is_dir() and not any((d / n).is_file() for d in (D.folder, D.cadangan) if d
                                   for n in ('globalgamemanagers.assets', 'data.unity3d')):
        print('[CEK] globalgamemanagers.assets tidak ada di folder ini. Jenis komponen ditebak dari susunannya, jadi sebagian')
        print('      label bisa terlewat. Jalankan pada folder data game yang lengkap.')


def lapor_gagal(gagal):
    """komponen teks yang susunannya belum dikenal tidak boleh terlewat diam-diam"""
    if gagal:
        fs = sorted({f for f, _ in gagal})
        print(f"[CEK] {len(gagal)} komponen teks tidak terbaca (versi TextMeshPro ini belum dikenal), di: {', '.join(fs[:6])}"
              f"{' ...' if len(fs) > 6 else ''}.")
        print('      Lengkapi inventarisnya dengan: unity_string_mb.py scan ... --kata')


def cmd_daftar(path, out):
    D = buka(path)
    res, n_lok, gagal = [], 0, []
    for f in D.berkas():
        for A in D.adegan(f):
            for x in A.labels():
                if not x.teks.strip(' \n\r\t\u200b\ufeff'):
                    continue
                k, _ = kunci_label(A, x)
                n_lok += bool(k)
                res.append({'file': A.nama, 'path_id': x.pid, 'offset': x.off, 'lama': x.teks, 'baru': '',
                            'kelas': x.kelas, 'jalur': A.jalur(x.go), 'aktif': A.nyala(x.go), 'kunci': k})
            gagal += [(A.nama, pid) for pid, _ in A.gagal]
            for pid in A.mesh:
                try:
                    g, t = baca_textmesh(A.obj[pid])
                except (ValueError, UnicodeDecodeError):
                    continue
                if t.strip():
                    res.append({'file': A.nama, 'path_id': pid, 'offset': 12, 'lama': t, 'baru': '',
                                'kelas': 'TextMesh', 'jalur': A.jalur(g), 'aktif': A.nyala(g), 'kunci': ''})
    write_json(out, res)
    unik = {r['lama'] for r in res if not r['kunci']}
    print(f'{len(res)} label -> {out}')
    print(f'{n_lok} punya komponen lokalisasi (teksnya diganti game, cek di tabel bahasanya).')
    print(f'{len(res) - n_lok} tanpa komponen lokalisasi, {len(unik)} teks unik: periksa satu per satu. Sebagian mungkin')
    print('contoh yang ditimpa kode; yang tidak disentuh kode akan tampil apa adanya di game.')
    lapor_gagal(gagal)


# ---------------------------------------------------------------- cek

def bentuk(A, x):
    """-> (kotak, abaikan lebar?, abaikan tinggi?)"""
    t = A.g2t.get(x.go)
    k = A.kotak(t) if t is not None else None
    if k is None or A.tr[t][2] is None:
        return None, True, True
    h, v = A.pas.get(x.go, (0, 0))
    bapak = A.tr[t][1]
    diatur = bapak in A.tr and A.tr[bapak][0] in A.tata
    w0, h0 = k[0], k[1]
    return k, h != 0 or w0 <= 1 or (diatur and w0 <= 1), v != 0 or h0 <= 1


def terpotong(x, H, h):
    """jumlah baris yang hilang karena kotaknya habis"""
    if not x.potong or H['baris'] == 0:
        return 0
    if x.kelas == 'Text':
        t = H['tinggi'] / H['baris']
        return sum(1 for k in range(1, H['baris']) if t * k + t * 0.75 > h + 1)
    return 1 if H['tinggi'] > h * 1.05 + 1 else 0


def nilai(A, x, xb, lama, baru):
    """bandingkan teks lama (label asli x) dan baru (label mod xb) -> (daftar masalah, hitungan lama, hitungan baru)"""
    k, bebas_x, bebas_y = bentuk(A, x)
    if k is None:
        return [], None, None, None
    w, h = k[0], k[1]
    fa, fb = A.huruf(x), A.huruf(xb)
    a, b = Q.hitung(x, fa, lama, w, h), Q.hitung(xb, fb, baru, w, h)
    tol_x, tol_y = max(0.02 * w, 0.06 * b['ukuran'] * (0.1 if x.kelas == 'TextMeshPro' else 1)), 0.08 * h
    M = []
    pa, pb = terpotong(x, a, h), terpotong(xb, b, h)
    if not bebas_y and pb > pa:
        M.append(('TERPOTONG', b['tinggi'] - h))
    elif not bebas_y and a['tinggi'] <= h + tol_y and b['tinggi'] > h + tol_y and b['baris'] > a['baris']:
        M.append(('KELUAR KOTAK', b['tinggi'] - h))
    if not bebas_x and not xb.bungkus and a['lebar'] <= w + tol_x and b['lebar'] > w + tol_x:
        M.append(('TERPOTONG' if xb.kelas != 'Text' and xb.potong else 'KELUAR KOTAK', b['lebar'] - w))
    if not bebas_x and xb.bungkus and a['kata'] <= w + tol_x and b['kata'] > w + tol_x:
        M.append(('KATA TERPENGGAL', b['kata'] - w))
    if xb.auto and b['ukuran'] < 0.6 * a['ukuran']:
        M.append(('JADI KECIL', a['ukuran'] - b['ukuran']))
    return M, a, b, k


def saran(A, xb, baru, w, h, kini):
    """ukuran terbesar (minimal 60%) yang muat di kotaknya; None kalau tidak ada"""
    if w <= 1 or h <= 1:
        return None
    f = A.huruf(xb)
    z = Q.ukuran_pas(xb, f, baru, w, h, 0.6 * kini, kini, True)
    R = Q.susun(xb, f, baru, z, w)
    if Q.tinggi_baris(xb, f, R)[0] > h * 1.02 + 1 or max((r[0] for r in R), default=0) > w * 1.02 + 1:
        return None
    return int(z) if z >= 8 else round(z, 1)


def mutlak(k, blok):
    return [(k[2] + x0 * k[4], k[2] + x1 * k[4], k[3] + y0 * k[5], k[3] + y1 * k[5]) for x0, x1, y0, y1 in blok]


def batas(B):
    return (min(b[0] for b in B), max(b[1] for b in B), min(b[2] for b in B), max(b[3] for b in B))


def tumpuk(P, R):
    m = 0.0
    for a in P:
        for b in R:
            lx, ly = min(a[1], b[1]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[2], b[2])
            if lx > 0 and ly > 0.3 * min(a[3] - a[2], b[3] - b[2]):
                m = max(m, lx)
    return m


def wadah(A, t, B):
    """gambar latar terkecil (leluhur atau saudara) yang memuat teks aslinya"""
    bx, best = batas(B), None
    calon, a = [], t
    for _ in range(4):
        a = A.tr[a][1] if a in A.tr else None
        if a not in A.tr:
            break
        calon.append(a)
        calon += [c for c in A.anak.get(a, ()) if c != t]
    for c in calon:
        g = A.tr[c][0]
        if g not in A.latar or g in A.pas or g in A.tata or not A.go.get(g, ('', True))[1]:
            continue
        k = A.kotak(c)
        if k is None or k[4] <= 0 or k[5] <= 0:
            continue
        x0, x1, y0, y1 = k[2], k[2] + k[0] * k[4], k[3], k[3] + k[1] * k[5]
        w, h = x1 - x0, y1 - y0
        if w < 16 or h < 10:
            continue
        m = max(4, 0.06 * w)
        if bx[0] >= x0 - m and bx[1] <= x1 + m and bx[2] >= y0 - 6 and bx[3] <= y1 + 6 and (best is None or w * h < best[0]):
            best = (w * h, (x0, x1, y0, y1), g)
    return best


def leluhur(A, t, n=3):
    out = []
    while t in A.tr and len(out) < n:
        t = A.tr[t][1]
        if t in A.tr:
            out.append(t)
    return out


def nyala_sampai(A, t, atas):
    while t in A.tr and t != atas:
        if not A.go.get(A.tr[t][0], ('', True))[1]:
            return False
        t = A.tr[t][1]
    return True


def periksa_adegan(A, M, peta, semua):
    """-> (laporan, jumlah label dibandingkan, label tanpa terjemahan yang diketahui)"""
    lap, info, tanpa = [], {}, 0
    mod = {x.pid: x for x in M.labels()} if M else {}
    for x in A.labels():
        xb = mod.get(x.pid, x)
        lama, baru, kunci = x.teks, None, ''
        if peta:
            r = peta.objek.get((A.nama, x.pid))
            if r is None:
                kunci, r = kunci_label(A, x, peta)
            if r:
                lama, baru = r[0] if r[0] is not None else x.teks, r[1]
        if baru is None and xb.teks != x.teks:
            baru = xb.teks
        if baru is None and peta and x.teks in peta.teks:
            baru = peta.teks[x.teks]
        if baru is None and not lama.strip():
            tanpa += 1
            continue
        berubah = baru is not None or xb.ukuran != x.ukuran or xb.auto != x.auto
        tanpa += not berubah
        masalah, a, b, k = nilai(A, x, xb, lama, baru if baru is not None else lama)
        if k is None:
            continue
        info[x.pid] = (x, xb, lama, baru if baru is not None else lama, berubah, a, b, k, mutlak(k, a['blok']), mutlak(k, b['blok']))
        for jenis, lewat in masalah if berubah else ():
            lap.append(baris(A, x, xb, lama, baru, a, b, k, jenis, lewat, kunci))
    grup = {}
    for pid, r in info.items():
        x, t = r[0], A.g2t.get(r[0].go)
        if x.kelas == 'TextMeshPro' or not r[9]:
            continue
        if r[4] and r[8]:
            W = wadah(A, t, r[8])
            if W:
                ax, bx, (x0, x1, _, _) = batas(r[8]), batas(r[9]), W[1]
                lewat = max(x0 - bx[0], bx[1] - x1)
                if lewat > max(4, 0.03 * (x1 - x0)) and lewat > max(x0 - ax[0], ax[1] - x1, 0) + 4:
                    lap.append(baris(A, x, r[1], r[2], r[3], r[5], r[6], r[7], 'KELUAR LATAR', lewat, '', A.go[W[2]][0]))
        for a in leluhur(A, t):
            grup.setdefault(a, []).append(pid)
    lihat = set()
    for a, L in grup.items():
        if len(L) > 200:
            continue
        tata = A.tr[a][0] in A.tata
        for i, p in enumerate(L):
            for q in L[i + 1:]:
                if (p, q) in lihat or not (info[p][4] or info[q][4]):
                    continue
                lihat.add((p, q))
                P, R = info[p], info[q]
                tp, tq = A.g2t[P[0].go], A.g2t[R[0].go]
                if tata or not semua and not (nyala_sampai(A, tp, a) and nyala_sampai(A, tq, a)):
                    continue
                m = tumpuk(P[9], R[9])
                if m < 4:
                    continue
                m0 = tumpuk(P[8], R[8])
                if m0 < 2 or m > 2 * m0 + 10:
                    r, s = (P, R) if P[4] else (R, P)
                    lap.append(baris(A, r[0], r[1], r[2], r[3], r[5], r[6], r[7], 'MENIMPA', m, '',
                                     f'{A.go.get(s[0].go, ("?",))[0]}: {s[3][:40]}'))
    return lap, len(info), tanpa


def baris(A, x, xb, lama, baru, a, b, k, jenis, lewat, kunci='', lawan=''):
    baru = lama if baru is None else baru
    r = {'jenis': jenis, 'file': A.nama, 'path_id': x.pid, 'kelas': x.kelas, 'jalur': A.jalur(x.go), 'aktif': A.nyala(x.go),
         'kunci': kunci, 'lama': lama, 'baru': baru, 'kotak': [round(k[0], 1), round(k[1], 1)],
         'ukuran_kini': round(b['ukuran'], 1), 'teks_lama': [round(a['lebar'], 1), round(a['tinggi'], 1), a['baris']],
         'teks_baru': [round(b['lebar'], 1), round(b['tinggi'], 1), b['baris']], 'lewat': round(lewat, 1),
         'lawan': lawan, 'font_pasti': A.huruf(xb).pasti, 'ukuran': None, 'saran': None}
    if jenis in ('TERPOTONG', 'KELUAR KOTAK', 'KATA TERPENGGAL'):
        r['saran'] = saran(A, xb, baru, k[0], k[1], b['ukuran'])
    return r


URUT = ['TERPOTONG', 'MENIMPA', 'KELUAR LATAR', 'KELUAR KOTAK', 'KATA TERPENGGAL', 'JADI KECIL']


def satu(t, n=60):
    t = t.replace('\r', '').replace('\n', '\\n')
    return t if len(t) <= n else t[:n - 1] + '~'


def cmd_cek(path, mod, teks, out, semua, bahasa):
    if not mod and not teks:
        die('beri --mod FOLDER_MOD dan/atau --teks TABEL.json')
    if mod and not Path(mod).exists():
        die(f'--mod tidak ditemukan: {mod}')
    D, peta = buka(path), Peta(teks, bahasa) if teks else None
    DM = Q.Data(mod, cadangan=path) if mod else None
    lap, gagal = [], []
    n = tanpa = cocok = 0
    for f in D.berkas():
        fm = (Path(mod) if Path(mod).is_file() else Path(mod, f.name)) if mod else None
        ada = bool(fm and fm.is_file())
        cocok += ada
        if not ada and not peta:
            continue
        SA = D.adegan(f)
        SM = DM.adegan(fm) if ada else [None] * len(SA)
        for A, M in zip(SA, SM):
            r, a, b = periksa_adegan(A, M, peta, semua)
            lap += r
            gagal += [(A.nama, pid) for pid, _ in A.gagal]
            n += a
            tanpa += b
    if mod and not cocok:
        print('[CEK] tidak ada level/.assets di folder mod yang namanya sama dengan DATA; yang diperiksa hanya --teks.')
    grup = {}
    for r in lap:
        grup.setdefault((r['jenis'], r['jalur'], r['lama'], r['baru'], r['lawan']), []).append(r)
    L = sorted(grup.values(), key=lambda g: (URUT.index(g[0]['jenis']), not g[0]['aktif'], -g[0]['lewat']))
    for g in L:
        r = g[0]
        fs = sorted({x['file'] for x in g})
        print(f"[{r['jenis']}] {', '.join(fs[:4])}{' +%d file' % (len(fs) - 4) if len(fs) > 4 else ''} | {r['jalur'][-80:]}"
              f"{'' if r['aktif'] else ' (nonaktif)'}")
        print(f"    \"{satu(r['lama'], 44)}\" -> \"{satu(r['baru'])}\"")
        print(f"    ukuran {r['ukuran_kini']:g}, kotak {r['kotak'][0]:g}x{r['kotak'][1]:g}, teks {r['teks_baru'][0]:g}x"
              f"{r['teks_baru'][1]:g} ({r['teks_baru'][2]} baris, asli {r['teks_lama'][0]:g}x{r['teks_lama'][1]:g})"
              f", lewat {r['lewat']:g}" + (f", dengan \"{satu(r['lawan'], 50)}\"" if r['lawan'] else '')
              + (f", saran ukuran {r['saran']:g}" if r['saran'] else '') + ('' if r['font_pasti'] else ' [lebar huruf perkiraan]'))
    print(f'{len(L)} temuan dari {n} label yang diperiksa. {tanpa} label tidak punya terjemahan yang diketahui di sini'
          ' (isinya mungkin dirakit kode; coba dengan perintah uji).')
    lapor_gagal(gagal)
    if out:
        write_json(out, [r for g in L for r in g])
        print(f'rincian -> {out}')


# ---------------------------------------------------------------- uji

def cmd_uji(path, rx, teks):
    try:
        pola = re.compile(rx)
    except re.error as e:
        die(f'REGEX_JALUR tidak sah: {e}')
    D, ada = buka(path), {}
    for f in D.berkas():
        for A in D.adegan(f):
            for x in A.labels():
                j = A.jalur(x.go)
                if not pola.search(j):
                    continue
                k, bx, by = bentuk(A, x)
                if k is None:
                    continue
                s = (j, x.kelas, x.ukuran, x.auto, x.mn, x.mx, round(k[0]), round(k[1]))
                ada.setdefault(s, []).append((A, x, k, bx, by))
    if not ada:
        die('tidak ada label yang jalurnya cocok')
    for s, L in ada.items():
        A, x, k, bx, by = L[0]
        fs = sorted({q[0].nama for q in L})
        print(f"{s[0]}  ({', '.join(fs[:3])}{' ...' if len(fs) > 3 else ''})")
        f = A.huruf(x)
        print(f"  {x.kelas}, ukuran {x.ukuran or f.bawaan:g}{f' auto {x.mn:g}-{x.mx:g}' if x.auto else ''}, kotak {k[0]:.0f}x"
              f"{k[1]:.0f}, {'membungkus' if x.bungkus else 'satu baris'}, {'dipotong' if x.potong else 'boleh luber'}")
        for t in teks:
            t = t.replace('\\n', '\n')
            H = Q.hitung(x, f, t, k[0], k[1])
            c = []
            if not by and terpotong(x, H, k[1]):
                c.append('TERPOTONG')
            elif not by and H['tinggi'] > k[1] * 1.08:
                c.append(f"lewat {H['tinggi'] - k[1]:.0f} ke bawah/atas")
            if not bx and not x.bungkus and H['lebar'] > k[0] * 1.02:
                c.append(f"lewat {H['lebar'] - k[0]:.0f} ke samping")
            if not bx and x.bungkus and H['kata'] > k[0] * 1.02:
                c.append('ada kata yang terpenggal')
            print(f"  {'; '.join(c) or 'muat'}: \"{satu(t)}\" -> {H['lebar']:.0f}x{H['tinggi']:.0f}, {H['baris']} baris, ukuran {H['ukuran']:g}")


# ---------------------------------------------------------------- atur

KUNCI_ATUR = ('ukuran', 'auto', 'luber', 'lebar', 'tinggi', 'geser', 'jarak_baris')


def angka(e, k, lo, hi):
    v = e[k]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        die(f"path_id {e['path_id']}: \"{k}\" tidak wajar: {v!r}")
    return float(v)


def tambal_label(b, x, e):
    b = bytearray(b)
    ui = x.kelas == 'Text'

    def tulis(p, v):
        struct.pack_into('<i' if ui else '<f', b, p, int(v) if ui else float(v))
    P = {'dasar': x.pos, 'auto': x.pos + 8, 'mn': x.pos + 12, 'mx': x.pos + 16} if ui else \
        {'dasar': x.pos, 'auto': x.pos + 12, 'mn': x.pos + 16, 'mx': x.pos + 20}
    if e.get('ukuran') is not None:
        z = angka(e, 'ukuran', 1, 2000)
        tulis(P['dasar'], z)
        if not ui:
            tulis(x.pos + 4, z)
        if x.auto:
            tulis(P['mx'], z)
            tulis(P['mn'], min(x.mn, z))
    if e.get('auto') is not None:
        a = e['auto']
        if not isinstance(a, list) or len(a) != 2 or not all(isinstance(v, (int, float)) for v in a) or not 1 <= a[0] <= a[1] <= 2000:
            die(f"path_id {e['path_id']}: \"auto\" harus [min, maks]")
        struct.pack_into('<i', b, P['auto'], 1)
        tulis(P['mn'], a[0])
        tulis(P['mx'], a[1])
        tulis(P['dasar'], a[1])
        struct.pack_into('<i', b, x.pos_bungkus, 0 if ui else 1)
        if ui:
            struct.pack_into('<i', b, x.pos_bungkus + 4, 0)
        else:
            tulis(x.pos + 4, a[1])
    if e.get('luber'):
        struct.pack_into('<i', b, x.pos_bungkus, 1 if ui else 0)
        struct.pack_into('<i', b, x.pos_bungkus + (4 if ui else 8), 1 if ui else 0)
    if e.get('jarak_baris') is not None:
        struct.pack_into('<f', b, x.off - 4 if ui else x.pos_bungkus - 16, angka(e, 'jarak_baris', -500, 500))
    return bytes(b)


def tambal_kotak(A, x, e):
    t = A.g2t[x.go]
    b = bytearray(Q.mentah(A.obj[t]))
    if A.obj[t].type.name != 'RectTransform':
        die(f"path_id {x.pid}: label ini tidak punya RectTransform")
    w, h, _, _, sx, sy = A.kotak(t)
    bapak = A.kotak(A.tr[t][1]) if A.tr[t][1] in A.tr else (0, 0, 0, 0, 1.0, 1.0)
    if A.tr[t][1] in A.tr and A.tr[A.tr[t][1]][0] in A.tata:
        print(f'  [CEK] {A.jalur(x.go)}: induknya LayoutGroup, posisi/ukuran kotak bisa ditimpa game')
    if A.anak.get(t):
        print(f'  [CEK] {A.jalur(x.go)}: label ini punya anak yang ikut bergeser')
    p = len(b) - 40
    v = list(struct.unpack_from('<10f', b, p))
    ox, oy = sx / bapak[4] if bapak[4] else 1.0, sy / bapak[5] if bapak[5] else 1.0
    fx, fy = (0.0, 0.5, 1.0)[x.hal], (1.0, 0.5, 0.0)[x.val]          # sisi yang tetap di tempat = sisi perataannya
    if e.get('lebar') is not None:
        n = angka(e, 'lebar', 1, 100000)
        v[4] += (v[8] - fx) * (n - w) * ox
        v[6] += n - w
    if e.get('tinggi') is not None:
        n = angka(e, 'tinggi', 1, 100000)
        v[5] += (v[9] - fy) * (n - h) * oy
        v[7] += n - h
    if e.get('geser') is not None:
        g = e['geser']
        if not isinstance(g, list) or len(g) != 2 or not all(isinstance(q, (int, float)) and abs(q) < 100000 for q in g):
            die(f"path_id {x.pid}: \"geser\" harus [dx, dy]")
        v[4] += g[0]
        v[5] += g[1]
    struct.pack_into('<10f', b, p, *v)
    return t, bytes(b)


def cmd_atur(path, peta, outd, pakai, asli=None):
    E = read_json(peta)
    if not isinstance(E, list):
        die('PETA harus berupa daftar entri')
    per, gabung, lewati = {}, {}, set()
    for e in E:
        if not isinstance(e, dict) or not isinstance(e.get('path_id'), int) or not e.get('file'):
            die(f'tiap entri PETA harus punya "file" dan "path_id": {str(e)[:80]}')
        if pakai and e.get('ukuran') is None and e.get('saran'):
            if e.get('font_pasti', True):
                e['ukuran'] = e['saran']
            else:
                lewati.add((e['file'], e['path_id']))
        if any(e.get(k) not in (None, False) for k in KUNCI_ATUR):
            k = (check_rel(e['file']), e['path_id'])
            isi, lalu = {q: e[q] for q in KUNCI_ATUR if e.get(q) not in (None, False)}, gabung.get(k, {}).get('ukuran')
            if isi.get('ukuran') and lalu:                                       # satu label, beberapa temuan
                isi['ukuran'] = min(lalu, isi['ukuran'])
            gabung.setdefault(k, {'path_id': e['path_id']}).update(isi)
    for (f, pid), e in gabung.items():
        per.setdefault(f, []).append(e)
    if lewati:
        print(f'[CEK] {len(lewati)} saran dilewati karena lebar hurufnya hanya perkiraan. Isi "ukuran" sendiri kalau memang perlu.')
    if not per:
        die('tidak ada entri yang diisi (ukuran/auto/luber/lebar/tinggi/geser/jarak_baris)')
    D = buka(path, asli, wajib_isi=False)                                        # folder mod boleh belum berisi level
    src0 = Path(path)
    od = out_dir(outd, not_inside=[src0 if src0.is_dir() else None, asli])
    if src0.is_file():
        tugas = [(src0, od / src0.name, per)]                                    # satu file; bundle bisa berisi beberapa bagian
    else:
        per_file = {}
        for f, L in per.items():
            calon = [(d / n, od / n) for n in (f, 'data.unity3d') for d in (D.folder, D.cadangan) if d]
            src = next((c for c in calon if c[0].is_file()), None)
            if src is None:
                die(f'{f}: tidak ada di {src0}' + (
                    '' if asli else '. Kalau file itu belum pernah diubah, tambahkan --asli FOLDER_DATA_ASLI'))
            per_file.setdefault(src, {})[f] = L
        tugas = [(s, t, isi) for (s, t), isi in per_file.items()]
    for src, dst, isi in tugas:
        guard_not_same(src, dst)
        S, ubah = {A.nama: A for A in D.adegan(src)}, {}
        for f, L in isi.items():
            A = S.get(f) or S.get(Path(f).name)
            if A is None:
                die(f"{f}: tidak ada di {src} (isinya: {', '.join(sorted(S))[:200]})")
            lab, u = {x.pid: x for x in A.labels()}, ubah.setdefault(A.nama, {})
            for e in L:
                x = lab.get(e['path_id'])
                if x is None:
                    die(f"{f}: path_id {e['path_id']} bukan UI Text / TextMeshPro")
                b = tambal_label(Q.mentah(A.obj[x.pid]), x, e)
                if b != Q.mentah(A.obj[x.pid]):
                    u[x.pid] = b
                if any(e.get(k) is not None for k in ('lebar', 'tinggi', 'geser')):
                    t, b = tambal_kotak(A, x, e)
                    u[t] = b
        with open(src, 'rb') as fh:
            wadah = fh.read(5) == b'Unity'
        if not wadah:                                                        # .assets / level: tambal byte di tempat
            data = bytearray(src.read_bytes())
            for nm, u in ubah.items():
                for pid, b in u.items():
                    o = S[nm].obj[pid]
                    if len(b) != o.byte_size or bytes(data[o.byte_start:o.byte_start + o.byte_size]) != Q.mentah(o):
                        die(f'{nm}: letak objek {pid} tidak cocok')
                    data[o.byte_start:o.byte_start + o.byte_size] = b
            atomic_write(dst, bytes(data))
        else:                                                                # bundle: disusun ulang
            env = U.load(src)
            SF = D.serial(env, src)
            for nm, u in ubah.items():
                for pid, b in u.items():
                    SF[nm].objects[pid].set_raw_data(b)
            U.save(env, src, dst)
        B = D.serial(U.load(dst), src)
        beda = [(nm, pid) for nm, A in S.items() for pid, o in A.obj.items()
                if nm not in B or pid not in B[nm].objects
                or Q.mentah(B[nm].objects[pid]) != ubah.get(nm, {}).get(pid, Q.mentah(o))]
        if beda:
            os.unlink(dst)
            die(f'{src.name}: verifikasi gagal pada {beda[:5]}, tidak ada file yang ditulis')
        print(f'{src.name}: {sum(map(len, isi.values()))} label diatur -> {dst} (VERIFIKASI OK, objek lain identik)')


def main():
    a = sys.argv[1:]

    def ambil(nama, banyak=False):
        out = []
        while nama in a:
            k = a.index(nama)
            n = k + 1
            while n < len(a) and not a[n].startswith('--'):
                n += 1
                if not banyak:
                    break
            if n == k + 1:
                die(f'{nama} butuh nilai')
            out += a[k + 1:n]
            del a[k:n]
        return out if banyak else (out[-1] if out else None)

    def ada(nama):
        if nama in a:
            a.remove(nama)
            return True
        return False
    if len(a) >= 1 and a[0] == 'uji':
        if len(a) < 4:
            die(__doc__)
        return cmd_uji(a[1], a[2], a[3:])
    mod, teks, out, bahasa, asli = ambil('--mod'), ambil('--teks', True), ambil('--out'), ambil('--bahasa'), ambil('--asli')
    semua, pakai = ada('--semua'), ada('--pakai-saran')
    if len(a) == 3 and a[0] == 'daftar':
        cmd_daftar(a[1], a[2])
    elif len(a) == 2 and a[0] == 'cek':
        cmd_cek(a[1], mod, teks, out, semua, bahasa)
    elif len(a) == 4 and a[0] == 'atur':
        cmd_atur(a[1], a[2], a[3], pakai, asli)
    else:
        die(__doc__)


if __name__ == '__main__':
    run(main)
