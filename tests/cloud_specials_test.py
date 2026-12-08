"""Cloud's own specials (v101) and ground moves (v105) in game: each one against a standing Fox, with captures.

Usage: python cloud_specials_test.py "<iso>" <output prefix> [steps, e.g. ap_tap,sc_hold]
For each step P1 walks to a set gap from Fox (P2, standing still near the middle), faces him, waits until standing, then
plays the step's inputs. Logged per step: P1's action IDs, Fox's damage taken while P1 was in a special state (341-372),
P1's damage, and the side P1 ends on. With CAPTURE=1 the game window is saved on the listed step frames
(<prefix>_<step>_k<frame>.png; BLOCKING input, so the capture shows the frame just read).
RESULT OK when every step entered its expected first state.
"""
import os
import sys
import time

from melee import enums

import harness
import runner

B = enums.Button
MAIN = B.BUTTON_MAIN
SHOTS = [4, 9, 12, 16, 24, 34]

# name: (gap, expected first state, frames to watch, inputs(k, toward) -> (stick or None, [buttons]))
STEPS = {
    "ap_tap": (16, 341, 70, lambda k, tw: (None, [B.BUTTON_B] if k < 2 else [])),
    "ap_hold": (16, 341, 110, lambda k, tw: (None, [B.BUTTON_B] if k < 45 else [])),
    "ap_air": (1, 344, 110, lambda k, tw: (None, [B.BUTTON_X] if k < 6 else [B.BUTTON_B] if 16 <= k < 60 else [])),
    "sc_tap": (30, 345, 80, lambda k, tw: ((tw, 0.5) if k < 2 else None, [B.BUTTON_B] if k < 2 else [])),
    "sc_hold": (40, 345, 90, lambda k, tw: ((tw, 0.5) if k < 2 else None, [B.BUTTON_B] if k < 45 else [])),
    "sc_air": (34, 346, 100, lambda k, tw: ((tw, 0.5) if 12 <= k < 14 else None,
                                         [B.BUTTON_X] if k < 6 else [B.BUTTON_B] if 12 <= k < 14 else [])),
    "pv": (6, 349, 140, lambda k, tw: ((0.5, 1.0) if k < 2 else None, [B.BUTTON_B] if k < 2 else [])),
    # v105 ground moves (expected action IDs: jab 44/45, dash attack 50, forward tilt 53, up tilt 56, down tilt 57,
    # forward smash 60, up smash 63, down smash 64, throws 219-222); "C" = C-stick
    "jab": (10, 44, 50, lambda k, tw: (None, [B.BUTTON_A] if k < 2 else [])),
    "jab2": (10, 45, 60, lambda k, tw: (None, [B.BUTTON_A] if k < 2 or 12 <= k < 14 else [])),
    "ftilt": (16, 53, 60, lambda k, tw: ((0.75 if tw else 0.25, 0.5) if k < 3 else None, [B.BUTTON_A] if 1 <= k < 3 else [])),
    "utilt": (12, 56, 60, lambda k, tw: ((0.5, 0.75) if k < 3 else None, [B.BUTTON_A] if 1 <= k < 3 else [])),
    "dtilt": (16, 57, 60, lambda k, tw: ((0.5, 0.25) if k < 4 else None, [B.BUTTON_A] if 2 <= k < 4 else [])),
    "dash": (45, 50, 80, lambda k, tw: ((tw, 0.5) if k < 10 else None, [B.BUTTON_A] if 8 <= k < 10 else [])),
    "fsmash": (18, 60, 90, lambda k, tw: (("C", tw, 0.5) if k < 2 else None, [])),
    "usmash": (10, 63, 90, lambda k, tw: (("C", 0.5, 1.0) if k < 2 else None, [])),
    "dsmash": (12, 64, 90, lambda k, tw: (("C", 0.5, 0.0) if k < 2 else None, [])),
    "fthrow": (5, 219, 110, lambda k, tw: ((tw, 0.5) if 40 <= k < 43 else None, [B.BUTTON_Z] if k < 2 else [])),
    "bthrow": (8, 220, 110, lambda k, tw: ((1 - tw, 0.5) if 40 <= k < 43 else None, [B.BUTTON_Z] if k < 2 else [])),
    "uthrow": (5, 221, 110, lambda k, tw: ((0.5, 1.0) if 40 <= k < 43 else None, [B.BUTTON_Z] if k < 2 else [])),
    "dthrow": (8, 222, 110, lambda k, tw: ((0.5, 0.0) if 40 <= k < 43 else None, [B.BUTTON_Z] if k < 2 else [])),
    "parry": (16, 369, 120, None),   # P1 starts down B, Fox walks in and jabs into it
    "absorb": (45, 342, 110, None),  # P1 plants the sword and holds; Fox turns to him and fires lasers
    "armor": (14, 14, 90, None),    # right after absorb (absorbed lasers fill Resolve): Fox walks up and jabs three times
}


