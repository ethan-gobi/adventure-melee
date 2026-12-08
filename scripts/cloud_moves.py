"""Cloud's own aerials (v96).

Usage: python cloud_moves.py check
       python cloud_moves.py build <PlCdAJ in> <PlCd.dat in> <PlCdAJ out> <PlCd.dat out> <changes.md>

v95 posed every frame from scratch (grip position + blade direction, two-bone IK) and looked wrong in game (user: "they
all look horrible"). v96 builds each aerial from a sword swing Marth already has on this exact skeleton (the user's own
disc), re-used for a different move:
  - re-timed (piecewise-linear time warp, the game's own curves sampled between keys),
  - ground moves get the air legs and hips of Marth's Fall pose; the upper body (waist joint 21 and everything under it)
    keeps the swing's own world orientation, optionally turned (back air turns him round, down air bends him forward),
  - root motion dropped (bone 1 at rest),
  - blended in from and out to the Fall pose (quaternion slerp per joint),
then gets its own hitboxes, frames, damage and angles. Hit frames are game frames (1-based): game frame f shows
animation frame f-1.
"""
import math
import os
import struct
import sys

os.environ["ANIM_SKEL"] = "marth"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sonic_anim_lib as L  # noqa: E402
from sonic_anim_lib import *  # noqa: E402,F401,F403
from HSDRaw.Tools import FOBJ_Player  # noqa: E402

L.RANGE = 1.0
L.TRANS_BONES = (2, 4, 24, 68, 74)     # joints Marth's animations move (bone 1, the root motion, stays at rest)
AJ_SRC = "C:/adventure-melee/work/cloud/v95/pkg/PlCdAJ.dat"   # Marth's animations, as in Cloud's v94 files

SWORD_REACH = 15.0                     # v105: model's grip-to-tip length (v96 12.0, v94/v95 10.5)
GRIP, BLADE = 75, 76
SIZE = 1000 / 256                      # Marth's sword hitbox radius
TIP_OFF = round((SWORD_REACH - 1.76 - SIZE) * 256) / 256   # tip box ends at the tip (bone 76 is 1.76 up the blade)
UPPER_ROOT = 21


def desc(b):
    out = {b}
    for i in range(L.NB):
        if L.parent[i] in out:
            out.add(i)
    return out


UPPER = desc(UPPER_ROOT)
CH = {"HSD_A_J_TRAX": 0, "HSD_A_J_TRAY": 1, "HSD_A_J_TRAZ": 2, "HSD_A_J_ROTX": 3, "HSD_A_J_ROTY": 4, "HSD_A_J_ROTZ": 5}
_aj = FighterAJManager(File.ReadAllBytes(AJ_SRC))


class Src:
    def __init__(self, act):
        sym = [s for s in _aj.GetAnimationSymbols() if s.endswith(f"ACTION_{act}_figatree")][0]
        ft = HSDRawFile(_aj.GetAnimationData(sym)).Roots[0].Data
        self.T = float(ft.FrameCount)
        self.pl = {}
        for i in range(ft.Nodes.Count):
            for t in ft.Nodes[i].Tracks:
                n = str(t.JointTrackType)
                if n in CH:
                    self.pl[(i, CH[n])] = FOBJ_Player(t.ToFOBJ())

    def at(self, s):
        s = min(max(float(s), 0.0), self.T)
        out = []
        for i, v in enumerate(L.rest):
            v = v[:6].copy()
            for c in range(6):
                if (i, c) in self.pl:
                    v[c] = self.pl[(i, c)].GetValue(s)
            out.append(v)
        return out


def rot(v):
    return L.mat((0, 0, 0, v[3], v[4], v[5], 1, 1, 1))[:3, :3]


def world(vals):
    W = []
    for i, v in enumerate(vals):
        m = L.mat((*v[:6], *L.rest[i][6:9]))
        W.append(m if L.parent[i] < 0 else W[L.parent[i]] @ m)
    return W


def q_of(R):
    w = math.sqrt(max(0.0, 1 + R[0, 0] + R[1, 1] + R[2, 2])) / 2
    x = math.sqrt(max(0.0, 1 + R[0, 0] - R[1, 1] - R[2, 2])) / 2
    y = math.sqrt(max(0.0, 1 - R[0, 0] + R[1, 1] - R[2, 2])) / 2
    z = math.sqrt(max(0.0, 1 - R[0, 0] - R[1, 1] + R[2, 2])) / 2
    x = math.copysign(x, R[2, 1] - R[1, 2]); y = math.copysign(y, R[0, 2] - R[2, 0]); z = math.copysign(z, R[1, 0] - R[0, 1])
    q = np.array([w, x, y, z])
    return q / np.linalg.norm(q)


