# -*- coding: utf-8 -*-
"""Tekstur game Stingray/Bitsquid (terverifikasi di tingkat berkas: Helldivers 2): daftar, ambil jadi PNG, pasang lewat patch.

Pemakaian:
  python3 -I stingray_tekstur.py list   DATA [--min 96]
      Daftar tekstur 2D berwarna/abu-abu: id, ukuran, format, paket.
  python3 -I stingray_tekstur.py ambil  DATA FOLDER_PNG [--id ID,ID,...] [--maks 512] [--min 96]
      Simpan tekstur sebagai <id>.png. --maks membatasi sisi terpanjang (cepat, untuk survei/OCR).
      Untuk diedit lalu dipasang, ambil TANPA --maks supaya ukurannya penuh.
  python3 -I stingray_tekstur.py pasang DATA FOLDER_PNG FOLDER_KELUARAN [--gabung FILE.patch_N] [--nomor N]
      Pasang semua <id>.png (ukuran harus sama dengan aslinya) ke satu patch. --gabung menyertakan isi patch
      lain (misalnya patch teks) supaya pemain cukup memasang satu patch.

DATA = folder game atau folder "data" di dalamnya. File game tidak pernah diubah.
Saluran alfa ikut disimpan di PNG; banyak tekstur memakai alfa sebagai topeng, jadi jangan dibuang.
"""
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stingray_util as SU  # noqa: E402
from common import Bahaya, atomic_write, die, out_dir, run  # noqa: E402

KEPALA = 192 + 148            # info mip + header DDS (dengan DX10)
BLOK = {71: 8, 72: 8, 77: 16, 78: 16, 80: 8, 83: 16, 98: 16, 99: 16}
POLOS = {28: 4, 29: 4, 87: 4, 61: 1}
NAMA = {71: 'BC1', 72: 'BC1s', 77: 'BC3', 78: 'BC3s', 80: 'BC4', 83: 'BC5', 98: 'BC7', 99: 'BC7s', 28: 'RGBA8',
        29: 'RGBA8s', 87: 'BGRA8', 61: 'R8'}
BERWARNA = (28, 29, 61, 71, 72, 77, 78, 80, 87, 98, 99)


