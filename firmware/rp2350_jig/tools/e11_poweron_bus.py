#!/usr/bin/env python3
"""Experiment E11: does the data bus at the supply rise set the power-on state? (hypothesis H-PO, docs/die_schematics.md section 12; F-095: two Mega-jig jumper tests on D0 showed no change.)
Variant `control`: `cold` (the supply rises with D0-D7 released, held at $FF by the cart's pull-ups). Variant `low`: `coldlow` (firmware 0.5): the supply rises with EVERY stimulus line,
D0-D7 included, driven low. The netlist model predicts for `low`: PRG banks $00 in the three switchable windows ($E000 stays $1F), K = 0 (CHR A10 follows PPU A10 in the A12 = 1 window),
and no CPU-mode counter (D0 = 0 selects A12 mode): no /IRQ in 1400 idle cycles after $E000, $E001. `control` must show the documented power-on state ($1F, CHR 0, /IRQ falls at M2 fall 1018 or 1019).
Before any bus write the script reads PRG A17..A13 with CPU A13/A14 = 00, 10, 01, 11 and CHR with PPU A12/A11/A10 combinations, then runs the F-088 sequence ($E000, $E001, idle cycles).
Usage: python3 -I e11_poweron_bus.py --variant control|low [--repeat 1] [--off 500] [--cycles 1400]"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pio_host as H
import e8_poweron_counter as E8

OUT = re.compile(r"CHR A17\.\.A10 = (\d{8})\s+PRG A17\.\.A13 = (\d{5})\s+CE (\d)\s+CIRAM (\d)\s+IRQ (\d)")

def out(j):
    m = OUT.search(" ".join(j.cmd("out")))
    return None if not m else (m.group(1), int(m.group(2), 2), int(m.group(4)), int(m.group(5)))

def static_reads(j):
    res = {"prg": {}, "chr": {}}
    for name, (a13, a14) in (("8000", (0, 0)), ("A000", (1, 0)), ("C000", (0, 1)), ("E000", (1, 1))):
        j.cmd("set A13 %d" % a13); j.cmd("set A14 %d" % a14); res["prg"][name] = out(j)
    j.cmd("idle")
    for a12 in (0, 1):
        for a10 in (0, 1):
            j.cmd("ppu %d 0 %d" % (a12, a10)); res["chr"][(a12, a10)] = out(j)
    j.cmd("idle")
    res["irq0"] = out(j)[3] if out(j) else None
    return res

def one_start(j, a):
    j.cmd("oe off")
    if a.variant == "control":
        j.cmd("cold %d" % a.off, 1, 20.0 + a.off / 1000.0); j.cmd("oe on"); j.cmd("idle")
    else:
        j.cmd("coldlow %d 200" % a.off, 1, 20.0 + a.off / 1000.0)           # leaves power ON and drivers ON at idle
    r = static_reads(j)
    prg = {k: ("$%02X" % v[1]) for k, v in r["prg"].items()}
    chr_ = {"A12=%d A10=%d" % k: v[0] for k, v in r["chr"].items()}
    ciram = {"A12=%d A10=%d" % k: v[2] for k, v in r["chr"].items()}
    print("  /IRQ before any write: %s (0 = asserted)" % r["irq0"]); print("  PRG A17..A13 at the windows:", prg)
    print("  CHR A17..A10:", chr_); print("  CIRAM A10:", ciram)
    # the F-088 sequence: $E000, $E001, then idle cycles in chunks
    E8.GAP = 17; E8.A12HIGH = False
    class A: pass
    b = A(); b.mode = "idle"; b.cycles = a.cycles; b.pulses = 0; b.off = a.off
    done = 0; first = True; result = None; falls = 0
    while result is None and done < b.cycles:
        n = min(560, b.cycles - done); w, t, _ = E8.chunk_idle(first, n)
        words = w.render(t + 200); j.load(words); j.run(len(words) + 200, 1.0); cap = j.dump(); j.cmd("idle")
        irq = H.bits(cap, H.OUT_BIT["IRQ"]); fall = [i for i in H.edges(irq) if not irq[i]]
        if fall:
            tt = (fall[0] - 26) * H.PIO_NS
            result = falls + int((tt - 300.0) / E8.P) + 1
        falls += n + (2 if first else 0); done += n; first = False
    print("  first /IRQ fall: %s" % (("M2 fall number %d (the $E000 write is number 1)" % result) if result else "none in %d cycles" % done))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--variant", required=True, choices=["control", "low"]); ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--off", type=int, default=500); ap.add_argument("--cycles", type=int, default=1400); a = ap.parse_args()
    j = H.Jig()
    for r in range(a.repeat):
        print("start %d, variant %s (off %d ms):" % (r + 1, a.variant, a.off)); one_start(j, a)
    j.cmd("idle"); j.cmd("oe off"); j.cmd("power off")

if __name__ == "__main__": main()
