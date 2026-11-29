#!/usr/bin/env python3
"""Find the first /IRQ divergence between the netlist and reference/rambo1.py for a fuzz seed and shrink the stimulus to a minimal reproducer. Run with python3 -I.
Usage: python3 -I tools/netlist/shrink.py SEED [N]
The shrunk sequence is printed as bus cycles (W = write, I = idle, with the A12 level) plus the model's state at the first divergence."""
import sys, os, random, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "reference"))
import simcompare as sc
D = ["LATCH_ACTIVE_LOW", "CNT_LD_ACTIVE_HIGH", "CNT_NEGEDGE"]


def mismatch(lines, skip):
    s = sc.Stim(); s.lines = lines
    with tempfile.TemporaryDirectory() as wd: sim = sc.run_sim(lines, s.text(), D, wd)
    mod = sc.run_model(lines)
    for i in range(skip, min(len(sim), len(mod))):
        if sim[i][0] != mod[i][0]: return i, sim, mod
    return None


def shrink(lines, skip):
    first = mismatch(lines, skip)
    if not first: return None
    lines = lines[:first[0] + 2]
    k = max((len(lines) - skip) // 2, 1)
    while True:
        changed = False
        i = skip
        while i < len(lines):
            cand = lines[:i] + lines[i + k:]
            if len(cand) > skip and mismatch(cand, skip):
                lines = cand; changed = True
            else:
                i += k
        if k == 1 and not changed: break
        if not changed: k = max(k // 2, 1)
    r = mismatch(lines, skip)
    return lines[:r[0] + 1], r[0]


if __name__ == "__main__":
    seed = int(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 500
    rnd = random.Random(seed); s = sc.Stim(); sc.init_all(s, rnd); skip = len(s.lines); sc.phase_fuzz(s, rnd, n)
    res = shrink(s.lines, skip)
    if not res: print("no divergence"); sys.exit(0)
    lines, at = res
    print(f"seed {seed}: minimal reproducer, {len(lines) - skip} cycles after the {skip}-cycle initialisation; divergence at cycle {at}")
    body = lines[skip:]
    # compress runs of idle cycles
    out = []; i = 0
    while i < len(body):
        k = body[i]
        if k[0] == "I":
            j = i
            while j < len(body) and body[j] == k: j += 1
            out.append(f"idle {j - i} (A12={k[3]})"); i = j
        else:
            out.append(f"write ${k[1]:04X} <- {k[2]:02X} (A12={k[3]})" if k[0] == "W" else f"{k[0]} {k[1]:04X}"); i += 1
    print("  " + "\n  ".join(out))
    sim = mismatch(lines, skip)
    print("  netlist /IRQ", "asserted" if sim[1][sim[0]][0] == 0 else "released", "at the divergence; model", "asserted" if sim[2][sim[0]][0] == 0 else "released")