def main():
    iso, prefix = sys.argv[1], sys.argv[2]
    names = sys.argv[3].split(",") if len(sys.argv) > 3 else ["ap_tap", "ap_hold", "ap_air", "pv", "absorb", "armor", "sc_tap", "sc_hold", "sc_air", "parry"]
    cap = os.environ.get("CAPTURE") == "1"
    harness.DISABLE_CODES = ["$Required: Slippi Online"]
    harness.OFFSCREEN = True
    if cap:
        harness.WIN = (1280, 1056)
        harness.BLOCKING = True
    r = runner.Runner(iso, prefix)
    results = {}
    try:
        r.start()
        if not r.go_to_match((harness.CLOUD_CSS_X, harness.CLOUD_CSS_Y), runner.vanilla_css_pos(enums.Character.FOX)):
            print("RESULT: FAIL (menus)"); return
        c1, c2 = r.s.c1, r.s.c2
        ni, t_start, frames, t0 = 0, None, 0, time.time()
        seq, fox_dmg, p1_dmg, pct_prev, p1_prev, stock_prev, settle = [], 0.0, 0.0, None, None, None, 0
        while time.time() - t0 < 600 and ni < len(names):
            gs = r.s.console.step()
            if gs is None:
                time.sleep(0.001); continue
            if gs.menu_state not in (enums.Menu.IN_GAME, enums.Menu.SUDDEN_DEATH):
                continue
            frames += 1
            a, f = gs.players[1], gs.players[2]
            aid = a.action.value if hasattr(a.action, "value") else int(a.action)
            fid = f.action.value if hasattr(f.action, "value") else int(f.action)
            c1.release_all(); c2.release_all()
            name = names[ni]
            gap, first, watch, inputs = STEPS[name]
            ax, fx = float(a.position.x), float(f.position.x)
            dx = fx - ax
            tw = 1.0 if dx > 0 else 0.0
            pct, p1p, stock = float(f.percent), float(a.percent), int(f.stock)
            # Fox: off the respawn platform, back toward the middle, otherwise still
            if fid in (12, 13):
                c2.tilt_analog(MAIN, 0.5, 0.0)
            elif t_start is None and abs(fx) > 25 and fid in (14, 15, 16, 17, 18, 20):
                c2.tilt_analog(MAIN, 0.25 if fx > 0 else 0.75, 0.5)
            if t_start is None:
                if frames < 120:
                    pass
                elif abs(abs(dx) - gap) > 2.5 and not (gap < 3 and abs(dx) < 3):
                    want_right = (dx - gap > 0) if dx > 0 else (dx + gap > 0)
                    c1.tilt_analog(MAIN, 0.72 if want_right else 0.28, 0.5)
                    settle = 0
                elif a.facing != (dx > 0):
                    c1.tilt_analog(MAIN, 0.75 if dx > 0 else 0.25, 0.5)
                    settle = 0
                elif aid == 14 and fid in (14, 0, 1, 2) or (aid == 14 and settle > 60):
                    settle += 1
                    if settle > 8:
                        t_start, seq, fox_dmg, p1_dmg, last, fseq = frames, [], 0.0, 0.0, None, []
                        peak, y0 = float(a.position.y), float(a.position.y)
                        x0_side = 1 if dx > 0 else -1
                else:
                    settle += 1
            else:
                k = frames - t_start
                if inputs is not None and name not in ("absorb", "armor"):
                    stick, btns = inputs(k, tw)
                    if stick and stick[0] == "C":
                        c1.tilt_analog(B.BUTTON_C, *stick[1:])
                    elif stick:
                        c1.tilt_analog(MAIN, *stick)
                    for b_ in btns:
                        c1.press_button(b_)
                elif name == "absorb":
                    if k < 80:
                        c1.press_button(B.BUTTON_B)
                    if k < 20 and f.facing != (dx < 0) and fid in (14, 15, 16, 17, 20):
                        c2.tilt_analog(MAIN, 0.25 if dx > 0 else 0.75, 0.5)  # Fox turns to face Cloud (a small tilt: no dash)
                    elif 24 <= k < 76 and k % 8 < 2:
                        c2.press_button(B.BUTTON_B)                          # laser
                    if os.environ.get("TRACE") == "1" and k in (20, 30, 50, 70):
                        print(f"  absorb k{k}: P1 {aid} hitlag {getattr(a, 'hitlag_left', '?')} | Fox {fid} facing {'R' if f.facing else 'L'} dx {dx:.1f}", flush=True)
                elif name == "armor":
                    if abs(dx) > 8 and k < 70 and fid in (14, 15, 16, 17, 18, 20):
                        c2.tilt_analog(MAIN, 0.3 if dx > 0 else 0.7, 0.5)    # Fox walks up to Cloud (which also turns him)
                    elif k in (12, 13, 40, 41, 70, 71):
                        c2.press_button(B.BUTTON_A)                          # jab, three times
                    if k in (11, 39, 69):
                        print(f"  armor k{k}: dx {dx:.1f} Fox facing {'right' if f.facing else 'left'} state {fid} | P1 state {aid} {p1p:.1f}%", flush=True)
                else:   # parry: down B first, then Fox walks in and jabs (counter window opens a few frames in)
                    if k < 2:
                        c1.tilt_analog(MAIN, 0.5, 0.0); c1.press_button(B.BUTTON_B)
                    if abs(dx) > 10 and k < 40:
                        c2.tilt_analog(MAIN, 0.0 if dx > 0 else 1.0, 0.5)
                    elif 6 <= k < 40 and k % 6 < 2:
                        c2.press_button(B.BUTTON_A)
                if not seq or seq[-1][0] != aid:
                    seq.append((aid, k))
                peak = max(peak, float(a.position.y))
                if name == "armor" and (not fseq or fseq[-1][0] != fid):
                    fseq.append((fid, k))
                if pct_prev is not None and (341 <= aid <= 372 or 44 <= aid <= 64 or 212 <= aid <= 222) and stock == stock_prev and pct > pct_prev:
                    fox_dmg += pct - pct_prev
                if p1_prev is not None and p1p > p1_prev:
                    p1_dmg += p1p - p1_prev
                if cap and (341 <= aid <= 372 or 44 <= aid <= 64 or 212 <= aid <= 222) and k in SHOTS:
                    r.s.capture_game(f"{prefix}_{name}_k{k:02d}.png")
                if k >= watch:
                    side = 1 if dx > 0 else -1
                    ok = any(s == first for s, _ in seq)
                    results[name] = ok
                    print(f"{name}: {'OK ' if ok else 'MISSING'} states {' '.join(f'{s}@{kk}' for s, kk in seq)} | Fox +{fox_dmg:.1f}% "
                          f"| P1 +{p1_dmg:.1f}% {'Fox states ' + ' '.join(f'{s}@{kk}' for s, kk in fseq) if name == 'armor' else ''}| Fox side {'same' if side == x0_side else 'SWAPPED'} | P1 x {ax:.1f} y {float(a.position.y):.1f} peak +{peak - y0:.1f}",
                          flush=True)
                    ni, t_start, settle = ni + 1, None, 0
            pct_prev, p1_prev, stock_prev = pct, p1p, stock
            c1.flush(); c2.flush()
            if r.crashed:
                print("RESULT: CRASH"); return
        bad = [n for n in names if not results.get(n)]
        print("RESULT:", "OK" if not bad else f"FAIL {bad}")
    finally:
        r.stop()


if __name__ == "__main__":
    main()
