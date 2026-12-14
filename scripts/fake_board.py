"""fake_board.py - writes what the real board will print (same protocol), from SIMULATED sweeps.
Lets you test serial_logger.py and the analysis scripts before any hardware exists.
  python scripts\\fake_board.py healthy 5 [seed] > data\\example_board_output.txt
"""
import sys
import numpy as np
from iv_models import make_sweep


def sw_line(sid, s):
    ref_code = int(round(s["ref_current_A"] * 2.2 / (3.3 / 4096)))      # 2.2 ohm burden resistor
    nums = [sid, ref_code, 1500, len(s["vcode"])] + \
           [int(x) for x in s["vcode"]] + [int(x) for x in s["icode"]]
    return "SW," + ",".join(str(x) for x in nums) + f"*{sum(nums) % 65536}"


if __name__ == "__main__":
    label, count = sys.argv[1], int(sys.argv[2])
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    rng = np.random.default_rng(seed)
    print("boot: fake board v0 (simulated)")
    for sid in range(count):
        print(sw_line(sid, make_sweep(label, rng)))
