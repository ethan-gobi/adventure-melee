"""Build Cloud (Kingdom Hearts II, PS2) as an extra Marth costume.

Usage: python build_cloud_costume.py <PlMsNr.dat> <Cloud_KH2.smd> <texture_dir> <out PlMsCl.dat> <preview.obj> [sword_reach]

Source: the KH2 model N_HB550 (Hollow Bastion Cloud). The Sketchfab rip (Cloud_KH2.smd) was checked against the user's KH2
ISO (see BUILD_NOTES v86): same 270-bone skeleton, every vertex found in the disc's model data, textures use only KH2
palette colours.

Marth's skeleton (JOBJ tree, inverse bind matrices) is kept exactly, so every Marth animation, hitbox and the sword trail
still work. Only the DOBJs (meshes) are replaced, slot for slot, because PlMs.dat's visibility lookup (shared with Marth's
own costumes) names DOBJ indices:
  root joint 0, slots 0-62: high 0-38,61,62 | low 39-60. Cloud's body: high 0-2, low 39-41, every other slot an empty part.
  joint 19 (sheath), 63-74: group 2 (sword in its sheath) high 73,74 / low 67,68 = Cloud's sword on his back.
  joint 75 (sword), 78-82: group 1 high 78,79 / low 80,81 = Cloud's sword in his hand. 83 (joint 76), 75, 76, 77, 84 empty.
Marth's eye-blink texture animation (matanim slots 21 and 25) is removed from this costume's copy.

Placement: KH2 is Z-up facing -Y; Melee is Y-up facing +Z. A maps (x, y, z) -> (x, z, -y) (det +1). The torso uses one
scale (0.1 wide, 0.0912 tall); each limb segment is rotated onto Marth's matching bone and stretched to its length, blended
with the previous segment near the joint so there are no seams. Skinning: every KH2 bone goes to one Marth joint (KH2 itself
binds every vertex to one bone); the long coat is blended between the hip and both thighs.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hsd import *  # noqa: E402,F401
import smd  # noqa: E402
import System  # noqa: E402
from System import Array, Byte, Single  # noqa: E402
from System.Collections.Generic import List  # noqa: E402
from HSDRaw import HSDAccessor  # noqa: E402
from HSDRaw.GX import (GX_Vertex, GXVector3, GXVector2, GXAttribName, GXTexFmt, GXTlutFmt, GXWrapMode,  # noqa: E402
                       GXCompareType, GXAlphaOp)
from HSDRaw.Common import HSD_PEDesc, PIXEL_PROCESS_ENABLE, RENDER_MODE, TOBJ_FLAGS, POBJ_FLAG  # noqa: E402
from HSDRaw.Tools import POBJ_Generator  # noqa: E402

src_dat, smd_path, tex_dir, out_dat, preview_obj = sys.argv[1:6]
SWORD_REACH = float(sys.argv[6]) if len(sys.argv) > 6 else 10.5    # grip to tip, Melee units. v94: 19.6 -> 10.5, where Marth's
                                                                    # tip hitboxes end (bone 76 + 4.69 + radius 3.9 = 10.4 from the grip)
# v94: the sword uses its own copy of the metal texture with the cloth wrap's painted shadows taken out
# (scripts/clean_sword_texture.py); the body keeps the original
TEX_PATHS = {"sword_texture001.png": "C:/adventure-melee/work/cloud/sword/texture001_sword.png"}

# ---------------------------------------------------------------- Marth skeleton
f = HSDRawFile(src_dat)
root = [r for r in f.Roots if r.Data.GetType().Name == "HSD_JOBJ"][0].Data
joints = jobj_list(root)
J = [j for j, _, _ in joints]


def local_matrix(j):
    cx, sx, cy, sy, cz, sz = math.cos(j.RX), math.sin(j.RX), math.cos(j.RY), math.sin(j.RY), math.cos(j.RZ), math.sin(j.RZ)
    R = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    m = np.eye(4); m[:3, :3] = R @ np.diag([j.SX, j.SY, j.SZ]); m[:3, 3] = [j.TX, j.TY, j.TZ]
    return m


MW = []
for j, p, _ in joints:
    MW.append(local_matrix(j) if p < 0 else MW[p] @ local_matrix(j))
MP = [w[:3, 3] for w in MW]
SK = [('SKELETON' in str(j.Flags)) for j in J]

# ---------------------------------------------------------------- KH2 Cloud
names, kpar, KW, tris = smd.load(smd_path)
KP = [w[:3, 3] for w in KW]
A = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])
assert abs(np.linalg.det(A) - 1) < 1e-9


def kp(b):
    return A @ KP[b]


def desc(b):
    out = {b}
    for c in range(len(names)):
        if kpar[c] in out:
            out.add(c)
    return out


# torso: KH2 hips (z 109.8) -> Marth thighs (8.81), KH2 shoulders (159.7) -> Marth shoulders (13.36)
SY = (MP[28][1] - MP[6][1]) / (KP[127][2] - KP[55][2])
OY = MP[6][1] - SY * KP[55][2]
D0 = np.diag([0.10, SY, 0.10])
O0 = np.array([0.0, OY, MP[22][2] - 0.10 * (A @ KP[108])[2]])


def T0(q):          # q: KH2 point already through A
    return D0 @ q + O0


NECK = A @ KP[167]


def TH(q):          # head: uniform scale about the neck
    return T0(NECK) + SY * (q - NECK)


def rot_between(u, v):
    u, v = u / np.linalg.norm(u), v / np.linalg.norm(v)
    c = np.cross(u, v); s = np.linalg.norm(c); d = float(np.dot(u, v))
    if s < 1e-9:
        return np.eye(3)
    k = c / s; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + s * K + (1 - d) * K @ K


class Seg:
    """KH2 bone a->b mapped onto Marth joint a2->b2: rotate onto Marth's bone, stretch along it, scale `c` across."""
    def __init__(self, a, b, a2, b2, c=0.10, stretch=True, prev=None, blend=0.3, lift=0.0):
        self.a, self.u0 = kp(a), kp(b) - kp(a)
        self.len0 = np.linalg.norm(self.u0); self.u = self.u0 / self.len0
        self.a2 = MP[a2] + np.array([0.0, lift, 0.0]); v = MP[b2] - MP[a2]
        self.R = rot_between(self.u, v)
        self.L = np.linalg.norm(v) / self.len0 if stretch else c
        self.c, self.prev, self.blend = c, prev, blend

    def raw(self, q):
        d = q - self.a; al = np.dot(d, self.u)
        return self.a2 + self.R @ (self.u * al * self.L + (d - self.u * al) * self.c)

    def __call__(self, q):
        t = np.dot(q - self.a, self.u) / self.len0
        w = float(np.clip(t / self.blend, 0.0, 1.0)) if self.prev is not None else 1.0
        w = w * w * (3 - 2 * w)
        return w * self.raw(q) + (1 - w) * self.prev(q) if w < 1 else self.raw(q)


