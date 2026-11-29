#!/usr/bin/env python3
"""Replay the bus traffic of a test ROM through the Verilog netlist and compare it, cycle by cycle, with the reference model. Run with python3 -I.

    python3 -I rom/tools/hwsim.py rom/build/g4_cpu_irq.nes --model ref --quiet --record /tmp/g4.json     # records the mapper's input events
    python3 -I tools/netlist/rom_replay.py /tmp/g4.json [--max-cycles N]

The recording has every register write (cycle, address, data) and every PPU A12 change that the ROM caused while it ran on the reference model, so the stimulus is exactly what a
console-verified ROM produces. Each CPU cycle becomes one bus cycle: a write cycle where the ROM wrote, otherwise an idle cycle whose CPU A13/A14 and PPU A10/A11 rotate so that all PRG
windows and CHR/mirroring quadrants are looked at continuously. Compared per cycle: /IRQ, PRG A13-A17, CHR A10-A17, CIRAM A10, /CE. The netlist starts from the power-on state of
tools/netlist/poweron.py (POWERON_A) with the idle data bus at $FF.
Provenance: the netlist side is [S][U]. A mismatch means the model, the netlist (or its assumed cells) or the recording disagree; it does not say which."""
import sys, os, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "reference"))
import simcompare as sc, poweron as po


def build(rec, max_cycles):
    n = min(rec["cycles"], max_cycles) if max_cycles else rec["cycles"]
    wr = {c: (a, v) for c, a, v in rec["writes"] if c < n}
    ch = sorted((c, l) for c, l in rec["a12"] if c < n)
    lines = []; k = 0; lvl = 0
    for c in range(n):
        while k < len(ch) and ch[k][0] < c: lvl = ch[k][1]; k += 1          # a change at cycle x takes effect from cycle x + 1 (the sample is at the M2 fall)
        a10, a11 = (c >> 2) & 1, (c >> 3) & 1
        if c in wr: lines.append(("W", wr[c][0], wr[c][1], lvl, a10, a11))
        else: lines.append(("I", 0x8000 | ((c & 1) << 13) | (((c >> 1) & 1) << 14), 0, lvl, a10, a11))
    return lines


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("recording"); ap.add_argument("--max-cycles", type=int, default=0); a = ap.parse_args()
    rec = json.load(open(a.recording)); lines = build(rec, a.max_cycles)
    st = sc.Stim(); st.lines = lines
    sim = po.run(po.rule_state(po.POWERON_A), st, defines=po.NOCAP, prefall=True)     # real start state (rule + POWERON_A: first /IRQ fall at M2 fall 1018, as the model's power-on counter) and the jig's first-cycle edge
    mod = sc.run_model(lines)
    n = min(len(sim), len(mod)); names = ("irq_n", "prg", "chr", "ciram", "ce_n")
    bad = {k: [] for k in names}
    for i in range(n):
        for j, k in enumerate(names):
            if sim[i][j] != mod[i][j]: bad[k].append(i)
    tot = sum(len(v) for v in bad.values())
    print(f"{os.path.basename(rec.get('rom', '?'))}: {n} cycles replayed ({len(rec['writes'])} writes, {len(rec['a12'])} A12 changes); netlist vs model mismatches: " + ", ".join(f"{k} {len(v)}" for k, v in bad.items()))
    for k, v in bad.items():
        if v:
            i = v[0]; print(f"   first {k} mismatch at cycle {i}: stimulus {lines[i]}, netlist {sim[i]}, model {mod[i]}")
    return 1 if tot else 0


if __name__ == "__main__":
    sys.exit(main())