class Tex:
    def __init__(self, paket, e, kepala):
        if len(kepala) != KEPALA or kepala[192:196] != b'DDS ' or kepala[276:280] != b'DX10':
            raise Bahaya(f'header tekstur {e.id} tidak dikenal')
        self.paket, self.e, self.kepala = paket, e, kepala
        self.h, self.w = struct.unpack_from('<II', kepala, 204)
        self.mip = max(1, struct.unpack_from('<I', kepala, 220)[0])
        self.fmt, self.dim, self.misc, self.larik = struct.unpack_from('<IIII', kepala, 320)

    def polos2d(self):
        return self.dim == 3 and self.larik == 1 and not self.misc & 4

    def ukuran_mip(self, i):
        w, h = max(1, self.w >> i), max(1, self.h >> i)
        if self.fmt in BLOK:
            return w, h, ((w + 3) // 4) * ((h + 3) // 4) * BLOK[self.fmt]
        return w, h, w * h * POLOS[self.fmt]


def semua(data):
    """{id: Tex} untuk semua tekstur (id yang muncul di banyak paket cukup sekali)."""
    out = {}
    for p in data.nama():
        _, toc = SU.baca_toc(lambda o, n, p=p: data.baca(p, o, n))
        for e in toc:
            if e.tipe == SU.TIPE_TEKSTUR and e.id not in out and e.n == KEPALA:
                try:
                    out[e.id] = Tex(p, e, data.baca(p, e.toc, e.n))
                except Bahaya:
                    pass
    return out


def buka(b, w, h, fmt):
    """Byte mip -> larik RGBA."""
    import numpy as np
    if fmt in POLOS:
        a = np.frombuffer(b, np.uint8)
        if fmt == 61:
            a = a.reshape(h, w)
            return np.dstack([a, a, a, np.full_like(a, 255)])
        a = a.reshape(h, w, 4)
        return a[..., [2, 1, 0, 3]].copy() if fmt == 87 else a.copy()
    import texture2ddecoder as td
    f = {71: td.decode_bc1, 72: td.decode_bc1, 77: td.decode_bc3, 78: td.decode_bc3, 80: td.decode_bc4,
         83: td.decode_bc5, 98: td.decode_bc7, 99: td.decode_bc7}[fmt]
    W, H = max(4, (w + 3) // 4 * 4), max(4, (h + 3) // 4 * 4)
    a = np.frombuffer(f(b, W, H), np.uint8).reshape(H, W, 4)[:h, :w, [2, 1, 0, 3]].copy()
    if fmt == 80:
        a[..., 1] = a[..., 2] = a[..., 0]
    return a


def kemas(a, fmt):
    """Larik RGBA -> byte mip."""
    import numpy as np
    h, w = a.shape[:2]
    if fmt in POLOS:
        return (a[..., 0] if fmt == 61 else a[..., [2, 1, 0, 3]] if fmt == 87 else a).tobytes()
    import etcpak
    if h % 4 or w % 4:
        a = np.pad(a, ((0, -h % 4), (0, -w % 4), (0, 0)), mode='edge')
        h, w = a.shape[:2]
    a = np.ascontiguousarray(a)
    if fmt in (71, 72):
        return etcpak.compress_bc1(a.tobytes(), w, h)
    if fmt in (77, 78):
        return etcpak.compress_bc3(a.tobytes(), w, h)
    if fmt == 80:
        return etcpak.compress_bc4(a.tobytes(), w, h)
    if fmt in (98, 99):
        return etcpak.compress_bc7(a.tobytes(), w, h)
    raise Bahaya(f'format {fmt} belum bisa ditulis')


def ambil_gambar(data, t, maks=0):
    o, i = 0, 0
    while maks and max(t.w >> i, t.h >> i) > maks and i < t.mip - 1:
        o += t.ukuran_mip(i)[2]
        i += 1
    w, h, n = t.ukuran_mip(i)
    e = t.e
    if e.n_stream >= o + n:
        b = data.baca(t.paket + '.stream', e.stream + o, n)
    elif e.n_gpu >= o + n:
        b = data.baca(t.paket + '.gpu_resources', e.gpu + o, n)
    else:
        raise Bahaya(f'data mip {i} tekstur {e.id} tidak ada')
    return buka(b, w, h, t.fmt)


def psnr(a, b):
    import numpy as np
    m = float(((a.astype(np.float32) - b.astype(np.float32)) ** 2).mean())
    return 99.0 if m == 0 else 10 * float(np.log10(65025 / m))


def cmd_pasang(data, folder, out, gabung, nomor):
    import numpy as np
    from PIL import Image
    png = {int(p.stem): p for p in Path(folder).glob('*.png') if p.stem.isdigit()}
    if not png:
        die(f'tidak ada <id>.png di {folder}')
    T = semua(data)
    asing = [i for i in png if i not in T]
    if asing:
        die(f'id tekstur tidak ada di game: {asing[:5]}')
    isi, hdr, paket = [], None, None
    if gabung:
        paket = Path(gabung).name.split('.patch_')[0]
        d = Path(gabung).read_bytes()
        hdr, toc = SU.baca_toc(lambda o, n: d[o:o + n])
        for e in toc:
            if e.n_stream or e.n_gpu:
                die('--gabung hanya untuk patch yang semua datanya ada di file utama (mis. patch teks)')
            isi.append((e.id, e.tipe, d[e.toc:e.toc + e.n], b'', b''))
    for i, p in sorted(png.items()):
        t = T[i]
        if not t.polos2d() or t.fmt not in BERWARNA:
            die(f'{p.name}: jenis tekstur ini belum bisa dipasang (format {t.fmt}, larik {t.larik})')
        a = np.array(Image.open(p).convert('RGBA'))
        if a.shape[:2] != (t.h, t.w):
            die(f'{p.name}: ukuran {a.shape[1]}x{a.shape[0]}, seharusnya {t.w}x{t.h}')
        badan, x = [], a
        for m in range(t.mip):
            w, h, n = t.ukuran_mip(m)
            if m:
                x = np.array(Image.fromarray(x).resize((w, h), Image.BOX))
            b = kemas(x, t.fmt)
            if len(b) != n:
                raise Bahaya(f'{p.name}: ukuran mip {m} salah ({len(b)} vs {n})')
            badan.append(b)
        lihat = buka(badan[0], t.w, t.h, t.fmt)
        k = {71: 3, 72: 3, 61: 1, 80: 1}.get(t.fmt, 4)
        mutu = psnr(a[..., :k], lihat[..., :k])
        print(f'{i}: {t.w}x{t.h} {NAMA[t.fmt]} {t.mip} mip, PSNR {mutu:.1f} dB' + ('  <-- RENDAH, cek' if mutu < 28 else ''))
        # Info mip dikosongkan (tanpa .stream): seluruh rantai mip ditaruh di .gpu_resources.
        toc = t.kepala[:4] + struct.pack('<II', 0, 0xFFFFFFFF) + bytes(180) + t.kepala[192:]
        isi.append((i, SU.TIPE_TEKSTUR, toc, b'', b''.join(badan)))
        paket = paket or t.paket
        hdr = hdr or data.baca(t.paket, 0, 72)
    out_dir(out, not_inside=(data.dir,))
    f, st, gp = SU.bangun_patch(hdr, isi)
    dasar = Path(out) / f'{paket}.patch_{nomor}'
    for akhiran, b in (('', f), ('.gpu_resources', gp), ('.stream', st)):
        atomic_write(str(dasar) + akhiran, b)
        print(f'{dasar.name}{akhiran}: {len(b)} byte')
    # baca ulang dari file jadi
    _, toc = SU.baca_toc(lambda o, n: f[o:o + n])
    if len(toc) != len(isi):
        raise Bahaya('jumlah entri patch salah')
    for e in toc:
        if e.tipe == SU.TIPE_TEKSTUR:
            t = Tex(paket, e, f[e.toc:e.toc + e.n])
            if e.n_gpu != sum(t.ukuran_mip(m)[2] for m in range(t.mip)) or e.gpu + e.n_gpu > len(gp):
                raise Bahaya(f'data tekstur {e.id} di patch tidak lengkap')
    print(f'VERIFIKASI OK: {len(png)} tekstur, {len(toc)} entri')


def main():
    a = sys.argv[1:]
    op = {}
    for k in ('--min', '--maks', '--id', '--gabung', '--nomor'):
        if k in a:
            i = a.index(k)
            if i + 1 >= len(a):
                die(f'{k} butuh nilai')
            op[k] = a[i + 1]
            del a[i:i + 2]
    if len(a) < 2:
        die(__doc__)
    data = SU.Data(a[1])
    mn, mk = int(op.get('--min', 96)), int(op.get('--maks', 0))
    if a[0] == 'pasang' and len(a) == 4:
        return cmd_pasang(data, a[2], a[3], op.get('--gabung'), int(op.get('--nomor', 0)))
    if a[0] not in ('list', 'ambil') or len(a) != (2 if a[0] == 'list' else 3):
        die(__doc__)
    T = semua(data)
    if '--id' in op:
        pilih = [int(x) for x in op['--id'].split(',') if x]
        salah = [i for i in pilih if i not in T]
        if salah:
            die(f'id tidak ditemukan: {salah[:5]}')
    else:
        pilih = [i for i, t in T.items() if t.polos2d() and t.fmt in BERWARNA and t.w >= mn and t.h >= min(mn, 32)]
    if a[0] == 'list':
        for i in sorted(pilih, key=lambda i: (T[i].paket, i)):
            t = T[i]
            print(f'{i:>20}  {t.w}x{t.h}  {NAMA.get(t.fmt, t.fmt)}  {t.mip} mip  {t.paket}')
        print(f'{len(pilih)} dari {len(T)} tekstur')
        return
    from PIL import Image
    out = out_dir(a[2], not_inside=(data.dir,))
    gagal = 0
    for i in sorted(pilih, key=lambda i: (T[i].paket, T[i].e.stream)):
        p = out / f'{i}.png'
        if p.exists():
            continue
        try:
            Image.fromarray(ambil_gambar(data, T[i], mk)).save(p, compress_level=1)
        except (Bahaya, KeyError) as e:
            gagal += 1
            print(f'[LEWAT] {i}: {e}')
    print(f'{len(pilih) - gagal} PNG di {out}, {gagal} dilewati')


if __name__ == '__main__':
    run(main)