SEG = {}
SEG['Lthigh'] = Seg(55, 56, 6, 7, prev=T0, blend=0.25)
SEG['Lshin'] = Seg(56, 59, 7, 9, prev=SEG['Lthigh'].raw, blend=0.12)
SEG['Lfoot'] = Seg(59, 62, 9, 10, stretch=False, prev=SEG['Lshin'].raw, blend=0.5, lift=0.55)   # soles on the floor
SEG['Rthigh'] = Seg(72, 73, 13, 14, prev=T0, blend=0.25)
SEG['Rshin'] = Seg(73, 76, 14, 16, prev=SEG['Rthigh'].raw, blend=0.12)
SEG['Rfoot'] = Seg(76, 79, 16, 17, stretch=False, prev=SEG['Rshin'].raw, blend=0.5, lift=0.55)
SEG['Lupper'] = Seg(127, 128, 28, 29, prev=T0, blend=0.35)
SEG['Lfore'] = Seg(128, 133, 29, 31, prev=SEG['Lupper'].raw, blend=0.12)
SEG['Lhand'] = Seg(136, 145, 31, 32, stretch=False, prev=SEG['Lfore'].raw, blend=0.4)
SEG['Rupper'] = Seg(214, 215, 70, 71, prev=T0, blend=0.35)
SEG['Rfore'] = Seg(215, 218, 71, 73, prev=SEG['Rupper'].raw, blend=0.12)
SEG['Rhand'] = Seg(221, 230, 73, 77, stretch=False, prev=SEG['Rfore'].raw, blend=0.4)
SEG['T0'] = T0
SEG['head'] = TH

