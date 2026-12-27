# -*- coding: utf-8 -*-
"""Diagnosa penandatanganan (signing) game Unreal: file .sig di samping .pak, dan flag
"signed" di IoStore (.utoc). Membantu modder tahu LEBIH DULU apakah mod akan termuat,
sebelum capek mengedit container.

Perintah:
  info  FILE.sig
        Baca FPakSignatureFile: versi, ukuran tanda tangan RSA (-> ukuran kunci),
        algoritma hash chunk, jumlah chunk. Kalau ada .pak/.ucas sekandung, cek apakah
        tabel hash chunk cocok dengan file itu (menandatangani file ini apa adanya / basi).
  cek   FOLDER_GAME
        Telusuri semua container, laporkan mana yang bertanda tangan, dan beri
        "pohon keputusan": aman diedit in-place, atau perlu diuji, atau butuh kunci developer.
  tabel FILE.sig TARGET.pak OUT.sig  --saya-paham-batasnya
        Hitung ULANG hanya TABEL HASH CHUNK dari TARGET (hasil editan), lalu tulis .sig baru.
        Magic/versi/tanda tangan RSA lama dipertahankan apa adanya.

BATAS YANG TIDAK DILEWATI SKILL INI (sengaja):
  - Tidak menambal (patch) file .exe/.dll untuk mematikan pemeriksaan tanda tangan.
  - Tidak mengganti public key yang ditanam di game dengan kunci sendiri.
  - Tidak mencari, menebak, atau membuat private key / AES key.
Tanda tangan master pada .sig ditandatangani RSA dengan PRIVATE KEY developer. Tanpa kunci itu,
tidak ada cara membuat .sig yang lolos pada game yang BENAR-BENAR menegakkan signing. Perintah
"tabel" hanya menyamakan tabel hash chunk (tanpa kunci), jadi hanya berguna pada game yang
TIDAK menegakkan tanda tangan RSA. Ini dinyatakan apa adanya, bukan jalan pintas proteksi.
File game asli tidak pernah diubah; hasil ditulis ke file keluaran terpisah.
"""
import hashlib
import os
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Bahaya, atomic_write, die, guard_not_same, run  # noqa: E402
import unreal_util as UU  # noqa: E402

PAK_SIG_MAGIC = 0x73832DFA   # FPakSignatureFile::Magic
SIGN_CHUNK = 64 * 1024       # FPakInfo::MaxChunkDataSize: ukuran chunk yang ditandatangani
RSA_BYTES = {64: 512, 128: 1024, 256: 2048, 384: 3072, 512: 4096}  # byte -> bit kunci


class SigError(Exception):
    pass


def parse_sig(data):
    """Parse FPakSignatureFile. Kembalikan dict. Toleran terhadap variasi versi: validasi
    lewat struktur (ukuran RSA wajar + tabel hash pas), bukan cuma magic."""
    if len(data) < 16:
        raise SigError('file .sig terlalu pendek')
    magic, version = struct.unpack_from('<II', data, 0)
    p = 8
    enc_len, = struct.unpack_from('<i', data, p)
    legacy = False
    if not (0 < enc_len <= 4096):
        # format sangat lama: FEncryptedSignature berukuran tetap (TEncryptionInt). Coba tebak.
        legacy = True
        for cand in (256, 512, 128, 64):
            if _fits(data, 8, cand):
                enc_len = cand
                p = 8
                enc = data[p:p + enc_len]
                p += enc_len
                break
        else:
            raise SigError('struktur .sig tidak dikenali (ukuran tanda tangan tidak wajar)')
    else:
        p += 4
        enc = data[p:p + enc_len]
        p += enc_len
    count_off = p
    nchunks, = struct.unpack_from('<i', data, p)
    p += 4
    rest = len(data) - p
    if nchunks < 0 or nchunks > (1 << 26):
        raise SigError('jumlah chunk pada .sig tidak wajar')
    if rest == nchunks * 20:
        hashlen, algo = 20, 'sha1'
    elif rest == nchunks * 4:
        hashlen, algo = 4, 'crc32'
    else:
        raise SigError(f'tabel hash chunk tidak pas ({rest} byte untuk {nchunks} chunk)')
    hashes = [data[p + i * hashlen:p + (i + 1) * hashlen] for i in range(nchunks)]
    return dict(magic=magic, magic_ok=(magic == PAK_SIG_MAGIC), version=version, legacy=legacy,
                enc=enc, enc_len=enc_len, count_off=count_off, hashes_off=p,
                hashlen=hashlen, algo=algo, nchunks=nchunks, hashes=hashes)


def _fits(data, start, enc_len):
    p = start + enc_len
    if p + 4 > len(data):
        return False
    n, = struct.unpack_from('<i', data, p)
    rest = len(data) - (p + 4)
    return n >= 0 and (rest == n * 20 or rest == n * 4)


