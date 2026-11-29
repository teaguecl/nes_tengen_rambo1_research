#!/usr/bin/env python3
"""Experiment E13: the spread of the first /IRQ fall after power-on (F-088, F-097) against what happens between the power-on and the first M2 cycle.
e8 (nothing between) gave M2 fall number 1019 in 17 of 17 starts; E11 (CPU A13/A14 and PPU lines toggled, outputs read) gave 1015 to 1019. Activities:
  none   : `cold`, `oe on`, `idle`, then the F-088 sequence ($E000, $E001, idle cycles)
  a1314  : CPU A13 and A14 toggled through 00, 10, 01, 11 (ROMSEL high: no decode) before the sequence
  ppu    : PPU A10, A11, A12 toggled through all eight combinations before the sequence
  out    : `out` (read the outputs through the 541s) 12 times, nothing driven
  all    : a1314 + ppu + out (what E11 did)
--prehold S: power the chip for S seconds before the measured cold start (history); --ack: release /IRQ ($E000) during that time.
Usage: python3 -I e13_counter_spread.py --activity none|a1314|ppu|out|all [--repeat 5] [--off 500] [--cycles 1400] [--prehold S] [--ack]"""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pio_host as H
import e8_poweron_counter as E8

def activity(j, kind):
    if kind in ("a1314", "all"):
        for a13, a14 in ((0, 0), (1, 0), (0, 1), (1, 1)): j.cmd("set A13 %d" % a13); j.cmd("set A14 %d" % a14)
        j.cmd("idle")
    if kind in ("ppu", "all"):
        for v in range(8): j.cmd("ppu %d %d %d" % (v >> 2 & 1, v >> 1 & 1, v & 1))
        j.cmd("idle")
    if kind in ("out", "all"):
        for _ in range(12): j.cmd("out")

def one_start(j, a):
    if a.prehold:                                   # history: power the chip for `prehold` s first, optionally with /IRQ released ($E000), then the measured cold start
        j.cmd("oe off"); j.cmd("cold %d" % a.off, 1, 20.0 + a.off / 1000.0); j.cmd("oe on"); j.cmd("idle")
        if a.ack: j.cmd("wr E000 00"); j.cmd("idle")
        time.sleep(a.prehold)
    j.cmd("oe off"); j.cmd("cold %d" % a.off, 1, 20.0 + a.off / 1000.0); j.cmd("oe on"); j.cmd("idle")
    activity(j, a.activity)
    E8.GAP = 17; E8.A12HIGH = False
    done = 0; first = True; falls = 0
    while done < a.cycles:
        n = min(560, a.cycles - done); w, t, _ = E8.chunk_idle(first, n)
        words = w.render(t + 200); j.load(words); j.run(len(words) + 200, 1.0); cap = j.dump(); j.cmd("idle")
        irq = H.bits(cap, H.OUT_BIT["IRQ"]); fall = [i for i in H.edges(irq) if not irq[i]]
        if fall: return falls + int(((fall[0] - 26) * H.PIO_NS - 300.0) / E8.P) + 1
        falls += n + (2 if first else 0); done += n; first = False
    return None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--activity", default="none", choices=["none", "a1314", "ppu", "out", "all"])
    ap.add_argument("--repeat", type=int, default=5); ap.add_argument("--prehold", type=float, default=0.0); ap.add_argument("--ack", action="store_true"); ap.add_argument("--off", type=int, default=500); ap.add_argument("--cycles", type=int, default=1400); a = ap.parse_args()
    j = H.Jig(); res = [one_start(j, a) for _ in range(a.repeat)]
    print("activity %-6s off %4d ms prehold %5.0f s%s: first /IRQ fall (M2 fall number): %s" % (a.activity, a.off, a.prehold, " (+ $E000)" if a.ack else "", res))
    j.cmd("idle"); j.cmd("oe off"); j.cmd("power off")

if __name__ == "__main__": main()