# KH2 bone -> (placement, Marth joint). Assigned to whole subtrees, later entries override earlier ones.
RULES = [
    (7, 'T0', 4), (106, 'T0', 21), (108, 'T0', 22), (109, 'T0', 22), (121, 'T0', 22),
    (123, 'T0', 25), (267, 'T0', 25),                       # left clavicle; the wolf pauldron sits on it
    (210, 'T0', 67),                                        # right clavicle
    (125, 'Lupper', 28), (160, 'Lupper', 28), (128, 'Lfore', 29), (129, 'Lfore', 30), (134, 'Lhand', 31),
    (212, 'Rupper', 70), (261, 'Rupper', 70), (215, 'Rfore', 71), (216, 'Rfore', 72), (219, 'Rhand', 73),
    (54, 'Lthigh', 6), (56, 'Lshin', 7), (57, 'Lfoot', 9), (61, 'Lfoot', 10),
    (71, 'Rthigh', 13), (73, 'Rshin', 14), (74, 'Rfoot', 16), (78, 'Rfoot', 17),
    (166, 'T0', 59), (168, 'head', 60),
]
bone_map = {}
for b0, place, mj in RULES:
    for b in desc(b0):
        bone_map[b] = (place, mj)
COAT = set().union(*(desc(b) for b in (11, 27, 88, 94, 100)))
SWORD = desc(245)
for b in COAT | SWORD:
    bone_map.pop(b, None)
missing = sorted({c[3][0][0] for _, cs in tris for c in cs} - set(bone_map) - COAT - SWORD)
assert not missing, f"unmapped KH2 bones {missing}"
for _, mj in bone_map.values():
    assert SK[mj], f"joint {mj} has no inverse bind"


def place_point(b, p):
    q = A @ p
    if b in COAT:
        return T0(q)
    return SEG[bone_map[b][0]](q)


def place_normal(b, p, n):
    e = 1e-2
    q0 = place_point(b, p)
    # numerical Jacobian of the placement, normal by inverse transpose
    Jm = np.stack([(place_point(b, p + e * ax) - q0) / e for ax in np.eye(3)], 1)
    nn = np.linalg.inv(Jm).T @ n
    return nn / (np.linalg.norm(nn) + 1e-12)


HIP_Y, KNEE_Y = MP[6][1], MP[7][1]


def coat_weights(q):
    """Hip near the belt, more thigh further down; left/right thigh blended across the middle."""
    h = float(np.clip((HIP_Y - q[1]) / (HIP_Y - KNEE_Y), 0, 1)) * 0.75
    s = 1 / (1 + math.exp(-q[0] / 0.6))           # +X is Marth's left thigh (6)
    w = [(4, 1 - h), (6, h * s), (13, h * (1 - s))]
    w = [(j, round(x * 10) / 10) for j, x in w]
    w = [(j, x) for j, x in w if x > 0]
    tot = sum(x for _, x in w)
    return [(j, x / tot) for j, x in w]


# ---------------------------------------------------------------- triangles -> Melee corners
body = {}       # texture -> [corner], corner = (world pos, world normal, uv, [(joint, w)])
sword = {}      # texture -> [(KH2-through-A pos, KH2 normal through A, uv)]
for mat, cs in tris:
    bones = [c[3][0][0] for c in cs]
    if all(b in SWORD for b in bones):
        u_ = sum(c[2][0] for c in cs) / 3; v_ = sum(c[2][1] for c in cs) / 3
        if mat == "texture003.png" and not (u_ > 0.58 and v_ > 0.64) and max(c[0][1] for c in cs) < -5:
            continue        # v89: cloth wrapped on the blade removed (user: "remove the stitches"); 162 triangles. The metal
                            # blade under it (texture001) is closed below the guard; hilt wrap and grip are kept
        sword.setdefault("sword_" + mat if "sword_" + mat in TEX_PATHS else mat, []).extend((A @ c[0], A @ c[1], c[2]) for c in cs)
        continue
    for c, b in zip(cs, bones):
        q = place_point(b, c[0])
        nrm = place_normal(b, c[0], A @ c[1])
        wts = coat_weights(q) if b in COAT else [(bone_map[b][1], 1.0)]
        body.setdefault(mat, []).append((q, nrm, c[2], wts))

