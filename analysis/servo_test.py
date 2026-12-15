"""Quick servo-in-housing check: small steps down from 1500 us and back.

Prints pot voltage and current at each step. Stops and goes back to the start
if the current stays high after a move (fingers straining against something).

Lower pulse = closing. 1500 us was the widest gap, so this never goes above --start.

    python analysis/servo_test.py                 # 1500 -> 1300 -> 1500, 25 us steps
    python analysis/servo_test.py --low 1200      # go further toward closed
    python analysis/servo_test.py --mock          # try it without hardware
"""
import argparse

from pico_link import PicoLink

DIVIDER = 2.0           # 11k/11k on the feedback line
SETTLED_LIMIT_MA = 150  # still pulling this much after settling = straining
PEAK_LIMIT_MA = 1000    # free moves peak around 600 mA


def step(link, us, settle_s):
    link.command("pulse %d" % us)
    raws, mas, _ = link.sample(settle_s)
    tail = max(1, len(raws) // 5)            # last 20%: after the move has finished
    pot_v = sum(raws[-tail:]) / tail / 4095 * 3.3 * DIVIDER
    settled = sum(mas[-tail:]) / tail
    return pot_v, settled, max(mas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=1500)
    ap.add_argument("--low", type=int, default=1300)
    ap.add_argument("--step", type=int, default=25)
    ap.add_argument("--settle", type=float, default=0.5)
    ap.add_argument("--mock", action="store_true")
    a = ap.parse_args()
    if a.low >= a.start:
        ap.error("--low must be below --start")
    a.low = max(a.low, 1000)                 # don't go below 1000 us from this script

    down = list(range(a.start, a.low - 1, -a.step))
    path = down + down[-2::-1]               # down, then back up to the start

    link = PicoLink(mock=a.mock)
    print("pulse_us  pot_V  settled_mA  peak_mA")
    try:
        for us in path:
            v, settled, peak = step(link, us, a.settle)
            print("%7d  %5.2f  %10.0f  %7.0f" % (us, v, settled, peak))
            if settled > SETTLED_LIMIT_MA or peak > PEAK_LIMIT_MA:
                print("STOP: current too high at %d us. Going back to %d us." % (us, a.start))
                break
    except KeyboardInterrupt:
        print("\nInterrupted. Going back to %d us." % a.start)
    finally:
        link.command("pulse %d" % a.start)
        link.send("stream 0")
        link.ser.close()                      # not link.close(): that sends `open`


if __name__ == "__main__":
    main()
