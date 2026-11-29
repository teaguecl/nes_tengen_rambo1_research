#!/usr/bin/env python3
"""Experiment E12: what is the $8000 register after a cold start? The model assumed index 0, P = 0 (only K is visible at power-on, F-003). The die netlist with 'every DFF powers up 1,
every latch 0' predicts index F, P = 1 (and C = 1, not observable): a $8001 write BEFORE any $8000 write then lands in RF, so PRG at $8000 reads the data (P = 1: RF is the $8000 window) and CHR is unchanged.
Per start: `cold`, `oe on`, `wr 8001 05` (no $8000 write), then PRG A17..A13 with CPU A13/A14 = 00, 10, 01, 11 and CHR with PPU A12/A10 combinations.
Usage: python3 -I e12_poweron_index.py [--repeat 4] [--data 05] [--off 500]"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pio_host as H
OUT = re.compile(r"CHR A17\.\.A10 = (\d{8})\s+PRG A17\.\.A13 = (\d{5})\s+CE (\d)\s+CIRAM (\d)\s+IRQ (\d)")
def out(j): return OUT.search(" ".join(j.cmd("out"))).groups()
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--repeat", type=int, default=4); ap.add_argument("--data", default="05"); ap.add_argument("--off", type=int, default=500); a = ap.parse_args()
    j = H.Jig()
    print("cold start, then $8001 <- %s with NO $8000 write | PRG at $8000,$A000,$C000,$E000 | CHR A17..A10 at (A12,A10) = 00,01,10,11" % a.data)
    for i in range(a.repeat):
        j.cmd("oe off"); j.cmd("cold %d" % a.off, 1, 20.0 + a.off / 1000.0); j.cmd("oe on"); j.cmd("idle")
        j.cmd("wr 8001 %s" % a.data); j.cmd("idle")
        prg = []
        for a13, a14 in ((0, 0), (1, 0), (0, 1), (1, 1)):
            j.cmd("set A13 %d" % a13); j.cmd("set A14 %d" % a14); prg.append("%02X" % int(out(j)[1], 2))
        j.cmd("idle"); chr_ = []
        for a12, a10 in ((0, 0), (0, 1), (1, 0), (1, 1)):
            j.cmd("ppu %d 0 %d" % (a12, a10)); chr_.append("%02X" % int(out(j)[0], 2))
        print("  %d: PRG %s  CHR %s" % (i + 1, prg, chr_))
    j.cmd("idle"); j.cmd("oe off"); j.cmd("power off")
if __name__ == "__main__": main()