allq = np.array([c[0] for cs in body.values() for c in cs])
print("body bind-pose bounds", allq.min(0).round(2), allq.max(0).round(2), "| corners", len(allq))

# sword: placed by the right hand, then shrunk about the grip to SWORD_REACH
grip_k = A @ KP[221]
sp = np.array([p for cs in sword.values() for p, _, _ in cs])
tip_k = sp[np.argmax(np.linalg.norm(sp - grip_k, axis=1))]
reach_k = np.linalg.norm(tip_k - grip_k)
SS = SWORD_REACH / reach_k
hand = SEG['Rhand']


def sword_world(q):
    return hand.raw(grip_k) + hand.R @ ((q - grip_k) * SS)


print(f"sword: KH2 reach {reach_k:.1f}, scale {SS:.4f}, reach {SWORD_REACH}")

# back placement for the sheathed sword: blade pointing down-left across Cloud's back, grip over his right shoulder
def back_world(q):
    d = (q - grip_k) * SS                         # sword in KH2 axes through A, grip at origin, blade along +Z (forward)
    a, b = math.radians(90), math.radians(BACK_TILT)
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])   # blade down, flat on the back
    Rz = np.array([[math.cos(b), -math.sin(b), 0], [math.sin(b), math.cos(b), 0], [0, 0, 1]])  # tip toward his left hip
    return BACK_GRIP + Rz @ Rx @ d


BACK_TILT = 40.0 if SWORD_REACH > 15 else 28.0                 # v89: full-size blade tilted more and carried higher,
BACK_GRIP = np.array([-2.0, 17.5 if SWORD_REACH > 15 else 15.0, -1.6])   # so its tip stays above the floor (was 28 deg, y 15)


# ---------------------------------------------------------------- HSD objects
def clone(o):
    return HSDAccessor.DeepClone[type(o)](o)


template_mobj = clone(root.Dobj.Mobj)
gen = POBJ_Generator()
ENV_ATTRS = Array[GXAttribName]([GXAttribName.GX_VA_PNMTXIDX, GXAttribName.GX_VA_POS, GXAttribName.GX_VA_NRM, GXAttribName.GX_VA_TEX0])
_tex_cache = {}


def material(tex_name):
    img = Image.open(TEX_PATHS.get(tex_name, os.path.join(tex_dir, tex_name))).convert("RGBA")
    px = np.array(img, dtype=np.uint8)
    bgra = np.ascontiguousarray(px[..., [2, 1, 0, 3]])
    m = clone(template_mobj)
    m.Material.DIF_R = m.Material.DIF_G = m.Material.DIF_B = 255
    m.Material.AMB_R = m.Material.AMB_G = m.Material.AMB_B = 170
    m.Material.SPC_R = m.Material.SPC_G = m.Material.SPC_B = 40
    m.Material.Alpha = 1.0
    t = m.Textures
    t.Next = None
    t.EncodeImageData(Array[Byte](bgra.tobytes()), img.width, img.height, GXTexFmt.CI8, GXTlutFmt.RGB5A3)
    t.WrapS = GXWrapMode.CLAMP
    t.WrapT = GXWrapMode.CLAMP
    t.Flags = TOBJ_FLAGS.COORD_UV | TOBJ_FLAGS.LIGHTMAP_DIFFUSE | TOBJ_FLAGS.COLORMAP_REPLACE | TOBJ_FLAGS.ALPHAMAP_REPLACE
    pe = HSD_PEDesc()
    pe.Flags = PIXEL_PROCESS_ENABLE.COLOR_UPDATE | PIXEL_PROCESS_ENABLE.ALPHA_UPDATE | PIXEL_PROCESS_ENABLE.COMPARE | PIXEL_PROCESS_ENABLE.ZUPDATE
    pe.AlphaRef0, pe.AlphaRef1 = 128, 0
    pe.AlphaComp0, pe.AlphaComp1 = GXCompareType.GEqual, GXCompareType.Always
    pe.AlphaOp = GXAlphaOp.And
    pe.DepthFunction = GXCompareType.LEqual
    pe.DestinationAlpha = 255
    m.PEDesc = pe
    m.RenderFlags = RENDER_MODE.DIFFUSE | RENDER_MODE.TEX0 | RENDER_MODE.ALPHA_MAT
    return m


