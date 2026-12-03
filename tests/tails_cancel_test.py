"""Air up B (Tails carry) ended early: Tails must fly off instead of vanishing (v90).

Usage: python tails_cancel_test.py "<iso>" <output prefix>
Sonic (P1) jumps and uses up B; 30 frames into the carry he shield-cancels with R. Logs, for 20 frames after the
cancel, P1's state and where the game puts Tails' body (bone 62) and tails (bone 60) relative to Sonic's root, read
from the joints' world matrices.
"""
import struct
import sys
import time

from melee import enums

import harness
import runner

B = enums.Button
MAIN = B.BUTTON_MAIN


def probe(m):
    g = m.u32(0x80453080 + 0xB0)
    fd = m.u32(g + 0x2C)
    arr = m.u32(fd + 0x5E8)
    w = {}
    for b in (0, 60, 62):
        j = m.u32(arr + b * 0x10)
        mt = struct.unpack(">12f", m.read(j + 0x44, 48))
        w[b] = (mt[3], mt[7], mt[11])
    state = m.u32(fd + 0x10)
    return state, w


def main():
    iso, prefix = sys.argv[1], sys.argv[2]
    harness.DISABLE_CODES = ["$Required: Slippi Online"]
    harness.OFFSCREEN = True
    r = runner.Runner(iso, prefix)
    try:
        r.start()
        if not r.go_to_match((harness.SONIC_CSS_X, harness.SONIC_CSS_Y), runner.vanilla_css_pos(enums.Character.FOX)):
            print("RESULT: FAIL (menus)"); return
        c = r.s.c1
        frames, rows, seq, last = 0, [], [], None
        t0 = time.time()
        while time.time() - t0 < 60 and frames < 500:
            gs = r.s.console.step()
            if gs is None:
                time.sleep(0.001); continue
            if gs.menu_state not in (enums.Menu.IN_GAME, enums.Menu.SUDDEN_DEATH):
                continue
            frames += 1
            a = gs.players[1]
            act = a.action.name if hasattr(a.action, "name") else str(a.action)
            c.release_all()
            k = frames - 150
            if 0 <= k < 4:
                c.press_button(B.BUTTON_X)
            if 22 <= k < 25:
                c.press_button(B.BUTTON_B); c.tilt_analog(MAIN, 0.5, 1.0)
            kk = k - 22
            if 30 <= kk < 34:
                c.press_button(B.BUTTON_R)
            if kk >= 0:
                if act != last:
                    seq.append(f"{act}@{kk}"); last = act
                if 26 <= kk <= 50:
                    st, w = probe(r.m)
                    rel = lambda b: tuple(round(w[b][i] - w[0][i], 1) for i in range(3))   # noqa: E731
                    rows.append(f"kk {kk:3} state {st:3} {act:18} Tails body {rel(62)}  tails {rel(60)}")
                if kk > 120:
                    break
            c.flush()
        print("\n".join(rows))
        print("actions:", " ".join(seq))
        print("RESULT: OK")
    finally:
        r.stop()


if __name__ == "__main__":
    main()
