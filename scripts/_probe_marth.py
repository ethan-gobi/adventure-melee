import sys, math, numpy as np
sys.path.insert(0, 'scripts')
from hsd import *
f = HSDRawFile(sys.argv[1])
for r in f.Roots: print('root', r.Name, r.Data.GetType().Name)
root = [r for r in f.Roots if r.Data.GetType().Name == "HSD_JOBJ"][0].Data
J = jobj_list(root)
def mat(j):
    cx, sx_, cy, sy_, cz, sz_ = math.cos(j.RX), math.sin(j.RX), math.cos(j.RY), math.sin(j.RY), math.cos(j.RZ), math.sin(j.RZ)
    R = np.array([[cz,-sz_,0],[sz_,cz,0],[0,0,1]]) @ np.array([[cy,0,sy_],[0,1,0],[-sy_,0,cy]]) @ np.array([[1,0,0],[0,cx,-sx_],[0,sx_,cx]])
    m = np.eye(4); m[:3,:3] = R @ np.diag([j.SX, j.SY, j.SZ]); m[:3,3] = [j.TX, j.TY, j.TZ]; return m
W = []
for i, (j, p, d) in enumerate(J):
    W.append(mat(j) if p < 0 else W[p] @ mat(j))
    nd = 0; dob = j.Dobj
    kinds = set()
    while dob is not None:
        nd += 1; po = dob.Pobj
        while po is not None:
            kinds.add('env' if po.EnvelopeWeights is not None else ('sk' if po.SingleBoundJOBJ is not None else 'rig')); po = po.Next
        dob = dob.Next
    print(i, p, ' ' * d, np.round(W[i][:3, 3], 2).tolist(), str(j.Flags).replace('SKELETON', 'SK')[:60], nd or '', ','.join(kinds))