def gx_vertex(p, n, uv):
    v = GX_Vertex()
    v.POS = GXVector3(float(p[0]), float(p[1]), float(p[2]))
    v.NRM = GXVector3(float(n[0]), float(n[1]), float(n[2]))
    v.TEX0 = GXVector2(float(uv[0]), float(uv[1]))          # SMD rows run top-down, like GX
    return v


def env_dobj(mat, corners):
    """Skinned part on the root joint. One weight: position and normal in that joint's space; several: bind space."""
    verts, jl, wl = List[GX_Vertex](), List[Array[HSD_JOBJ]](), List[Array[Single]]()
    for k in range(0, len(corners), 3):
        tri = corners[k:k + 3]
        for p, n, uv, w in (tri[0], tri[2], tri[1]):          # KH2 winding is the other way round
            if len(w) == 1:
                Mi = np.linalg.inv(MW[w[0][0]])
                p = (Mi @ np.append(p, 1.0))[:3]; n = MW[w[0][0]][:3, :3].T @ n
            verts.Add(gx_vertex(p, n, uv))
            jl.Add(Array[HSD_JOBJ]([J[j] for j, _ in w]))
            wl.Add(Array[Single]([float(x) for _, x in w]))
    d = HSD_DOBJ(); d.Mobj = mat
    d.Pobj = gen.CreatePOBJsFromTriangleList(verts, ENV_ATTRS, jl, wl)
    return d


RIGID_ATTRS = Array[GXAttribName]([GXAttribName.GX_VA_POS, GXAttribName.GX_VA_NRM, GXAttribName.GX_VA_TEX0])


def rigid_dobj(mat, corners, joint):
    """Part owned by `joint` (not the root): plain rigid geometry in that joint's space, like Marth's sword parts."""
    if joint == 0:
        return env_dobj(mat, [(p, n, uv, [(4, 1.0)]) for p, n, uv in corners])
    verts = List[GX_Vertex]()
    Mi = np.linalg.inv(MW[joint])
    for k in range(0, len(corners), 3):
        tri = corners[k:k + 3]
        for p, n, uv in (tri[0], tri[2], tri[1]):
            verts.Add(gx_vertex((Mi @ np.append(p, 1.0))[:3], MW[joint][:3, :3].T @ n, uv))
    d = HSD_DOBJ(); d.Mobj = mat
    d.Pobj = gen.CreatePOBJsFromTriangleList(verts, RIGID_ATTRS, None)
    return d


def empty_dobj(joint):
    p = MP[joint]
    return rigid_dobj(clone(dummy_mobj), [(p, np.array([0, 1.0, 0]), (0.5, 0.5))] * 3, joint)


# empty parts still need a texture: the fighter-parts setup asserts on a material without one ("can't find tobj!",
# ftparts.c line 948, found with the game log in v86's first build)
dummy_mobj = clone(template_mobj)
dummy_mobj.Textures.Next = None
dummy_mobj.Textures.EncodeImageData(Array[Byte](bytes([128, 128, 128, 255]) * 64), 8, 8, GXTexFmt.RGB565, GXTlutFmt.IA8)

