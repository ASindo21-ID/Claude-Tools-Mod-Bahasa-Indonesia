# -*- coding: utf-8 -*-
"""CONTOH (bukan alat siap pakai): membaca & menulis tabel teks KHUSUS di paket Zen UE5.

Banyak game Unreal tidak memakai .locres, tetapi menyimpan teks di DataAsset/DataTable buatan
sendiri. Formatnya beda-beda tiap game, jadi Claude perlu menganalisis byte-nya dulu
(lihat references/unreal.md bagian "Tabel teks khusus"). File ini adalah contoh nyata dari
Drunken Goddess Reflux (plugin "LocalizeSystem", UE 5.8, properti unversioned):

  body export:
    u16 0x0501                      penanda properti (unversioned)
    TArray<FString> bahasa          ["ja", "en", "zh-hans", ...]
    TArray<Baris>                   tiap baris: u16 0x0500, FString key, TArray<FString> teks (1 per bahasa)
    4 byte sisa
  setelah body: 4 byte tag paket (C1 83 2A 9E)

Cara pakai pola ini untuk game lain:
1. Ambil paketnya (unreal_iostore.py ambil ... --cari NamaTabel).
2. Lihat hexdump body export (mulai di HeaderSize, lihat unreal_util.zen_exports).
3. Sesuaikan parse()/build() dengan struktur yang terlihat. WAJIB uji: build() tanpa perubahan
   harus menghasilkan byte yang IDENTIK dengan aslinya sebelum menulis terjemahan.
4. Setelah body berubah panjang, CookedSerialSize export ikut diperbarui (dan CookedSerialOffset
   export sesudahnya digeser bila paket punya lebih dari satu export).
5. Taruh paket hasil di FOLDER_GANTI lalu jalankan unreal_iostore.py patch.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import unreal_util as UU  # noqa: E402


class TabelLocalizeSystem:
    def __init__(self, data):
        self.d = data
        self.hs, self.em, ex = UU.zen_exports(data)
        if len(ex) != 1 or ex[0][0] != 0:
            raise UU.UnrealError('contoh ini hanya untuk paket dengan satu export')
        self.size = ex[0][1]
        body = data[self.hs:self.hs + self.size]
        self.tail = data[self.hs + self.size:]
        r = UU.Reader(body)
        self.h0 = r.u('H')
        if self.h0 != 0x0501:
            raise UU.UnrealError('bukan format LocalizeSystem')
        self.langs = [r.fstr() for _ in range(r.u('i'))]
        self.rows = []
        for _ in range(r.u('i')):
            if r.u('H') != 0x0500:
                raise UU.UnrealError('penanda baris tidak cocok')
            key = r.fstr()
            self.rows.append([key, [r.fstr() for _ in range(r.u('i'))]])
        self.rest = body[r.p:]

    def build(self):
        o = bytearray(struct.pack('<H', self.h0))
        o += struct.pack('<i', len(self.langs)) + b''.join(UU.fstring_bytes(x) for x in self.langs)
        o += struct.pack('<i', len(self.rows))
        for key, texts in self.rows:
            o += struct.pack('<H', 0x0500) + UU.fstring_bytes(key) + struct.pack('<i', len(texts))
            o += b''.join(UU.fstring_bytes(t) for t in texts)
        o += self.rest
        hdr = bytearray(self.d[:self.hs])
        struct.pack_into('<Q', hdr, self.em + 8, len(o))  # CookedSerialSize
        return bytes(hdr) + bytes(o) + self.tail


if __name__ == '__main__':
    # Uji round-trip: python3 contoh_tabel_zen_unreal.py PAKET.uasset
    d = open(sys.argv[1], 'rb').read()
    t = TabelLocalizeSystem(d)
    print(f'{len(t.rows)} baris, bahasa: {t.langs}')
    print('round-trip identik:', t.build() == d)
