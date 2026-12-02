"""Pose the KH2 Cloud model for his select-screen portrait and stock icon, write a textured OBJ for Blender.

Usage: python make_cloud_icons.py <Cloud_KH2.smd> <texture_dir> <out.obj>
Arms lowered from the T-pose (KH2 binds every vertex to one bone, so whole bone subtrees are rotated), the sword moved
from his hand onto his back, blade pointing down to his left.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smd  # noqa: E402

smd_path, tex_dir, out_obj = sys.argv[1:4]
names, par, W, tris = smd.load(smd_path)
P = [w[:3, 3] for w in W]


def desc(b):
    out = {b}
    for c in range(len(names)):
        if par[c] in out:
            out.add(c)
    return out


def rot(axis, deg):
    a = np.radians(deg); axis = np.asarray(axis, float) / np.linalg.norm(axis)
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


SWORD = desc(245)
# KH2: Z up, facing -Y, +X = his left. Each entry: (bone subtree, pivot bone, rotation)
moves = []
moves.append((desc(125) - SWORD, P[127], rot([0, -1, 0], -72)))      # left arm down (rotate about the forward axis)
moves.append((desc(129) - SWORD, P[128], rot([1, 0, 0], -25)))       # left forearm bends forward a little
moves.append((desc(212) - SWORD, P[214], rot([0, -1, 0], 72)))       # right arm down
moves.append((desc(216) - SWORD, P[215], rot([1, 0, 0], -25)))


def pose_point(b, p):
    for bones, piv, R in reversed(moves):          # child moves first, then the parent's
        if b in bones:
            p = piv + R @ (p - piv)
    return p


def sword_point(p):
    grip = P[221]
    d = p - grip
    R = rot([0, 1, 0], -30) @ rot([1, 0, 0], 90)      # blade (-Y) to straight down, then tilted toward his left
    return np.array([-14.0, 16.0, 168.0]) + R @ d * 0.85


with open(out_obj, "w") as fo, open(os.path.splitext(out_obj)[0] + ".mtl", "w") as fm:
    fo.write(f"mtllib {os.path.basename(os.path.splitext(out_obj)[0])}.mtl\n")
    mats = sorted({m for m, _ in tris})
    for m in mats:
        fm.write(f"newmtl {m}\nKd 1 1 1\nmap_Kd {os.path.abspath(os.path.join(tex_dir, m))}\n\n")
    vi = 1
    for m in mats:
        fo.write(f"usemtl {m}\n")
        for mm, cs in tris:
            if mm != m:
                continue
            for c in cs:
                b = c[3][0][0]
                q = sword_point(c[0]) if b in SWORD else pose_point(b, c[0])
                fo.write(f"v {q[0]:.4f} {q[2]:.4f} {-q[1]:.4f}\nvt {c[2][0]:.5f} {1 - c[2][1]:.5f}\n")
            fo.write(f"f {vi}/{vi} {vi + 1}/{vi + 1} {vi + 2}/{vi + 2}\n"); vi += 3
print("wrote", out_obj, (vi - 1) // 3, "triangles")
