#!/usr/bin/env python3
"""Try every combination of the assumed cell behaviours (hdl/rambo1_cells.v) against the reference model. Run with python3 -I.
Prints, for each combination, the number of /IRQ mismatches in the CPU-mode and A12-mode phases (banking is independent of these choices)."""
import sys, os, random, itertools, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import simcompare as sc

OPTS = ["DFFR_SYNC_RESET", "CNT_ASYNC_LOAD", "CNT_LD_ACTIVE_HIGH", "CNT_NEGEDGE"]


def score(defines, phase, n, seed):
    rnd = random.Random(seed); s = sc.Stim(); sc.init_all(s, rnd); skip = len(s.lines)
    {"cpu": sc.phase_cpu, "a12": sc.phase_a12}[phase](s, rnd, n)
    with tempfile.TemporaryDirectory() as wd:
        sim = sc.run_sim(s.lines, s.text(), ["LATCH_ACTIVE_LOW"] + list(defines), wd)
    mod = sc.run_model(s.lines)
    k = min(len(sim), len(mod))
    return sum(1 for i in range(skip, k) if sim[i][0] != mod[i][0]), k - skip, sum(1 for x in sim[skip:] if x[0] == 0)


if __name__ == "__main__":
    for combo in itertools.product([0, 1], repeat=len(OPTS)):
        d = [o for o, on in zip(OPTS, combo) if on]
        try:
            c = score(d, "cpu", 4, 1); a = score(d, "a12", 4, 1)
            print(f"{','.join(d) or 'defaults':70s} cpu {c[0]:4d}/{c[1]} (irq low {c[2]})  a12 {a[0]:4d}/{a[1]} (irq low {a[2]})")
        except Exception as e:
            print(','.join(d), "error", str(e)[:80])
