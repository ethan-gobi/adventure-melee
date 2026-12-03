"""Turn the exported Marth MexTool package into a 'Cloud' package: a plain clone of Marth (same moves, frame data and
attributes) in his own files, with the KH2 Cloud model as its only costume.

Usage: python make_cloud_package.py <marth_package.zip> <PlMsCl.dat> <csp png> <stock png> <cloud_package.zip> [<css icon png out>]
The portrait and stock icon are the existing pictures (made for the v86 costume), only scaled to Marth's sizes. The
select-screen icon (64x56) is that picture inside Melee's icon frame with "CLOUD" on the name plate, like Sonic's.
"""
import io
import re
import sys
import zipfile

from PIL import Image

src, model, csp_png, stc_png, dst = sys.argv[1:6]

# "Cd": not used by any file on the disc. (v91 used "Cl", which is Young Link's prefix, and overwrote his files.)
RENAME = {
    "PlMs.dat": "PlCd.dat",
    "PlMsAJ.dat": "PlCdAJ.dat",
    "GmRstMMs.dat": "GmRstMCd.dat",
    "EfMsData.dat": "EfCdData.dat",
}
DROP = {"PlMsNr.zip", "PlMsRe.zip", "PlMsGr.zip", "PlMsBk.zip", "PlMsWh.zip"}

zin = zipfile.ZipFile(src)
yml = zin.read("fighter.yml").decode("utf-8")
for old, new in RENAME.items():
    yml, n = re.subn(rf"\b{re.escape(old)}\b", new, yml)
    assert n >= 1, f"{old} not named in fighter.yml"

# one costume: the KH2 model (file PlCdNr.dat, root symbols kept from the costume build)
yml, n = re.subn(r"costumes:\r?\n(?:- fileName: .*\r?\n(?:  .*\r?\n)+)+",
                 "costumes:\n- fileName: PlCdNr.dat\n  modelSymbol: PlyMars5KCl_Share_joint\n"
                 "  materialSymbol: PlyMars5KCl_Share_matanim_joint\n  visibilityIndex: 0\n", yml)
assert n == 1, "costume list not found"
yml, n = re.subn(r"(?m)^nameText: .*$", "nameText: Cloud", yml)
assert n == 1
for k in ("redCostumeIndex", "blueCostumeIndex", "greenCostumeIndex"):
    yml, n = re.subn(rf"(?m)^{k}: \d+", f"{k}: 0", yml)
    assert n == 1, k


def png(path, size):
    im = Image.open(path).convert("RGBA").resize(size, Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


costume = io.BytesIO()
with zipfile.ZipFile(costume, "w", zipfile.ZIP_DEFLATED) as zc:
    zc.writestr("PlCdNr.dat", open(model, "rb").read())
    zc.writestr("stc.png", png(stc_png, (24, 24)))
    zc.writestr("csp.png", png(csp_png, (136, 188)))

with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
    zout.writestr("fighter.yml", yml)
    for info in zin.infolist():
        name = info.filename
        if name == "fighter.yml" or name in DROP:
            continue
        zout.writestr(RENAME.get(name, name), zin.read(name))
    zout.writestr("PlCdNr.zip", costume.getvalue())
print("wrote", dst)
if len(sys.argv) > 6:
    # v92: Melee's own icon frame and name plate (from Fox's icon on the user's disc, as for Sonic in make_sprite_icon.py),
    # face area cleared, the existing stock picture inside and "CLOUD" on the name plate (user: "add the text saying cloud")
    import numpy as np
    from PIL import ImageDraw, ImageFont
    fox = np.asarray(Image.open("C:/adventure-melee/work/icons_v75/icon_Fox.png").convert("RGBA")).copy()
    fox[3:42, 3:61] = 0
    for y in range(43, 52):
        fox[y, 3:61] = fox[y, 3]
    base = Image.fromarray(fox, "RGBA")
    hd = Image.open(stc_png).convert("RGBA")
    hd = hd.crop(hd.getbbox())
    s_ = min(56 / hd.width, 38 / hd.height)
    hd = hd.resize((max(1, int(hd.width * s_)), max(1, int(hd.height * s_))), Image.LANCZOS)
    base.paste(hd, (3 + (58 - hd.width) // 2, 42 - hd.height), hd)
    dr = ImageDraw.Draw(base)
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 10)
    text = "C L O U D"
    dr.text((32 - dr.textlength(text, font=font) / 2, 42), text, fill=(255, 255, 255, 255), font=font)
    base.save(sys.argv[6])
    print("wrote", sys.argv[6])
