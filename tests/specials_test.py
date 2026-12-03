"""Marth's specials on P1, to compare Marth with the Cloud clone (v91).

Usage: python specials_test.py "<iso>" <CLOUD|MARTH> <output prefix>
P1 (facing right): neutral B held to full charge, side B four times (all swings), up B on the ground, then down B
(counter) every 40 frames while P2 (Fox) stands next to him jabbing. Logs P1's action IDs in order, both percents,
and the frames where a counter attack came out, so a Marth run and a Cloud run can be compared line by line.
"""
import sys
import time

from melee import enums

import harness
import runner

B = enums.Button
MAIN = B.BUTTON_MAIN


def main():
    iso, who, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    harness.DISABLE_CODES = ["$Required: Slippi Online"]
    harness.OFFSCREEN = True
    harness.GAME_LOG = True
    r = runner.Runner(iso, prefix)
    r.css_shot = prefix + "_css.png"
    p1 = (harness.CLOUD_CSS_X, harness.CLOUD_CSS_Y) if who == "CLOUD" else runner.vanilla_css_pos(enums.Character.MARTH)
    try:
        r.start()
        ok = False
        for attempt in range(3):
            if r.go_to_match(p1, runner.vanilla_css_pos(enums.Character.FOX)):
                ok = True
                break
            print("menus failed, retry", attempt, flush=True)
            r.stop(); r = runner.Runner(iso, prefix); r.css_shot = prefix + "_css.png"; r.start()
        if not ok:
            print("RESULT: FAIL (menus)"); return
        c1, c2 = r.s.c1, r.s.c2
        frames, seq, last = 0, [], None
        t0 = time.time()
        while time.time() - t0 < 90 and frames < 1000:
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
            c1.release_all(); c2.release_all()
            f_ = frames
            if 130 <= f_ < 215:
                c1.press_button(B.BUTTON_B)                                  # neutral B, held to full charge
            for k, s0 in enumerate((300, 318, 336, 354)):                   # side B, then three more presses forward
                if s0 <= f_ < s0 + 3:
                    c1.tilt_analog(MAIN, 1.0, 0.5); c1.press_button(B.BUTTON_B)
            if 470 <= f_ < 473:
                c1.tilt_analog(MAIN, 0.5, 1.0); c1.press_button(B.BUTTON_B)   # up B
            dx = float(f.position.x) - float(a.position.x)
            if f_ >= 560:
                if abs(dx) > 14:
                    c2.tilt_analog(MAIN, 0.0 if dx > 0 else 1.0, 0.5)         # Fox walks/runs in
                elif f_ % 8 < 2:
                    c2.press_button(B.BUTTON_A)                               # and jabs
                if abs(dx) <= 16 and f_ % 40 < 3:
                    c1.tilt_analog(MAIN, 0.5, 0.0); c1.press_button(B.BUTTON_B)   # down B: counter
            if f_ in (250, 360, 480, 700):
                print(f"f{f_}: P1 {a.percent}% x {float(a.position.x):.1f}  Fox {f.percent}% x {float(f.position.x):.1f}", flush=True)
            c1.flush(); c2.flush()
            if r.crashed:
                print("RESULT: CRASH"); return
        print(f"final: P1 {a.percent}%  Fox {f.percent}%")
        print("P1 actions:", " ".join(seq))
        print(f"RESULT: OK ({frames} frames)")
    finally:
        try:
            import shutil; shutil.copy(r.s.game_log, prefix + "_dolphin.log")
        except Exception:
            pass
        r.stop()


if __name__ == "__main__":
    main()