def R_of(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def slerp(a, b, t):
    d = float(a @ b)
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        q = a + (b - a) * t
        return q / np.linalg.norm(q)
    th = math.acos(d)
    return (math.sin((1 - t) * th) * a + math.sin(t * th) * b) / math.sin(th)


def blend(va, vb, t):
    out = []
    for a, b in zip(va, vb):
        R = R_of(slerp(q_of(rot(a)), q_of(rot(b)), t))
        out.append(np.array([*(a[:3] + (b[:3] - a[:3]) * t), *L.euler_zyx(R)]))
    return out


def set_rot(v, R):
    v = v.copy()
    v[3:6] = L.euler_zyx(R)
    return v


FALL = Src("Fall").at(0)
FALL[1] = L.rest[1][:6].copy()


def warp(pts, f):
    for (o0, s0), (o1, s1) in zip(pts, pts[1:]):
        if o0 <= f <= o1:
            return s0 + (s1 - s0) * (f - o0) / float(o1 - o0)
    return pts[-1][1]


def smooth(f, f0, f1):
    x = min(1.0, max(0.0, (f - f0) / float(f1 - f0)))
    return x * x * (3 - 2 * x)


def frame(src, s, layer, turn=None, bend=None, base=None):
    """one output frame at source time s. layer: ground move (air hips/legs from Fall, or from base, upper body keeps its
    world turn)"""
    base = FALL if base is None else base
    v = src.at(s)
    v[1] = L.rest[1][:6].copy()                       # no root motion
    if not layer and bend is None:
        out = v
    else:
        Ws = world(v)
        out = [base[i].copy() if (layer and i not in UPPER) else v[i].copy() for i in range(L.NB)]
        Wn = world(out)
        R21 = Ws[UPPER_ROOT][:3, :3]
        if bend is not None:
            R21 = bend @ R21
        out[UPPER_ROOT] = set_rot(out[UPPER_ROOT], Wn[L.parent[UPPER_ROOT]][:3, :3].T @ R21)
    if turn is not None:                              # whole body turned about the vertical (bone 2 = hips and up)
        out[2] = set_rot(out[2], turn @ rot(out[2]))
    return out


A, PLAN, OUT = [], {}, {}


class Built:
    def __init__(self, action, frames):
        self.actions, self.T, self.keep = [action], len(frames) - 1, ()
        self.solved = [(world(v), {i: tuple(v[i]) for i in range(L.NB)}) for v in frames]


AIR_SLOW, AIR_DMG, AIR_KBG = 1.15, 2, 5    # v105 (user: "attacks slower but stronger"): every aerial 15% slower, +2%, KBG +5


def build_move(label, action, src_name, T, pts, events, iasa, aerial, trail, sfx, layer=False, turn=None, bend=None,
               blend_in=2, blend_out=None):
    k = AIR_SLOW
    gf = lambda f: int(round((f - 1) * k)) + 1                       # game frame (1-based) on the slower timeline
    T, pts = int(round(T * k)), [(int(round(o * k)), s_) for o, s_ in pts]
    events = [(gf(f0), gf(f1), [Hit(h.id, h.bone, h.dmg + AIR_DMG, h.size, h.angle, h.bkb, h.kbg + AIR_KBG, h.off, h.wdsk, h.elem)
                                for h in hs]) for f0, f1, hs in events]
    iasa, aerial, trail = gf(iasa), (gf(aerial[0]), gf(aerial[1])), (gf(trail[0]), gf(trail[1]))
    sfx = [(gf(f), sid) for f, sid in sfx]
    blend_out = int(round(blend_out * k)) if blend_out else None
    if bend:
        bend = (lambda b: lambda f: b(f / k))(bend)
    if turn:
        turn = (lambda t: lambda f: t(f / k))(turn)
    src = Src(src_name)
    frames = []
    for f in range(T + 1):
        v = frame(src, warp(pts, f), layer, turn(f) if turn else None, bend(f) if bend else None)
        if f < blend_in:
            v = blend(FALL, v, smooth(f, 0, blend_in))
        if blend_out and f > blend_out:
            v = blend(v, FALL, smooth(f, blend_out, T))
        frames.append(v)
    b = Built(action, frames)
    A.append(b)
    OUT[label] = b
    PLAN[label] = dict(label=label, actions=[action], total=T, events=events, iasa=iasa, aerial=aerial, trail=trail, sfx=sfx,
                       src=src_name, pts=pts)


def tip(id, dmg, ang, bkb, kbg):
    return Hit(id, BLADE, dmg, SIZE, ang, bkb, kbg, off=(TIP_OFF, 0, 0), elem=3)


def mid(id, dmg, ang, bkb, kbg):
    return Hit(id, BLADE, dmg, SIZE, ang, bkb, kbg, elem=3)


def arm(id, dmg, ang, bkb, kbg):
    return Hit(id, 71, dmg, SIZE, ang, bkb, kbg, elem=3)


# v97 (user: "swap nair and fair and make them slower but have more range same with dair"): the two swings traded
# places, played about a third slower, with bigger hitboxes (radius 3.91 -> 4.69) that reach 0.8 past the blade tip.
BIG = 1200 / 256


def btip(id, dmg, ang, bkb, kbg):
    return Hit(id, BLADE, dmg, BIG, ang, bkb, kbg, off=(TIP_OFF, 0, 0), elem=3)


def bmid(id, dmg, ang, bkb, kbg):
    return Hit(id, BLADE, dmg, BIG, ang, bkb, kbg, elem=3)


def barm(id, dmg, ang, bkb, kbg):
    return Hit(id, 71, dmg, BIG, ang, bkb, kbg, elem=3)


# hit frames read from the blade path (check): fair's sword comes over his head to the front on 13-16, nair's rises
# from the front (11-13) over him to behind (14-17), dair's comes over the top to straight below on 13-16
FAIR_HITS = [(13, 16, [btip(0, 13, 45, 35, 80), bmid(1, 11, 45, 35, 75), barm(2, 10, 45, 35, 75)])]
FAIR_IASA, FAIR_TRAIL, FAIR_SFX = 44, (11, 18), [(12, 158)]
# the grip swings out 5-6 to the side as the blade passes in front of him (f9-11), so a 4th box on his body (bone 0:
# side, up, forward) follows where the blade is seen: waist height in front, then up over him (v97 test: nair 0/12)
def body(id, dmg, ang, bkb, kbg, up, fwd):
    return Hit(id, 0, dmg, BIG, ang, bkb, kbg, off=(0, up, fwd), elem=3)


NAIR_HITS = [(10, 11, [btip(0, 12, 70, 40, 75), bmid(1, 10, 60, 35, 70), barm(2, 9, 60, 35, 70), body(3, 10, 60, 35, 70, 6, 6)]),
             (12, 13, [btip(0, 12, 70, 40, 75), bmid(1, 10, 60, 35, 70), barm(2, 9, 60, 35, 70), body(3, 10, 60, 35, 70, 12, 5)]),
             (14, 17, [btip(0, 8, 70, 30, 60), bmid(1, 7, 70, 30, 60), barm(2, 6, 70, 30, 60), body(3, 6, 70, 30, 60, 16, 1)])]
NAIR_IASA, NAIR_TRAIL, NAIR_SFX = 42, (10, 18), [(10, 158)]
DAIR_HITS = [(13, 16, [bmid(0, 12, 280, 20, 90), btip(1, 11, 280, 25, 85), barm(2, 9, 361, 30, 70)])]
DAIR_IASA, DAIR_TRAIL, DAIR_SFX = 54, (10, 16), [(12, 158)]


# ------------------------------------------------------------------ Fair: Full Wheel (sword back over his head, then down in front)
build_move("Fair", "AttackAirF", "SpecialAirS3Hi", 48, [(0, 0), (9, 10), (18, 17), (30, 30), (48, 46)],
           FAIR_HITS,
           iasa=FAIR_IASA, aerial=(2, 30), trail=FAIR_TRAIL, sfx=FAIR_SFX, blend_out=34)

# ------------------------------------------------------------------ Nair: Rising Cleave (low in front, up over him, behind)
build_move("Nair", "AttackAirN", "SpecialAirS2Hi", 46, [(0, 0), (6, 7), (15, 16), (22, 22), (46, 40)],
           NAIR_HITS,
           iasa=NAIR_IASA, aerial=(2, 30), trail=NAIR_TRAIL, sfx=NAIR_SFX, blend_out=32)

# ------------------------------------------------------------------ Uair: Sky Pike (the straight-up thrust, legs in the air)
build_move("Uair", "AttackAirHi", "AttackHi4", 40, [(0, 0), (4, 10), (7, 13), (14, 20), (40, 55)],
           [(6, 8, [tip(0, 12, 85, 40, 80), mid(1, 10, 85, 35, 70), arm(2, 9, 85, 35, 70)]),
            (9, 14, [tip(0, 7, 85, 30, 70), mid(1, 6, 85, 30, 70)])],
           iasa=37, aerial=(2, 24), trail=(4, 9), sfx=[(6, 159)], layer=True, blend_out=26)


# ------------------------------------------------------------------ Bair: Over-the-Shoulder Cut (front, up over his head, down behind)
build_move("Bair", "AttackAirB", "SpecialAirS2Lw", 32, [(0, 21), (4, 25), (9, 33), (14, 36), (24, 40), (32, 40)],
           [(6, 9, [tip(0, 13, 361, 30, 80), mid(1, 11, 361, 30, 70), arm(2, 10, 361, 30, 70)])],
           iasa=29, aerial=(2, 22), trail=(4, 11), sfx=[(6, 159)], blend_in=3, blend_out=22)


# ------------------------------------------------------------------ Dair: Ground Splitter (overhead chop, bent over, ends below him)
def dair_bend(f):
    return L.Rx(60 * smooth(f, 2, 10) - 60 * smooth(f, 30, 42))


build_move("Dair", "AttackAirLw", "AttackS4", 58, [(0, 0), (8, 8), (14, 12), (20, 20), (34, 36), (58, 50)],
           DAIR_HITS,
           iasa=DAIR_IASA, aerial=(2, 36), trail=DAIR_TRAIL, sfx=DAIR_SFX, layer=True, bend=dair_bend, blend_out=40)


# ---------------------------------------------------------------- v101 specials: animations
# Each special slot gets an animation chained from pieces of Marth's own motions on this skeleton. segs: (out frame from,
# out frame to, source action, source frame at from, source frame at to); a piece that starts on a different source than
# the one before cross-fades from the previous piece's last pose over XF frames. bend(f): extra upper-body pitch.
SPECIAL_ANIMS = {}
_SRC = {}
XF = 3


def build_anim(label, action, T, segs, layer=False, bend=None, blend_in=2, blend_out=None, base=None, rest=None):
    def pose(f, seg):
        o0, o1, name, s0, s1 = seg
        src = _SRC.setdefault(name, Src(name))
        s = s0 if o1 == o0 else s0 + (s1 - s0) * (f - o0) / float(o1 - o0)
        return frame(src, s, layer or base is not None, None, bend(f) if bend else None, base)

    frames = []
    for f in range(T + 1):
        k = max(i for i, sg in enumerate(segs) if sg[0] <= f or i == 0)
        v = pose(f, segs[k])
        if k > 0 and segs[k][2] != segs[k - 1][2] and f < segs[k][0] + XF:
            v = blend(pose(segs[k - 1][1], segs[k - 1]), v, smooth(f, segs[k][0], segs[k][0] + XF))
        r = FALL if rest is None else rest
        if f < blend_in:
            v = blend(r, v, smooth(f, 0, blend_in))
        if blend_out and f > blend_out:
            v = blend(v, r, smooth(f, blend_out, T))
        frames.append(v)
    b = Built(action, frames)
    A.append(b)
    SPECIAL_ANIMS[label] = b


def ramp(deg, f0, f1, back=None):
    """upper-body pitch forward/down by deg, eased in over f0-f1 (and out over back=(f2, f3))"""
    def g(f):
        a = deg * smooth(f, f0, f1)
        if back:
            a -= deg * smooth(f, *back)
        return L.Rx(a)
    return g


# Anchor Plant: Shield Breaker's wind-up and lunge (0-8) into the stab, the blade pitched down into the floor in front,
# held, then the lunge's recovery
# v104: standing legs (his idle stance) under the lunge's upper body, pitched down so the blade goes into the floor in
# front (v101-v103 kept the lunge's legs too, and with the pitch he lay flat on the floor while planted)
STAND = Src("Wait1").at(0)
STAND[1] = L.rest[1][:6].copy()
AP_BEND = int(os.environ.get("AP_BEND", "40"))
build_anim("AP stab", "SpecialNStart", 32, [(0, 9, "SpecialNEnd", 0, 8), (9, 20, "SpecialNEnd", 8, 22), (20, 32, "SpecialNEnd", 26, 34)],
           bend=ramp(AP_BEND, 5, 9, back=(20, 30)), base=STAND)
build_anim("AP planted", "SpecialNLoop", 4, [(0, 4, "SpecialNEnd", 14, 14)], bend=ramp(AP_BEND, -2, -1), blend_in=0, base=STAND)
# vault: Marth's forward flip (his double jump), sped up
build_anim("AP vault", "SpecialNEnd", 22, [(0, 22, "JumpAerialF", 2, 40)], blend_in=3)
# in the air: the air lunge with the upper body pitched down so the blade points below him
build_anim("AP air", "SpecialAirNStart", 50, [(0, 7, "SpecialAirNEnd", 0, 8), (7, 50, "SpecialAirNEnd", 14, 26)], layer=True,
           bend=ramp(60, 3, 8))
# Shoulder Charge: the lunge's wind-up over the 12 startup frames, then the extended thrust held through the dash
build_anim("SC", "SpecialS1", 40, [(0, 12, "SpecialNEnd", 0, 9), (12, 40, "SpecialNEnd", 9, 26)])
build_anim("SC air", "SpecialAirS1", 40, [(0, 12, "SpecialAirNEnd", 0, 8), (12, 40, "SpecialAirNEnd", 8, 8)], layer=True)
# end: an upward cut out of the thrust (the first Dancing Blade swing's rising half), then recovery
build_anim("SC end", "SpecialS2Hi", 30, [(0, 3, "SpecialS1", 5, 9), (3, 30, "SpecialS1", 9, 30)])
build_anim("SC end air", "SpecialAirS2Hi", 30, [(0, 3, "SpecialS1", 5, 9), (3, 30, "SpecialS1", 9, 30)], layer=True)
# Pole Vault: the air lunge pitched straight down (stab below), then the forward flip as he springs off the sword
build_anim("PV", "SpecialHi", 40, [(0, 6, "SpecialAirNEnd", 0, 8), (6, 9, "SpecialAirNEnd", 8, 10), (9, 40, "JumpAerialF", 4, 44)],
           layer=True, bend=ramp(80, 2, 6, back=(9, 14)))
build_anim("PV air", "SpecialAirHi", 40, [(0, 6, "SpecialAirNEnd", 0, 8), (6, 9, "SpecialAirNEnd", 8, 10), (9, 40, "JumpAerialF", 4, 44)],
           layer=True, bend=ramp(80, 2, 6, back=(9, 14)))
# Coat Parry: a low duck past the attacker (his spot dodge), then up again
build_anim("Parry", "SpecialLwHit", 22, [(0, 22, "EscapeN", 0, 28)])
build_anim("Parry air", "SpecialAirLwHit", 22, [(0, 22, "EscapeN", 0, 28)], layer=True)

# ---------------------------------------------------------------- v105 ground moves: animations
# User: "do every move", then "make him feel more like cloud ... sword bigger and attacks slower but stronger".
# Each one from a different Marth motion than Marth's own version of that move, slower than Marth's, blended in from
# and out to his idle stance.
G = dict(rest=STAND, blend_in=3)
GROUND = ["Jab1", "Jab2", "Ftilt", "Utilt", "Dtilt", "Dash", "Fsmash", "Usmash", "Dsmash"]
# Jab 1, pommel bash: Marth's pummel (a short shove with the hilt forward)
build_anim("Jab1", "Attack11", 26, [(0, 26, "CatchAttack", 0, 24)], **G)
# Jab 2, flat-blade backhand: Dancing Blade 2 low's rising backhand sweep across the front
build_anim("Jab2", "Attack12", 32, [(0, 32, "SpecialS2Lw", 16, 36)], **G)
# Forward tilt, two-hand thrust: Shield Breaker's release (the thrust), held out, then back
build_anim("Ftilt", "AttackS31", 40, [(0, 12, "SpecialNEnd", 0, 9), (12, 40, "SpecialNEnd", 9, 34)], **G)
# Up tilt, overhead guard: Dolphin Slash's rising arc in front up to straight overhead, on his standing legs
build_anim("Utilt", "AttackHi3", 38, [(0, 16, "SpecialHi", 2, 14), (16, 38, "SpecialHi", 14, 40)], base=STAND, **G)
# Down tilt, ankle hook: Marth's own low poke (crouched), slower
build_anim("Dtilt", "AttackLw3", 36, [(0, 36, "AttackLw3", 0, 50)], **G)
# Dash attack, running cleave: Marth's forward smash (an overhead chop down to the front)
build_anim("Dash", "AttackDash", 46, [(0, 14, "AttackS4", 2, 12), (14, 46, "AttackS4", 12, 50)], **G)
# Forward smash, cleave: Dancing Blade 4 side's big swing from behind, over his head, down to the front
build_anim("Fsmash", "AttackS4", 58, [(0, 22, "SpecialS4S", 0, 24), (22, 58, "SpecialS4S", 24, 50)], **G)
# Up smash, sky stab: the taunt's raise of the sword straight overhead
build_anim("Usmash", "AttackHi4", 54, [(0, 20, "Appeal", 34, 44), (20, 54, "Appeal", 44, 72)], **G)
# Down smash, floor slam: Dancing Blade 3 low's slam of the blade into the floor in front
build_anim("Dsmash", "AttackLw4", 58, [(0, 20, "SpecialS3Lw", 4, 16), (20, 58, "SpecialS3Lw", 16, 46)], **G)


def check_specials():
    for label, b in SPECIAL_ANIMS.items():
        rows = []
        for f in range(b.T + 1):
            W = b.solved[f][0]
            g = W[GRIP][:3, 3]
            d = W[BLADE][:3, 3] - g
            d = d / np.linalg.norm(d)
            t = g + d * SWORD_REACH
            rows.append(f"{f + 1}:{math.degrees(math.atan2(d[1], d[2])):+.0f}/({t[1]:.0f},{t[2]:+.0f},x{t[0]:+.0f})")
        print(f"{label} [{b.actions[0]}] T{b.T}:\n  " + " ".join(rows))


# ---------------------------------------------------------------- v99 specials: hitbox scripts for the special slots
# The code (fighter_code/cloud.c) times the states; these scripts give the hits. Game frames, 1-based. Hit numbers are the
# ones approved for the set; the rest (carry hits, sizes, end hit numbers not in that table) are this file's own.
def sound(sid):
    return cmd("Sound Effect", Behavior=1, Volume=127, Panning=64, **{"SFX ID": sid})


def body_state(v):
    return cmd("Set Body Collision State", **{"Body State": v})


SC_CARRY = dict(dmg=2, ang=30, bkb=0, kbg=100, wdsk=40)


def carry(id, bone, off):
    c = SC_CARRY
    return Hit(id, bone, c["dmg"], BIG, c["ang"], c["bkb"], c["kbg"], off=off, wdsk=c["wdsk"], elem=3)


def special_scripts(raw_cmds):
    T_ON, T_OFF = raw_cmds["trail_on"], raw_cmds["trail_off"]

    def seq(items):
        items = sorted(items, key=lambda x: x[0])
        out, cur = b"", 1
        for f, b in items:
            if f != cur:
                out += L.at(f)
                cur = f
            out += b
        return out + L.END

    hits = lambda hs: b"".join(h.bytes() for h in hs)
    s = {}
    # Anchor Plant: stab into the floor in front, 9% f9-12, angle 80 (BKB 40, KBG 70)
    s["SpecialNStart"] = seq([(7, T_ON), (8, sound(158)),
                              (9, hits([btip(0, 9, 80, 40, 70), bmid(1, 9, 80, 40, 70)])), (13, L.CLEAR), (14, T_OFF)])
    s["SpecialNLoop"] = seq([])                                      # planted (projectile block added later)
    # vault over the sword: 6% kick f3-8, angle 60 (BKB 40, KBG 60), his body
    s["SpecialNEnd"] = seq([(3, hits([body(0, 6, 60, 40, 60, 7, 5)])), (9, L.CLEAR)])
    # in the air: downward stab 10% angle 290 (BKB 20, KBG 70) from the plunge (f7) on
    s["SpecialAirNStart"] = seq([(6, T_ON), (7, sound(158) + hits([btip(0, 10, 290, 20, 70), bmid(1, 10, 290, 20, 70)]))])
    # Shoulder Charge: light carry hits every 4 frames from f13 while he dashes (the code ends the dash by f38)
    sc = [(12, T_ON), (13, sound(158))]
    for f in range(13, 41, 4):
        sc.append((f, L.CLEAR + hits([carry(0, 0, (0, 8, 6)), carry(1, BLADE, (0, 0, 0))])))
    s["SpecialS1"] = s["SpecialAirS1"] = seq(sc)
    # ... then the final hit, 8% angle 40 (BKB 50, KBG 80)
    s["SpecialS2Hi"] = s["SpecialAirS2Hi"] = seq([(1, hits([body(0, 8, 40, 50, 80, 8, 7), bmid(1, 8, 40, 50, 80)])),
                                                 (4, L.CLEAR), (6, T_OFF)])
    # Pole Vault: stab below 7% f6-9 sending up (angle 90, BKB 50, KBG 50), then 4% on the way up f10-20 (80, 40, 50)
    s["SpecialHi"] = s["SpecialAirHi"] = seq([(5, T_ON), (6, sound(158) + hits([body(0, 7, 90, 50, 50, -3, 3), btip(1, 7, 90, 50, 50)])),
                                             (10, L.CLEAR + hits([body(0, 4, 80, 40, 50, 9, 2)])), (21, L.CLEAR + T_OFF)])
    # Coat Parry: no counter-hit; intangible while he slips past (f1-6, as Marth's counter f1-5)
    s["SpecialLwHit"] = s["SpecialAirLwHit"] = seq([(1, body_state(2) + sound(158)), (7, body_state(0))])
    return s


# ---------------------------------------------------------------- v105 ground moves: hitbox scripts
def bctr(id, dmg, ang, bkb, kbg):
    """halfway along the (now 15-unit) blade, between the base box and the tip box"""
    return Hit(id, BLADE, dmg, BIG, ang, bkb, kbg, off=(TIP_OFF / 2, 0, 0), elem=3)


def blade3(dmg_tip, dmg_ctr, dmg_base, ang, bkb, kbg):
    return [btip(0, dmg_tip, ang, bkb, kbg), bctr(1, dmg_ctr, ang, bkb, kbg), bmid(2, dmg_base, ang, bkb, kbg)]


def raw_cmd(act, name, n=0):
    c = [c for c in act.cmds if c["name"] == name][n]
    return act.data[c["off"]:c["off"] + c["len"]]


# game frames (1-based), read from the blade paths of the v105 animations (check_specials)
GROUND_HITS = {
    "Attack11": [(4, 6, [arm(0, 4, 361, 20, 50), body(1, 4, 361, 20, 50, 9, 7)])],
    "Attack12": [(4, 8, blade3(7, 7, 6, 361, 40, 80))],
    "AttackS31": [(10, 13, blade3(14, 12, 10, 361, 30, 85))],
    "AttackHi3": [(6, 9, blade3(11, 11, 10, 90, 40, 90)), (10, 14, blade3(9, 9, 8, 90, 40, 85))],
    "AttackLw3": [(6, 9, [btip(0, 9, 80, 45, 60), bctr(1, 8, 80, 45, 60), bmid(2, 8, 80, 45, 60)])],
    "AttackDash": [(12, 16, blade3(15, 14, 13, 70, 50, 80))],
    "AttackS4": [(21, 25, blade3(23, 21, 19, 361, 35, 90))],
    "AttackHi4": [(10, 17, [btip(0, 20, 90, 40, 90), bctr(1, 17, 90, 45, 90), bmid(2, 15, 90, 45, 90)])],
    "AttackLw4": [(18, 19, blade3(17, 17, 15, 60, 40, 90)),
                  (20, 22, [body(0, 14, 60, 50, 85, 2, 14), body(1, 14, 60, 50, 85, 2, -14)])],
}
GROUND_IASA = {"Attack11": 24, "Attack12": 28, "AttackS31": 36, "AttackHi3": 34, "AttackLw3": 30, "AttackDash": 42,
               "AttackS4": 52, "AttackHi4": 50, "AttackLw4": 52}
GROUND_CHARGE = {"AttackS4": 18, "AttackHi4": 6, "AttackLw4": 9}     # smash charge frame (the pose holds here)
GROUND_TRAIL = {"Attack12": (3, 10), "AttackS31": (8, 15), "AttackHi3": (5, 16), "AttackLw3": (5, 10),
                "AttackDash": (11, 18), "AttackS4": (20, 27), "AttackHi4": (9, 19), "AttackLw4": (17, 21)}
# throws keep Marth's animations; the throw itself (type 0) from -> to: damage, knockback growth
THROWS = {"ThrowF": (9, 55), "ThrowB": (10, 70), "ThrowHi": (8, 130), "ThrowLw": (7, 60)}


def ground_scripts(raw_cmds, acts):
    T_ON, T_OFF = raw_cmds["trail_on"], raw_cmds["trail_off"]
    jab_on, jab_off = raw_cmd(acts["Attack11"], "Enable Jab Followup", 0), raw_cmd(acts["Attack11"], "Enable Jab Followup", 1)
    charge = raw_cmd(acts["AttackS4"], "Start Smash Charge")
    smash_sfx = raw_cmd(acts["AttackS4"], "Random Smash SFX")
    out = {}
    for act, ev in GROUND_HITS.items():
        items = []
        for n, (f0, f1, hs) in enumerate(ev):
            items.append((f0, 2, b"".join(h.bytes() for h in hs)))
            nxt = ev[n + 1] if n + 1 < len(ev) else None
            if not (nxt and nxt[0] == f1 + 1):
                items.append((f1 + 1, 1, L.CLEAR))
        f_hit = ev[0][0]
        if act in GROUND_CHARGE:
            items.append((GROUND_CHARGE[act], 0, charge))
            items.append((f_hit, 0, smash_sfx))
        else:
            items.append((f_hit, 0, sound(160 if act in ("Attack11", "Attack12") else 158)))
        if act in GROUND_TRAIL:
            items += [(GROUND_TRAIL[act][0], 0, T_ON), (GROUND_TRAIL[act][1], 5, T_OFF)]
        if act in ("Attack11", "Attack12"):
            items += [(10, 0, jab_on), (20, 0, jab_off)]
        items.append((GROUND_IASA[act], 4, L.IASA))
        items.sort(key=lambda x: (x[0], x[1]))
        data, cur = b"", 1
        for f, _, b_ in items:
            if f != cur:
                data += L.at(f)
                cur = f
            data += b_
        out[act] = data + L.END
    return out


def patch_throws(pl_path, log):
    raw = bytearray(open(pl_path, "rb").read())
    acts = sa.load(pl_path)
    base, _ = action_table(raw, pl_path)
    for k, a in enumerate(acts):
        if a.name not in THROWS:
            continue
        loc = struct.unpack(">I", raw[base + k * 0x18 + 0x0C: base + k * 0x18 + 0x10])[0]
        c = next(c for c in a.cmds if c["name"] == "Throw" and c["params"]["Throw Type"] == 0)
        b = bytearray(a.data[c["off"]:c["off"] + c["len"]])
        pc = sa.parse(bytes(b))[0]
        old = (pc["params"]["Damage"], pc["params"]["Knockback Growth"])
        dmg, kbg = THROWS[a.name]
        sa.set_param(b, pc, "Damage", dmg)
        pc = sa.parse(bytes(b))[0]
        sa.set_param(b, pc, "Knockback Growth", kbg)
        at_ = 0x20 + loc + c["off"]
        if bytes(raw[at_:at_ + c["len"]]) != a.data[c["off"]:c["off"] + c["len"]]:
            continue                                   # a second slot sharing the same script: already done
        raw[at_:at_ + c["len"]] = b
        log.append(f"| {a.name} | damage {old[0]} -> {dmg}, KBG {old[1]} -> {kbg} |")
    open(pl_path, "wb").write(raw)


def check():
    for label, b in OUT.items():
        hits = {g for f0, f1, _ in PLAN[label]["events"] for g in range(f0, f1 + 1)}
        rows = []
        for f in range(b.T + 1):
            W = b.solved[f][0]
            g = W[GRIP][:3, 3]
            d = W[BLADE][:3, 3] - g
            d = d / np.linalg.norm(d)
            t = g + d * (1.76 + TIP_OFF)
            mark = "*" if (f + 1) in hits else " "
            rows.append(f"{f + 1}{mark}{math.degrees(math.atan2(d[1], d[2])):+4.0f}/({t[0]:+.0f},{t[1]:.0f},{t[2]:+.0f})")
        feet = min(min(W[9][1, 3], W[16][1, 3]) for W, _ in b.solved)
        print(f"{label} T{b.T} feet min {feet:.1f}:\n  " + " ".join(rows))
        if label in os.environ.get("CHECK_DETAIL", "").split(","):   # mid box (bone 76) and arm box (bone 71), hit frames
            for f in sorted(hits):
                W = b.solved[f - 1][0]
                p = lambda j: "({:+.0f},{:.0f},{:+.0f})".format(*W[j][:3, 3])
                print(f"    {label} f{f}: mid {p(BLADE)} arm {p(71)} chest {p(21)}")


def make_script(plan, raw_cmds):
    items = []
    ev = plan["events"]
    for n, (f0, f1, hs) in enumerate(ev):
        items.append((f0, 2, b"".join(h.bytes() for h in hs)))
        nxt = ev[n + 1] if n + 1 < len(ev) else None
        decays = nxt is not None and nxt[0] == f1 + 1 and {h.id for h in nxt[2]} >= {h.id for h in hs}
        if not decays:
            items.append((f1 + 1, 1, L.CLEAR))
    items += [(plan["aerial"][0], 0, L.flag(1)), (plan["aerial"][1], 3, L.flag(0))]
    items += [(plan["trail"][0], 0, raw_cmds["trail_on"]), (plan["trail"][1], 5, raw_cmds["trail_off"])]
    for f_, sid in plan["sfx"]:
        items.append((f_, 0, cmd("Sound Effect", Behavior=1, Volume=127, Panning=64, **{"SFX ID": sid})))
    items.append((plan["iasa"], 4, L.IASA))
    items.sort(key=lambda x: (x[0], x[1]))
    out, cur = b"", 1
    for f, _, b in items:
        if f != cur:
            out += L.at(f)
            cur = f
        out += b
    return out + L.END


REACH_SHIFT = SWORD_REACH - 10.5     # Marth's own tip boxes end at 10.5 from the grip: out by the same amount (v96 1.5, v105 4.5)


def extend_reach(pl_path, skip, log):
    """Push each tip hitbox on the blade (bone 76, offset along the blade over 2 units) out by REACH_SHIFT, in place
    (same bytes except the Z-Offset field). The aerials (rewritten here) are skipped."""
    raw = bytearray(open(pl_path, "rb").read())
    acts = sa.load(pl_path)
    base, _ = action_table(raw, pl_path)
    seen = set()
    for k, a in enumerate(acts):
        if not a.name or a.name in skip or not a.data:
            continue
        loc = struct.unpack(">I", raw[base + k * 0x18 + 0x0C: base + k * 0x18 + 0x10])[0]
        if loc == 0 or loc in seen:
            continue
        seen.add(loc)
        for c in a.cmds:
            if c["name"] != "Create Hitbox":
                continue
            b = bytearray(a.data[c["off"]:c["off"] + c["len"]])
            pc = sa.parse(bytes(b))[0]
            p = pc["params"]
            if p["Bone"] != BLADE or p["Z-Offset"] <= 512:
                continue
            old = p["Z-Offset"]
            new = old + int(round(REACH_SHIFT * 256))
            sa.set_param(b, pc, "Z-Offset", new)
            at_ = 0x20 + loc + c["off"]
            assert bytes(raw[at_:at_ + c["len"]]) == a.data[c["off"]:c["off"] + c["len"]], a.name
            raw[at_:at_ + c["len"]] = b
            log.append(f"| {a.name} | {p['ID']} | {p['Damage']} | {old} ({old / 256:.2f}) | {new} ({new / 256:.2f}) |")
    open(pl_path, "wb").write(raw)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "check":
        check()
    elif mode == "check_specials":
        check_specials()
    elif mode == "build":
        aj_in, pl_in, aj_out, pl_out, report = sys.argv[2:7]
        tmp_pl = pl_out + ".tmp"
        write_anims(A, aj_in, pl_in, aj_out, tmp_pl)
        acts = {a.name: a for a in sa.load(pl_in) if a.name}
        fa = acts["AttackAirF"]
        _h = next(c for c in fa.cmds if c["name"] == "Create Hitbox")       # template: Marth's own aerial sword hitbox
        L.Hit.templates["kick"] = fa.data[_h["off"]:_h["off"] + _h["len"]]
        trails = [fa.data[c["off"]:c["off"] + c["len"]] for c in fa.cmds if c["name"] == "Sword Trail"]
        raw_cmds = {"trail_on": trails[0], "trail_off": trails[1]}
        scripts = {}
        for label, plan in PLAN.items():
            for act in plan["actions"]:
                scripts[act] = make_script(plan, raw_cmds)
        specials = special_scripts(raw_cmds)
        scripts.update(specials)
        scripts.update(ground_scripts(raw_cmds, acts))
        log, tlog = [], []
        extend_reach(tmp_pl, set(scripts), log)
        install_scripts(tmp_pl, pl_out, scripts)
        patch_throws(pl_out, tlog)
        print("throws:", *tlog, sep=" / ")
        os.remove(tmp_pl)
        with open(report, "w") as f:
            f.write(f"# v97 Cloud aerials (game frames). Tip offset {TIP_OFF:.2f} ({int(TIP_OFF * 256)}/256)\n\n"
                    "| Move | Action | Source motion | Total | IASA | Hit frames | Hitbox | Damage | Angle | BKB | KBG | Bone | Offset | Size |\n"
                    "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
            for label, plan in PLAN.items():
                for f0, f1, hs in plan["events"]:
                    for h in hs:
                        f.write(f"| {label} | {plan['actions'][0]} | {plan['src']} | {plan['total']} | {plan['iasa']} | {f0}-{f1} | {h.id} | {h.dmg} | {h.angle} | {h.bkb} | {h.kbg} | {h.bone} | {h.off[0]:.2f} | {h.size:.2f} |\n")
            f.write("\n## Other sword moves: blade tip hitboxes pushed out 1.5 (sword 10.5 -> 12.0)\n\n| Action | ID | Damage | Z-Offset from | to |\n|---|---|---|---|---|\n")
            f.write("\n".join(log) + "\n")
        print("report", report, "| reach changes:", len(log))
