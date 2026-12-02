"""Cloud costume (Marth costume 6) in game: capture poses through a scripted input list.

Usage: python cloud_test.py "<iso>" <output prefix> [--costume N] [--big]
P1 = Marth with N presses of Y on the select screen (5 = 6th costume), P2 = Fox standing still. Captures at the frames in
SCRIPT and logs P1's action sequence.
"""
import sys
import time

from melee import enums

import harness
import runner

B = enums.Button
MAIN, CSTICK = B.BUTTON_MAIN, B.BUTTON_C
# (start frame, end frame, input) ; captures listed separately
SCRIPT = [
    (130, 170, lambda c: c.tilt_analog(MAIN, 0.75, 0.5)),            # walk right
    (230, 233, lambda c: c.tilt_analog(CSTICK, 1.0, 0.5)),           # forward smash
    (320, 323, lambda c: c.tilt_analog(CSTICK, 0.5, 1.0)),           # up smash
    (400, 403, lambda c: c.tilt_analog(CSTICK, 0.5, 0.0)),           # down smash
    (480, 483, lambda c: c.press_button(B.BUTTON_X)),                # jump
    (490, 493, lambda c: c.tilt_analog(CSTICK, 1.0, 0.5)),           # forward air
    (580, 640, lambda c: c.press_button(B.BUTTON_R)),                # shield
    (680, 683, lambda c: c.tilt_analog(MAIN, 0.5, 1.0)),             # taunt? (d-pad up below)
    (760, 763, lambda c: c.press_button(B.BUTTON_B)),                # neutral B
    (900, 905, lambda c: c.tilt_analog(MAIN, 0.0, 0.5)),             # turn / walk left
    (905, 960, lambda c: c.tilt_analog(MAIN, 0.2, 0.5)),
]
SHOTS = {125: "idle", 150: "walk", 241: "fsmash_a", 246: "fsmash_b", 330: "usmash_a", 336: "usmash_b", 410: "dsmash",
         497: "fair", 600: "shield", 690: "jumpsquat", 775: "neutralb", 940: "walkleft", 1000: "idle2"}


def main():
    iso, prefix = sys.argv[1], sys.argv[2]
    costume = int(sys.argv[sys.argv.index("--costume") + 1]) if "--costume" in sys.argv else 5
    harness.DISABLE_CODES = ["$Required: Slippi Online"]
    harness.OFFSCREEN = True
    harness.GAME_LOG = True
    if "--big" in sys.argv:
        harness.WIN = (1280, 1000)
    r = runner.Runner(iso, prefix)
    r.costume_target = {1: costume}
    r.css_shot = prefix + "_css.png"
    try:
        r.start()
        if not r.go_to_match(runner.vanilla_css_pos(enums.Character.MARTH), runner.vanilla_css_pos(enums.Character.FOX)):
            print("RESULT: FAIL (menus)"); return
        c = r.s.c1
        frames, last, seq = 0, None, []
        t0 = time.time()
        tshot = time.time()
        while time.time() - t0 < 120 and frames < 1010:
            if time.time() - tshot > 6:
                tshot = time.time()
                cap = r.s.capture_game(f"{prefix}_t{int(tshot - t0)}.png")
                print(f"t+{tshot - t0:.0f}s frames {frames} scene {r.scene()}", cap, flush=True)
                if cap is None or frames == 0:
                    import win32gui, win32process
                    def cb(h, _):
                        if win32process.GetWindowThreadProcessId(h)[1] == r.s.pid and win32gui.IsWindowVisible(h):
                            texts = []
                            win32gui.EnumChildWindows(h, lambda c, __: texts.append(win32gui.GetWindowText(c)) or True, None)
                            print("  window:", repr(win32gui.GetWindowText(h)), [t for t in texts if t][:6], flush=True)
                    win32gui.EnumWindows(cb, None)
                    r.s.screenshot(f"{prefix}_hang.png")
                    try:
                        import shutil; shutil.copy(r.s.game_log, prefix + "_dolphin.log")
                    except Exception as e:
                        print("log copy failed", e)
                    if time.time() - t0 > 20:
                        break
            gs = r.s.console.step()
            if gs is None:
                time.sleep(0.001); continue
            if gs.menu_state not in (enums.Menu.IN_GAME, enums.Menu.SUDDEN_DEATH):
                continue
            frames += 1
            a = gs.players[1]
            act = a.action.name if hasattr(a.action, "name") else str(a.action)
            if act != last:
                seq.append(f"{act}@{frames}"); last = act
            c.flush(); c.release_all()
            for s, e, fn in SCRIPT:
                if s <= frames < e:
                    fn(c)
            if frames in SHOTS:
                print("capture", SHOTS[frames], act, r.s.capture_game(f"{prefix}_{SHOTS[frames]}.png"), flush=True)
            if r.crashed:
                print("RESULT: CRASH"); return
        print("P1 costume byte", r.m.read(0x803F0E08, 4).hex() if hasattr(r, "m") else "?")
        print("P1 action sequence:", " ".join(seq))
        print(f"RESULT: OK ({frames} frames)")
    finally:
        r.stop()


if __name__ == "__main__":
    main()
