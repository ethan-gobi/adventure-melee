"""Copy a fighter package zip, replacing some of its files.

Usage: python swap_in_package.py <package in.zip> <package out.zip> <name in zip>=<file> [...]
"""
import sys
import zipfile

src, dst, pairs = sys.argv[1], sys.argv[2], dict(a.split("=", 1) for a in sys.argv[3:])
with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
    names = [i.filename for i in zi.infolist()]
    for n in pairs:
        if n not in names:
            raise SystemExit(f"{n} not in {src}")
    for i in zi.infolist():
        data = open(pairs[i.filename], "rb").read() if i.filename in pairs else zi.read(i.filename)
        zo.writestr(i, data)
        if i.filename in pairs:
            print("replaced", i.filename, len(data))
