"""Copy files out of a GameCube ISO (read only). Usage: python gc_extract.py <iso> <out_dir> <name_regex>"""
import os, re, struct, sys

iso, out, pat = sys.argv[1], sys.argv[2], re.compile(sys.argv[3])
with open(iso, 'rb') as f:
    f.seek(0x424); fst_off, fst_size = struct.unpack('>II', f.read(8))
    f.seek(fst_off); fst = f.read(fst_size)
    n = struct.unpack('>I', fst[8:12])[0]
    strs = fst[n * 12:]
    for i in range(1, n):
        w0, off, size = struct.unpack('>III', fst[i * 12:i * 12 + 12])
        if w0 >> 24:
            continue
        no = w0 & 0xFFFFFF
        name = strs[no:strs.index(b'\0', no)].decode('ascii')
        if pat.fullmatch(name):
            f.seek(off); data = f.read(size)
            with open(os.path.join(out, name), 'wb') as o:
                o.write(data)
            print(name, size)
