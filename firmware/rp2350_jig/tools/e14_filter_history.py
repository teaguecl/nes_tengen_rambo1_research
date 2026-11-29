#!/usr/bin/env python3
"""Experiment E14: does the A12 filter's start value after power-on depend on how long the chip was powered before the cold start (F-085: it depends on the OFF time; F-098: the
counter's start state depends on the powered history)? Method of E4b (f0 from the pulse threshold: with --lead 1, L = 1, the pulse counts from n* = 11 - f0, and is swallowed when
f0 >= 12), found by bisection per condition: ~5 cold starts per condition. Every probe is appended to results/e14_filter_history_<date>.csv at once; USB drops are retried.
Conditions (prehold seconds, `$E000` written during the prehold): the chip is powered for `prehold` s, then the measured cold start (`cold 500`) and the trial.
Usage: python3 -I e14_filter_history.py [--conds 0,10,60,150] [--ack-conds 60,150] [--off 500] [--gap 5] [--out PATH]"""
import argparse, datetime, glob, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pio_host as H
import e4b_poweron as E4B

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")

def wait_port(timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if glob.glob("/dev/ttyACM*"): time.sleep(2.0); return True
        time.sleep(1.0)
    return False

def counted(prehold, ack, n, off, lead=1):
    """One cold start (after the prehold) and one E4b trial: 1 counted, 0 not counted, -1 /IRQ not released before the pulse."""
    j = H.Jig()
    try: j.cmd("oe off"); j.cmd("power off")
    except Exception: pass
    if prehold:
        j.cmd("cold %d" % off, 1, 20.0 + off / 1000.0); j.cmd("oe on"); j.cmd("idle")
        if ack: j.cmd("wr E000 00"); j.cmd("idle")
        time.sleep(prehold); j.cmd("oe off")
    j.cmd("oe off"); j.cmd("cold %d" % off, 1, 20.0 + off / 1000.0); j.cmd("oe on"); j.cmd("idle")
    words, ft = E4B.build(n, k=lead)
    j.load(words); j.run(len(words) + 200, 1.0); cap = j.dump(); j.cmd("idle")
    irq = H.bits(cap, H.OUT_BIT["IRQ"]); i0 = 24 + int(round(ft / H.PIO_NS)) + 2
    before = irq[i0 - 15]; after = irq[i0:i0 + int(4 * 559 / H.PIO_NS)]
    try: j.cmd("oe off"); j.cmd("power off")
    except Exception: pass
    return 0 if all(after) else 1 if before else -1

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--conds", default="0,10,60,150"); ap.add_argument("--ack-conds", default="")
    ap.add_argument("--off", type=int, default=500); ap.add_argument("--gap", type=float, default=5.0)
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "e14_filter_history_%s.csv" % datetime.date.today().strftime("%Y%m%d"))); a = ap.parse_args()
    conds = [(int(c), False) for c in a.conds.split(",") if c] + [(int(c), True) for c in a.ack_conds.split(",") if c]
    new = not os.path.exists(a.out)
    with open(a.out, "a") as f:
        if new: f.write("time,prehold_s,ack,n,counted\n"); f.flush()
        def probe(prehold, ack, n):
            for attempt in range(3):
                try: r = counted(prehold, ack, n, a.off)
                except Exception as e:
                    print("  USB/serial error (%s): waiting for the port" % type(e).__name__, flush=True)
                    if not wait_port(): return None
                    continue
                f.write("%s,%d,%d,%d,%d\n" % (datetime.datetime.now().isoformat(timespec="seconds"), prehold, int(ack), n, r)); f.flush()
                time.sleep(a.gap); return r
            return None
        for prehold, ack in conds:
            r = probe(prehold, ack, 11)
            if r is None: print("prehold %d s ack %d: no result" % (prehold, int(ack)), flush=True); continue
            if r != 1: print("prehold %d s ack %d: the pulse is swallowed at n = 11 (f0 >= 12) or /IRQ was not released (%d)" % (prehold, int(ack), r), flush=True); continue
            lo, hi = 0, 11
            while lo < hi:
                mid = (lo + hi) // 2; r = probe(prehold, ack, mid)
                if r is None: break
                if r == 1: hi = mid
                else: lo = mid + 1
            print("prehold %3d s ack %d: n* = %d  ->  f0 = %d" % (prehold, int(ack), lo, 11 - lo), flush=True)

if __name__ == "__main__": main()
