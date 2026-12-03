"""Marth-style aerials on P1 next to a standing Fox, to compare Cloud with Marth (v94).

Usage: python aerials_test.py "<iso>" <CLOUD|MARTH> <output prefix>
P1 walks up to Fox, then short-hops each aerial in turn (neutral, forward, back, up, down; back air facing away).
Logs P1's action IDs, Fox's percent after each aerial, and whether each aerial ended in a landing or was interrupted.
"""
import sys
import time

from melee import enums

import harness
import runner

B = enums.Button
MAIN, CST = B.BUTTON_MAIN, B.BUTTON_C
AIRS = [("nair", "A", None), ("fair", "C", (1.0, 0.5)), ("bair", "C", (0.0, 0.5)), ("uair", "C", (0.5, 1.0)), ("dair", "C", (0.5, 0.0))]


def main():
    iso, who, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    harness.DISABLE_CODES = ["$Required: Slippi Online"]
    harness.OFFSCREEN = True
    harness.GAME_LOG = True
    p1 = (harness.CLOUD_CSS_X, harness.CLOUD_CSS_Y) if who == "CLOUD" else runner.vanilla_css_pos(enums.Character.MARTH)
    r = runner.Runner(iso, prefix)
    try:
        r.start()
        ok = False
        for attempt in range(3):
            if r.go_to_match(p1, runner.vanilla_css_pos(enums.Character.FOX)):
                ok = True
                break
            r.stop(); r = runner.Runner(iso, prefix); r.start()
        if not ok:
            print("RESULT: FAIL (menus)"); return
        c = r.s.c1
        frames, seq, last, i, t_start, results = 0, [], None, 0, None, []
        pct0 = 0.0
        t0 = time.time()
        while time.time() - t0 < 120 and frames < 1500 and i < len(AIRS):
            gs = r.s.console.step()
            if gs is None:
                time.sleep(0.001); continue
            if gs.menu_state not in (enums.Menu.IN_GAME, enums.Menu.SUDDEN_DEATH):
                continue
            frames += 1
            a, f = gs.players[1], gs.players[2]
            aid = a.action.value if hasattr(a.action, "value") else int(a.action)
            if aid != last:
                seq.append(f"{aid}@{frames}"); last = aid
            c.release_all()
            dx = float(f.position.x) - float(a.position.x)
            name, btn, stick = AIRS[i]
            want_away = name == "bair"
            if frames < 120:
                pass
            elif t_start is None:
                gap = abs(dx)
                facing_ok = (a.facing == (dx > 0)) != want_away
                if gap > 9:
                    c.tilt_analog(MAIN, 0.75 if dx > 0 else 0.25, 0.5)            # walk in
                elif not facing_ok:
                    c.tilt_analog(MAIN, 0.3 if dx > 0 else 0.7, 0.5)              # turn (back air: face away)
                elif aid == 14 and f.action.value in (14,):                       # both standing: go
                    t_start, pct0 = frames, float(f.percent)
            else:
                k = frames - t_start
                if k < 2:
                    c.press_button(B.BUTTON_X)                                    # jump
                if k == 8:
                    if btn == "A":
                        c.press_button(B.BUTTON_A)
                    else:   # v96: forward/back relative to where P1 faces (v95 run: a forward air came out as a back air)
                        fx = stick[0] if a.facing else 1.0 - stick[0]
                        c.tilt_analog(CST, fx, stick[1])
                if k > 70 and aid == 14:
                    results.append(f"{name}: Fox +{float(f.percent) - pct0:.1f}%")
                    print(results[-1], flush=True)
                    i += 1; t_start = None
            c.flush()
            if r.crashed:
                print("RESULT: CRASH"); return
        print("P1 actions:", " ".join(seq))
        want = {"nair": 65, "fair": 66, "bair": 67, "uair": 68, "dair": 69}
        seen = {int(x.split("@")[0]) for x in seq}
        missing = [n for n, a_ in want.items() if a_ not in seen]
        dmg = sum(1 for x in results if not x.endswith("+0.0%"))
        ok = i == len(AIRS) and not missing and dmg >= 3
        print("RESULT:", "OK" if ok else f"FAIL (aerials done {i}, states missing {missing}, aerials that did damage {dmg})")
    finally:
        r.stop()


if __name__ == "__main__":
    main()
