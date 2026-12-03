"""Game captures of P1's aerials (v96), to see the animations as they look in game.

Usage: python aerial_shots.py "<iso>" <CLOUD|MARTH> <output prefix> [frames, e.g. 2,5,8,11,14,18,24,32]
P1 full-jumps in place (Fox stands still a little away) and does each aerial in turn; while P1 is in an aerial state
(65-69) the game window is captured on the listed action frames: <prefix>_<air>_f<frame>.png.
"""
import sys
import time

from melee import enums

import harness
import runner

B = enums.Button
MAIN, CST = B.BUTTON_MAIN, B.BUTTON_C
AIRS = [("nair", 65), ("fair", 66), ("bair", 67), ("uair", 68), ("dair", 69)]


def main():
    iso, who, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    want = [int(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else [2, 5, 8, 11, 14, 18, 24, 32]
    harness.DISABLE_CODES = ["$Required: Slippi Online"]
    harness.OFFSCREEN = True
    harness.WIN = (1280, 1056)   # sharper captures
    harness.BLOCKING = True       # game waits for each input, so a capture shows the frame just read
    p1 = (harness.CLOUD_CSS_X, harness.CLOUD_CSS_Y) if who == "CLOUD" else runner.vanilla_css_pos(enums.Character.MARTH)
    r = runner.Runner(iso, prefix)
    try:
        r.start()
        if not r.go_to_match(p1, runner.vanilla_css_pos(enums.Character.FOX)):
            print("RESULT: FAIL (menus)"); return
        c = r.s.c1
        frames, i, t_start, shot, seen = 0, 0, None, set(), []
        t0 = time.time()
        while time.time() - t0 < 150 and i < len(AIRS):
            gs = r.s.console.step()
            if gs is None:
                time.sleep(0.001); continue
            if gs.menu_state not in (enums.Menu.IN_GAME, enums.Menu.SUDDEN_DEATH):
                continue
            frames += 1
            a = gs.players[1]
            aid = a.action.value if hasattr(a.action, "value") else int(a.action)
            c.release_all()
            name, want_id = AIRS[i]
            f_ = gs.players[2]
            dx = float(f_.position.x) - float(a.position.x)
            if frames > 120 and t_start is None:
                if abs(dx) > 16:
                    c.tilt_analog(MAIN, 0.8 if dx > 0 else 0.2, 0.5)          # walk up to Fox so the camera zooms in
                elif a.facing != (dx > 0):
                    c.tilt_analog(MAIN, 0.35 if dx > 0 else 0.65, 0.5)        # face Fox
                elif aid == 14:
                    t_start = frames
            if t_start is not None:
                k = frames - t_start
                if k < 6:
                    c.press_button(B.BUTTON_X)                                   # full jump
                if 12 <= k < 14:
                    fwd = 1.0 if a.facing else 0.0
                    stick = {"nair": None, "fair": (fwd, 0.5), "bair": (1 - fwd, 0.5), "uair": (0.5, 1.0), "dair": (0.5, 0.0)}[name]
                    if stick is None:
                        c.press_button(B.BUTTON_A)
                    else:
                        c.tilt_analog(CST, *stick)
                if aid == want_id and int(a.action_frame) in want and (name, int(a.action_frame)) not in shot:
                    shot.add((name, int(a.action_frame)))
                    r.s.capture_game(f"{prefix}_{name}_f{int(a.action_frame):02d}.png")
                if 65 <= aid <= 69 and aid not in [s_ for s_ in seen]:
                    seen.append(aid)
                if k > 90 and aid == 14:
                    print(f"{name}: wanted {want_id}, seen {seen}, shots {sorted(f for n, f in shot if n == name)}", flush=True)
                    seen, i, t_start = [], i + 1, None
            c.flush()
            if r.crashed:
                print("RESULT: CRASH"); return
        print("RESULT:", "OK" if i == len(AIRS) else f"INCOMPLETE ({i})")
    finally:
        r.stop()


if __name__ == "__main__":
    main()
