#!/usr/bin/env python3
"""Which sequential cells' power-on values are observable? Flip each cell's start value (from the rule state + POWERON_A) and run a battery of power-on stimuli through the Verilog model
(real start state, jig first-cycle edge); a cell is 'observable' if any pin differs from the baseline in any cycle. Run with python3 -I. Provenance: [S][U] (netlist, assumed cells).
Batteries: image (PRG windows, CHR/CIRAM combinations, a $8001 write, reads), counter (the first expiry after $E000, $E001), A12 (A12 mode with a short low period, pulses, a mode switch)."""
import sys, os, json, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import poweron as po, simcompare as sc

def batteries():
    img = sc.Stim()
    for a in (0x8000, 0xA000, 0xC000, 0xE000): img.R(a)
    for a12 in (0, 1):
        for a10 in (0, 1):
            for a11 in (0, 1): img.cyc("I", 0x8000, 0, a12, a10, a11)
    img.W(0x8001, 0x05)
    for a in (0x8000, 0xA000, 0xC000, 0xE000): img.R(a)
    img.W(0x8000, 0x00); img.W(0x8001, 0x33); img.W(0xA000, 0x01)
    for a in (0x8000,): img.R(a)
    for a12 in (0, 1):
        for a10 in (0, 1): img.cyc("I", 0x8000, 0, a12, a10, 1)
    cnt = sc.Stim(); cnt.W(0xE000, 0); cnt.W(0xE001, 0); cnt.idle(1100)
    a12 = sc.Stim(); a12.W(0xE000, 0); a12.W(0xC000, 0); a12.W(0xE001, 0); a12.W(0xC001, 0); a12.idle(5)
    for _ in range(6): a12.idle(2, a12=1); a12.idle(8, a12=0)
    a12.idle(12); a12.W(0xC001, 1); a12.idle(40)
    return {"image": img, "counter": cnt, "a12": a12}

def main():
    base = po.rule_state(po.POWERON_A); bat = batteries()
    ref = {k: po.run(base, s, defines=po.NOCAP, prefall=True) for k, s in bat.items()}
    nl = json.load(open(os.path.join(po.ROOT, "docs", "netlist", "rambo1_netlist.json")))
    seen = collections.defaultdict(list); quiet = []
    for cell in sorted(base):
        init = dict(base); init[cell] = 1 - base[cell]
        hit = []
        for k, s in bat.items():
            o = po.run(init, s, defines=po.NOCAP, prefall=True)
            if o != ref[k]: hit.append(k)
        (seen[tuple(hit)] if hit else quiet).append(cell) if hit else quiet.append(cell)
    print(f"{len(base)} sequential cells; flipping one start value changes a pin in:")
    for k, v in sorted(seen.items(), key=lambda kv: -len(kv[1])):
        print(f"  battery {'+'.join(k)}: {len(v)} cells: " + " ".join(f"{c}({nl['insts'][c]['type']})" for c in v))
    print(f"  no pin changes in any battery: {len(quiet)} cells")
    json.dump({"observable": {"+".join(k): v for k, v in seen.items()}, "quiet": quiet}, open(os.path.join(po.ROOT, "docs", "netlist", "poweron_observability.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