mats = {t: material(t) for t in sorted(set(body) | set(sword))}
print("textures:", {t: (len(body.get(t, [])) // 3, len(sword.get(t, [])) // 3) for t in mats})


def body_parts():
    return [env_dobj(clone(mats[t]), body[t]) for t in sorted(body)]


def sword_parts(fn, joint):
    out = []
    for t in sorted(sword):
        cs = []
        for q, n, uv in sword[t]:
            w = fn(q)
            Jm = np.stack([(fn(q + 1e-2 * ax) - w) / 1e-2 for ax in np.eye(3)], 1)
            nn = np.linalg.inv(Jm).T @ n; nn /= np.linalg.norm(nn) + 1e-12
            cs.append((w, nn, uv))
        out.append(rigid_dobj(clone(mats[t]), cs, joint))
    return out


assert len(body) == 3 and len(sword) == 2, (list(body), list(sword))
slots = {}
hb, lb = body_parts(), body_parts()
for k, d in enumerate(hb):
    slots[k] = d
for k, d in enumerate(lb):
    slots[39 + k] = d
hs, ls = sword_parts(sword_world, 75), sword_parts(sword_world, 75)
slots[78], slots[79], slots[80], slots[81] = hs[0], hs[1], ls[0], ls[1]
bh, bl = sword_parts(back_world, 19), sword_parts(back_world, 19)
slots[73], slots[74], slots[67], slots[68] = bh[0], bh[1], bl[0], bl[1]

# DOBJ owner joints, in file order (same counts as Marth's): 0 x63, 19 x12, 43 x1, 60 x2, 75 x5, 76 x1, 87 x1
OWNERS = [(0, 63), (19, 12), (43, 1), (60, 2), (75, 5), (76, 1), (87, 1)]
for j in J:
    j.Dobj = None
g = 0
for ji, n in OWNERS:
    chain = []
    for k in range(n):
        d = slots.get(g) or empty_dobj(ji)
        chain.append(d); g += 1
    for a, b in zip(chain, chain[1:]):
        a.Next = b
    J[ji].Dobj = chain[0]
assert g == 85
gen.SaveChanges()

# draw both sides (no cull flags; the generator sets CULLFRONT), envelopes keep their ENVELOPE flag
for ji, n in OWNERS:
    d = J[ji].Dobj
    while d is not None:
        p = d.Pobj
        while p is not None:
            p.Flags = POBJ_FLAG.ENVELOPE if p.EnvelopeWeights is not None else System.Enum.ToObject(POBJ_FLAG, 0)
            p = p.Next
        d = d.Next

# matanim: Marth's eye-blink texture swaps stay (slots 21 and 25). They now land on empty parts, so they show nothing;
# removing them is not safe (the fighter-parts code looks the textures up).
assert 21 not in slots and 25 not in slots

for r in f.Roots:
    if r.Name == 'PlyMars5K_Share_joint':
        r.Name = 'PlyMars5KCl_Share_joint'
    elif r.Name == 'PlyMars5K_Share_matanim_joint':
        r.Name = 'PlyMars5KCl_Share_matanim_joint'
f.Save(out_dat)
print("saved", out_dat, os.path.getsize(out_dat), "bytes")

# preview OBJ in Melee bind pose (world space)
with open(preview_obj, 'w') as fo:
    vi = 1
    for t, cs in body.items():
        fo.write(f"g body_{t}\n")
        for k in range(0, len(cs), 3):
            for c in cs[k:k + 3]:
                fo.write(f"v {c[0][0]:.4f} {c[0][1]:.4f} {c[0][2]:.4f}\n")
            fo.write(f"f {vi} {vi + 1} {vi + 2}\n"); vi += 3
    for nm, fn in (('hand', sword_world), ('back', back_world)):
        fo.write(f"g sword_{nm}\n")
        for cs in sword.values():
            for k in range(0, len(cs), 3):
                for q, _, _ in cs[k:k + 3]:
                    w = fn(q); fo.write(f"v {w[0]:.4f} {w[1]:.4f} {w[2]:.4f}\n")
                fo.write(f"f {vi} {vi + 1} {vi + 2}\n"); vi += 3
    fo.write("g marth_joints\n")
    for i, p in enumerate(MP):
        fo.write(f"v {p[0]:.4f} {p[1]:.4f} {p[2]:.4f}\nv {p[0] + 0.15:.4f} {p[1]:.4f} {p[2]:.4f}\nv {p[0]:.4f} {p[1] + 0.15:.4f} {p[2]:.4f}\n")
        fo.write(f"f {vi} {vi + 1} {vi + 2}\n"); vi += 3
print("preview", preview_obj)
