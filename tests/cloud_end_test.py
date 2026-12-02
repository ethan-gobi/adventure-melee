"""Cloud costume to the end of a match: entry captures, Fox self-destructs every stock, results screen.

Usage: python cloud_end_test.py "<iso>" <output prefix> [--costume N]
P1 = Marth costume N (default 5 = Cloud) stands still; P2 = Fox runs off the right edge (and drops off the respawn
platform) until his stocks are gone. Captures ENTRY frames, an idle frame, then the screen every few seconds after the
match ends (GAME!, win pose / results). The game's own log is copied if anything goes wrong.
"""
import shutil
import sys
import time

from melee import enums

import harness
import runner

B = enums.Button
MAIN = B.BUTTON_MAIN


def main():
    iso, prefix = sys.argv[1], sys.argv[2]
    costume = int(sys.argv[sys.argv.index("--costume") + 1]) if "--costume" in sys.argv else 5
    harness.DISABLE_CODES = ["$Required: Slippi Online"]
    harness.OFFSCREEN = True
    harness.GAME_LOG = True
    harness.WIN = (1280, 1000)
    r = runner.Runner(iso, prefix)
    r.costume_target = {1: costume}
    try:
        r.start()
        if not r.go_to_match(runner.vanilla_css_pos(enums.Character.MARTH), runner.vanilla_css_pos(enums.Character.FOX)):
            print("RESULT: FAIL (menus)"); return
        c2 = r.s.c2
        frames, ended, t_end, shots = 0, False, None, 0
        t0 = time.time()
        stocks = None
        while time.time() - t0 < 150:
            if ended:
                if time.time() - t_end > shots * 2.5 and shots < 8:
                    print("after-match capture", shots, r.scene(), r.s.capture_game(f"{prefix}_end{shots}.png"), flush=True)
                    shots += 1
                if shots >= 8:
                    break
                c2.release_all(); c2.flush()
                time.sleep(0.05)
                continue
            gs = r.s.console.step()
            if gs is None:
                time.sleep(0.001)
                if r.scene() != (2, 2) and frames > 100:
                    ended, t_end = True, time.time(); print("scene left the match:", r.scene(), "at frame", frames, flush=True)
                continue
            if gs.menu_state not in (enums.Menu.IN_GAME, enums.Menu.SUDDEN_DEATH):
                if frames > 100:
                    ended, t_end = True, time.time(); print("menu state", gs.menu_state, "at frame", frames, flush=True)
                continue
            frames += 1
            a, f = gs.players[1], gs.players[2]
            if f.stock != stocks:
                stocks = f.stock; print("Fox stocks", stocks, "frame", frames, flush=True)
            if frames in (10, 30, 50, 140):
                print("capture", frames, a.action.name, r.s.capture_game(f"{prefix}_f{frames}.png"), flush=True)
            c2.flush(); c2.release_all()
            if frames > 150:
                c2.tilt_analog(MAIN, 1.0, 0.5) if frames % 90 < 80 else c2.tilt_analog(MAIN, 0.5, 0.0)   # run right; a down press drops off the respawn platform
            if r.crashed:
                print("RESULT: CRASH"); break
        print(f"frames {frames}, match ended: {ended}")
        print("RESULT:", "OK" if ended and shots >= 8 else "INCOMPLETE")
    finally:
        try:
            shutil.copy(r.s.game_log, prefix + "_dolphin.log")
        except Exception:
            pass
        r.stop()


if __name__ == "__main__":
    main()
