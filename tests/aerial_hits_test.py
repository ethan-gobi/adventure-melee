"""Can each of P1's aerials hit? (v96)

Usage: python aerial_hits_test.py "<iso>" <CLOUD|MARTH> <output prefix>
Fox (P2) keeps full-jumping in place near the middle of the stage, so he passes through every height. For each aerial
P1 stands at a gap from Fox (facing him; facing away for back air), jumps (short hop or full jump, alternating) and
inputs the aerial at different delays, up to 12 tries, until Fox takes damage while P1 is in that aerial's state.
RESULT OK only if every aerial came out as its own state (65-69) and hit at least once.
"""
import sys
import time

from melee import enums

import harness
import runner

B = enums.Button
MAIN, CST = B.BUTTON_MAIN, B.BUTTON_C
STATE = {"nair": 65, "fair": 66, "bair": 67, "uair": 68, "dair": 69}
TRIES = [(g, full, k) for k in (4, 10, 16) for full in (0, 1) for g in (3, 7)]   # 12 tries per aerial


def main():
    iso, who, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    harness.DISABLE_CODES = ["$Required: Slippi Online"]
    harness.OFFSCREEN = True
    p1 = (harness.CLOUD_CSS_X, harness.CLOUD_CSS_Y) if who == "CLOUD" else runner.vanilla_css_pos(enums.Character.MARTH)
    r = runner.Runner(iso, prefix)
    try:
        r.start()
        if not r.go_to_match(p1, runner.vanilla_css_pos(enums.Character.FOX)):
            print("RESULT: FAIL (menus)"); return
        c1, c2 = r.s.c1, r.s.c2
        names = sys.argv[4].split(",") if len(sys.argv) > 4 else list(STATE)
        ni, ti, t_start, hit, came = 0, 0, None, {}, {}
        pct_prev, stock_prev, fox_jump = None, None, 0
        frames, t0 = 0, time.time()
        while time.time() - t0 < 900 and ni < len(names):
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
            # Fox: off the respawn platform, back to the middle, then jump again whenever standing
            fx = float(f.position.x)
            if fid in (12, 13):
                c2.tilt_analog(MAIN, 0.5, 0.0)
            elif fid == 253 and frames % 4 < 2:   # hanging on the ledge (sent there by an up smash): climb back up
                c2.tilt_analog(MAIN, 0.0 if fx > 0 else 1.0, 0.5)
            elif fid in (14, 15, 16, 17, 18, 20) and abs(fx) > 10:
                c2.tilt_analog(MAIN, 0.25 if fx > 0 else 0.75, 0.5)
            elif fid == 14 or 0 < fox_jump < 7:
                c2.press_button(B.BUTTON_X)
                fox_jump = fox_jump + 1 if fox_jump < 7 else 0
            else:
                fox_jump = 0
            pct, stock = float(f.percent), int(f.stock)
            if pct_prev is not None and pct > pct_prev:
                print(f"  [{frames}] {name}: Fox {pct_prev:.0f} -> {pct:.0f}% while P1 act {aid}, Fox act {fid}", flush=True)
            if pct_prev is not None and aid == STATE[name] and (pct > pct_prev or stock < stock_prev):
                hit.setdefault(name, f"try {ti + 1} {TRIES[ti]}: Fox +{pct - pct_prev if stock == stock_prev else 99:.0f}%")
            pct_prev, stock_prev = pct, stock
            if 65 <= aid <= 69:
                came.setdefault(name, set()).add(aid)
            gap, full, k_in = TRIES[ti]
            dx = fx - float(a.position.x)
            if frames % 600 == 0:   # progress, to see where a run stalls
                print(f"  [{frames}] {name} try {ti + 1} start={t_start} P1 act {aid} x {float(a.position.x):.1f} "
                      f"y {float(a.position.y):.1f} facing {a.facing} | Fox act {fid} x {fx:.1f} y {float(f.position.y):.1f} {pct:.0f}%",
                      flush=True)
            if frames < 120:
                pass
            elif t_start is None:
                away = name == "bair"
                facing_ok = (a.facing == (dx > 0)) != away
                if abs(dx) > gap + 2:
                    c1.tilt_analog(MAIN, 0.72 if dx > 0 else 0.28, 0.5)
                elif not facing_ok:   # tilt toward the side he should face (was inverted, and 0.4/0.6 sits in the dead zone)
                    c1.tilt_analog(MAIN, 0.75 if (dx > 0) != away else 0.25, 0.5)
                elif aid == 14:
                    t_start = frames
            else:
                k = frames - t_start
                if k < (6 if full else 2):
                    c1.press_button(B.BUTTON_X)
                if k == k_in:
                    fwd = 1.0 if a.facing else 0.0
                    st = {"nair": None, "fair": (fwd, 0.5), "bair": (1 - fwd, 0.5), "uair": (0.5, 1.0), "dair": (0.5, 0.0)}[name]
                    if st is None:
                        c1.press_button(B.BUTTON_A)
                    else:
                        c1.tilt_analog(CST, *st)
                if k > 25 and aid in (14, 15, 16, 17, 18):
                    t_start = None
                    ti += 1
                    if name in hit or ti >= len(TRIES):
                        print(f"{name}: states {sorted(came.get(name, []))} -> {hit.get(name, 'no hit in 12 tries')}", flush=True)
                        ni, ti = ni + 1, 0
            c1.flush(); c2.flush()
            if r.crashed:
                print("RESULT: CRASH"); return
        bad = [n for n in names if n not in hit or STATE[n] not in came.get(n, set())]
        print("RESULT:", "OK" if not bad and ni == len(names) else f"FAIL (not hitting or missing: {bad})")
    finally:
        r.stop()


if __name__ == "__main__":
    main()
