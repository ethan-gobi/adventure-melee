"""Copy of the KH2 Cloud metal texture for the sword only, with the shadows of the (removed) cloth wrap taken out (v94).

Usage: python clean_sword_texture.py <Cloud_KH2.smd> <texture001.png> <out png>
The wrap's shadows are painted into the blade's metal as darker diagonal bands. Inside the blade's UV area (only the
triangles of the sword that use this texture), each pixel is brought up to the brightness of the unshadowed metal
around it on the same row (85th percentile in a 49-pixel window), only where it is a shadow: darker than that but not
near black, so the holes and slots in the blade (much darker) stay. The body keeps the original texture.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smd  # noqa: E402

smd_path, tex_path, out = sys.argv[1:4]
names, par, W, tris = smd.load(smd_path)


def desc(b):
    o = {b}
    for c in range(len(names)):
        if par[c] in o:
            o.add(c)
    return o


SWORD = desc(245)
im = Image.open(tex_path).convert("RGBA")
w, h = im.size
mask_img = Image.new("L", (w, h), 0)
dr = ImageDraw.Draw(mask_img)
for m, cs in tris:
    if m == os.path.basename(tex_path) and cs[0][3][0][0] in SWORD:
        dr.polygon([(c[2][0] * w, c[2][1] * h) for c in cs], fill=255, outline=255)
mask = np.array(mask_img) > 0

px = np.array(im).astype(float)
lum = px[..., :3].mean(-1)
outp = px.copy()
changed = 0
R = 24
for y in range(h):
    xs = np.nonzero(mask[y])[0]
    if len(xs) == 0:
        continue
    for x in xs:
        win = xs[(xs >= x - R) & (xs <= x + R)]
        target = np.percentile(lum[y, win], 85)
        l_ = lum[y, x]
        if target > 1 and 0.45 * target < l_ < 0.97 * target:
            outp[y, x, :3] = np.clip(px[y, x, :3] * (target / l_), 0, 255)
            changed += 1
Image.fromarray(outp.astype(np.uint8), "RGBA").save(out)
print(f"{out}: {changed} of {int(mask.sum())} blade pixels brightened")