def _chunk_hashes(path, algo):
    """Hitung hash setiap chunk 64KB dari sebuah file (seluruh isi file, apa adanya)."""
    out = []
    with open(path, 'rb') as f:
        while True:
            b = f.read(SIGN_CHUNK)
            if not b:
                break
            if algo == 'sha1':
                out.append(hashlib.sha1(b).digest())
            else:
                out.append(struct.pack('<I', zlib.crc32(b) & 0xFFFFFFFF))
    return out


def _sibling(sig_path):
    """File yang ditandatangani oleh .sig ini (stem sama): .pak atau .ucas."""
    base = sig_path[:-4] if sig_path.lower().endswith('.sig') else sig_path
    for ext in ('.pak', '.ucas', '.utoc'):
        if os.path.exists(base + ext):
            return base + ext
    return None


def _compare(sig, target):
    """Bandingkan tabel hash .sig dengan hash yang dihitung ulang dari target."""
    got = _chunk_hashes(target, sig['algo'])
    if len(got) != sig['nchunks']:
        return f'jumlah chunk beda (.sig {sig["nchunks"]}, file {len(got)}): .sig untuk versi file lain'
    bad = sum(1 for a, b in zip(sig['hashes'], got) if a != b)
    if bad == 0:
        return 'COCOK: .sig menandatangani file ini persis apa adanya (belum/ tidak diubah)'
    return f'TIDAK COCOK: {bad}/{len(got)} chunk berbeda (file sudah diubah / .sig basi)'


def cmd_info(sig_path):
    data = Path(sig_path).read_bytes()
    try:
        s = parse_sig(data)
    except SigError as e:
        die(str(e))
    bits = RSA_BYTES.get(s['enc_len'], '?')
    print(f'{os.path.basename(sig_path)}')
    print(f'  magic         : 0x{s["magic"]:08X} ({"dikenal" if s["magic_ok"] else "TIDAK dikenal"})')
    print(f'  versi         : {s["version"]}' + ('  (format lama)' if s['legacy'] else ''))
    print(f'  tanda tangan  : {s["enc_len"]} byte (RSA ~{bits} bit) -- master, ditandatangani private key developer')
    print(f'  hash chunk    : {s["algo"]}, {s["nchunks"]} chunk @ {SIGN_CHUNK // 1024} KB '
          f'(menandatangani ~{UU.human(s["nchunks"] * SIGN_CHUNK)} data)')
    sib = _sibling(sig_path)
    if sib:
        print(f'  file sekandung: {os.path.basename(sib)} -> {_compare(s, sib)}')
    else:
        print('  file sekandung: tidak ditemukan (.pak/.ucas dengan nama sama)')
    print('  catatan       : mengubah file yang ditandatangani -> hash chunk tak lagi cocok.')
    print('                  Pada game yang MENEGAKKAN signing, perlu .sig baru yang ditandatangani')
    print('                  private key developer (tidak dimiliki modder). Skill ini tidak menambal exe.')


def _ini_hints(root):
    """Petunjuk mount/patch dari file .ini yang mungkin ikut terpaket (sering tidak ada di rilis)."""
    hints = []
    for ini in list(root.rglob('*.ini'))[:200]:
        try:
            t = ini.read_text('utf-8', 'ignore')
        except OSError:
            continue
        low = t.lower()
        if 'benablepaksigning' in low:
            for line in t.splitlines():
                if 'bEnablePakSigning'.lower() in line.lower():
                    hints.append(f'{ini.name}: {line.strip()}')
        for key in ('bAllowPatchFiles', 'PakOrderFileExtensions', 'bExcludeMountLocalContent',
                    'bPakUsesPatchMechanism'):
            if key.lower() in low:
                hints.append(f'{ini.name}: menyebut {key}')
    return hints


