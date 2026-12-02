"""Read files out of the Kingdom Hearts II (PS2) KH2.IDX / KH2.IMG inside the ISO, read only."""
import struct, zlib

ISO = r'C:\adventure-melee\extract\kh2_iso\Kingdom Hearts II (USA).iso'
IDX_LBA, IDX_SIZE, IMG_LBA = 1868, 78804, 2226
_R8 = bytes(int(f'{b:08b}'[::-1], 2) for b in range(256))


def hash32(name):
    c = zlib.crc32(name.encode('ascii').translate(_R8)) & 0xFFFFFFFF      # reflected CRC of bit-reversed bytes
    return int(f'{c:032b}'[::-1], 2)                                        # = non-reflected CRC-32/MPEG-2 style with xorout


def hash16(name):
    c = 0xFFFF
    for b in name.encode('ascii'):
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return ~c & 0xFFFF


def entries():
    with open(ISO, 'rb') as f:
        f.seek(IDX_LBA * 2048); d = f.read(IDX_SIZE)
    n = struct.unpack('<I', d[:4])[0]
    out = []
    for i in range(n):
        h32, h16, bd, off, ln = struct.unpack('<IHHII', d[4 + i * 16:20 + i * 16])
        out.append(dict(h32=h32, h16=h16, comp=bool(bd & 0x4000), stream=bool(bd & 0x8000), blocks=bd & 0x3FFF, off=off, length=ln))
    return out


def decompress(src, size):
    i = len(src) - 1
    while src[i] == 0:
        i -= 1
    key = src[i]; i -= 1
    i -= 4                                     # 4-byte size field before the key
    dst = bytearray(size); o = size - 1
    while o >= 0 and i >= 0:
        b = src[i]; i -= 1
        if b == key and i >= 0:
            ci = src[i]; i -= 1
            if ci > 0 and i >= 0:
                cl = src[i]; i -= 1
                for _ in range(cl + 3):
                    if o < 0:
                        break
                    dst[o] = dst[o + ci] if o + ci < size else 0; o -= 1
                continue
        dst[o] = b; o -= 1
    return bytes(dst)


def read(e):
    with open(ISO, 'rb') as f:
        f.seek((IMG_LBA + e['off']) * 2048)
        raw = f.read((e['blocks'] + 1) * 2048 if e['comp'] else e['length'])
    return decompress(raw, e['length']) if e['comp'] else raw


def find(name, es=None):
    es = es or entries(); h = hash32(name)
    return [e for e in es if e['h32'] == h]
