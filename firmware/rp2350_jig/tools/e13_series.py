#!/usr/bin/env python3
"""E13 as a robust series (the adapter's USB link drops during long runs, F-081/F-098): conditions are interleaved round-robin, every start is appended to a CSV the moment it
finishes, and after a USB drop the script waits for the port to come back and retries that start (up to 3 times). Safe to stop and re-run: it only appends.
Conditions (prehold seconds, release /IRQ with $E000 during the prehold): see CONDS. Output: results/e13_counter_spread_<date>.csv  (time, prehold_s, ack, first_fall, attempts).
Usage: python3 -I e13_series.py [--rounds 1] [--off 500] [--out PATH]"""
import argparse, datetime, glob, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pio_host as H
import e13_counter_spread as E13

CONDS = [(0, False), (10, False), (60, True), (150, True), (150, False)]
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")

class A: pass

def wait_port(timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if glob.glob("/dev/ttyACM*"): time.sleep(2.0); return True
        time.sleep(1.0)
    return False

def one(prehold, ack, off):
    a = A(); a.prehold = prehold; a.ack = ack; a.off = off; a.activity = "none"; a.cycles = 1400
    j = H.Jig()
    try: j.cmd("oe off"); j.cmd("power off")
    except Exception: pass
    try: return E13.one_start(j, a)
    finally:
        try: j.cmd("idle"); j.cmd("oe off"); j.cmd("power off")
        except Exception: pass

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--rounds", type=int, default=1); ap.add_argument("--off", type=int, default=500)
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "e13_counter_spread_%s.csv" % datetime.date.today().strftime("%Y%m%d"))); a = ap.parse_args()
    new = not os.path.exists(a.out)
    with open(a.out, "a") as f:
        if new: f.write("time,prehold_s,ack,first_fall,attempts\n"); f.flush()
        for r in range(a.rounds):
            for prehold, ack in CONDS:
                val = None; attempts = 0
                while attempts < 3 and val is None:
                    attempts += 1
                    try: val = one(prehold, ack, a.off)
                    except Exception as e:
                        print("  USB/serial error (%s): waiting for the port" % type(e).__name__, flush=True)
                        if not wait_port(): break
                if val is not None: f.write("%s,%d,%d,%s,%d\n" % (datetime.datetime.now().isoformat(timespec="seconds"), prehold, int(ack), val, attempts)); f.flush()      # failed starts are not recorded
                print("round %d prehold %3d s ack %d -> %s (attempts %d)" % (r + 1, prehold, int(ack), val, attempts), flush=True)

if __name__ == "__main__": main()
