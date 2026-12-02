"""Read a Valve SMD (reference pose + skinned triangles)."""
import numpy as np


def rot(rx, ry, rz):
    cx, sx, cy, sy, cz, sz = np.cos(rx), np.sin(rx), np.cos(ry), np.sin(ry), np.cos(rz), np.sin(rz)
    return np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])


def load(path):
    L = open(path).read().split('\n')
    i = L.index('nodes') + 1; names, parent = [], []
    while L[i] != 'end':
        p = L[i].split('"'); names.append(p[1]); parent.append(int(p[2])); i += 1
    i = L.index('skeleton') + 2; local = {}
    while L[i] != 'end' and not L[i].startswith('time'):
        p = L[i].split(); m = np.eye(4); m[:3, :3] = rot(*map(float, p[4:7])); m[:3, 3] = list(map(float, p[1:4])); local[int(p[0])] = m; i += 1
    W = [None] * len(names)
    for b in range(len(names)):
        W[b] = local[b] if parent[b] < 0 else W[parent[b]] @ local[b]
    i = L.index('triangles') + 1; tris = []
    while i < len(L) and L[i] != 'end':
        mat = L[i]; corners = []
        for k in range(1, 4):
            p = L[i + k].split(); nl = int(p[9])
            w = [(int(p[10 + 2 * j]), float(p[11 + 2 * j])) for j in range(nl)]
            w = [x for x in w if x[1] > 1e-4]
            corners.append((np.array(list(map(float, p[1:4]))), np.array(list(map(float, p[4:7]))), (float(p[7]), float(p[8])), w))
        tris.append((mat, corners)); i += 4
    return names, parent, W, tris