def cmd_cek(folder):
    root = Path(folder)
    if not root.is_dir():
        die(f'bukan folder: {folder}')
    files = [p for p in root.rglob('*') if p.is_file() and not p.is_symlink()]
    sigs = [p for p in files if p.suffix.lower() == '.sig']
    paks = [p for p in files if p.suffix.lower() == '.pak']
    tocs = [p for p in files if p.suffix.lower() == '.utoc']
    global_signed = False
    toc_rows = []
    for t in sorted(tocs):
        try:
            toc = UU.Toc(str(t))
            toc_rows.append((t, toc.signed))
            if t.name.lower() == 'global.utoc' and toc.signed:
                global_signed = True
        except UU.UnrealError as e:
            toc_rows.append((t, f'? ({e})'))

    print('== PENANDATANGANAN (SIGNING) ==')
    print(f'file .sig: {len(sigs)} | .pak: {len(paks)} | .utoc: {len(tocs)} '
          f'| global.utoc signed: {global_signed}')
    any_signed = bool(sigs) or global_signed or any(s is True for _, s in toc_rows)

    for sp in sorted(sigs)[:20]:
        try:
            s = parse_sig(sp.read_bytes())
        except SigError as e:
            print(f'  {sp.name}: tidak terbaca ({e})')
            continue
        sib = _sibling(str(sp))
        verdict = _compare(s, sib) if sib else 'tidak ada file sekandung'
        print(f'  {sp.name}: {s["algo"]}, {s["nchunks"]} chunk, RSA {s["enc_len"]}B -> {verdict}')
    for t, signed in sorted(toc_rows, key=lambda r: r[0].name)[:20]:
        if t.name.lower() == 'global.utoc' or signed:
            print(f'  {t.name}: signed={signed}')

    hints = _ini_hints(root)
    if hints:
        print('  petunjuk .ini:')
        for h in hints[:12]:
            print(f'    {h}')

    print('\n== POHON KEPUTUSAN ==')
    if not any_signed:
        print('  Tidak ada tanda tangan. Edit in-place (unreal_iostore.py patch) atau patch-container')
        print('  seperti biasa. Kalau _P.pak diabaikan, edit langsung di container asli.')
        return
    print('  Container INI ditandatangani. Apakah signing DITEGAKKAN tidak bisa dipastikan dari file')
    print('  saja (tergantung exe/runtime). Cara pasti, lakukan sekali:')
    print('   1. Buat satu mod kecil (mis. satu teks) dengan unreal_iostore.py patch (pakai')
    print('      flag --signed-eksperimen kalau container-nya signed), lalu timpa & jalankan game.')
    print('   2. Kalau game TERMUAT normal -> signing TIDAK ditegakkan. Lanjutkan:')
    print('        - edit in-place container asli, dan')
    print('        - samakan tabel hash .sig dengan file hasil: unreal_sig.py tabel.')
    print('   3. Kalau game MENOLAK (crash/menu signature error) -> signing DITEGAKKAN.')
    print('        - .sig valid butuh PRIVATE KEY developer, yang tidak dimiliki modder.')
    print('        - Skill ini TIDAK menambal exe, TIDAK mengganti public key, TIDAK mencari key.')
    print('        - Opsi sah yang tersisa: minta dukungan bahasa resmi ke pembuat game, atau')
    print('          lokalisasi hanya bagian yang tidak ditandatangani (mis. teks di luar pak).')
    if global_signed:
        print('  CATATAN: global.utoc ikut ditandatangani -> peluang signing ditegakkan lebih besar.')


def cmd_tabel(sig_path, target, out_path, paham):
    if not paham:
        die('perintah "tabel" hanya menyamakan tabel hash chunk, TIDAK membuat tanda tangan RSA yang\n'
            '       valid, jadi tidak akan lolos pada game yang menegakkan signing. Kalau Anda paham ini\n'
            '       dan game Anda TIDAK menegakkan signing, ulangi dengan: --saya-paham-batasnya')
    data = Path(sig_path).read_bytes()
    try:
        s = parse_sig(data)
    except SigError as e:
        die(str(e))
    guard_not_same(sig_path, out_path)
    if Path(target).suffix.lower() == '.sig':
        die('TARGET harus file yang ditandatangani (.pak/.ucas), bukan .sig')
    new_hashes = _chunk_hashes(target, s['algo'])
    head = data[:s['count_off']]          # magic + versi + tanda tangan RSA lama (dipertahankan)
    body = struct.pack('<i', len(new_hashes)) + b''.join(new_hashes)
    out = head + body
    # round-trip: hasil harus bisa diparse ulang dan tabelnya sesuai target
    chk = parse_sig(out)
    assert chk['nchunks'] == len(new_hashes) and chk['hashes'] == new_hashes, 'round-trip gagal'
    atomic_write(out_path, out)
    print(f'Ditulis {out_path}: {len(new_hashes)} hash {s["algo"]} dari {os.path.basename(target)}.')
    print('Tanda tangan RSA master DIPERTAHANKAN dari .sig lama (tidak bisa dibuat ulang tanpa')
    print('private key developer), jadi ini HANYA termuat pada game yang tidak menegakkan signing.')
    print('Uji di game. Kalau ditolak, berarti signing ditegakkan dan ini memang tidak bisa dilewati.')


def main():
    a = sys.argv[1:]
    paham = '--saya-paham-batasnya' in a
    a = [x for x in a if x != '--saya-paham-batasnya']
    try:
        if len(a) == 2 and a[0] == 'info':
            cmd_info(a[1])
        elif len(a) == 2 and a[0] == 'cek':
            cmd_cek(a[1])
        elif len(a) == 4 and a[0] == 'tabel':
            cmd_tabel(a[1], a[2], a[3], paham)
        else:
            die(__doc__)
    except (UU.UnrealError, Bahaya) as e:
        die(str(e))


if __name__ == '__main__':
    run(main)
