#!/usr/bin/env python3
"""Regression gate: reference/rambo1.py against the Verilog model of the die netlist. Run with python3 -I (from rom/tools/run_checks.sh too).

Hard failures (exit 1): the generated Verilog is stale; banking/mirroring//CE differ; the directed CPU-mode or A12-mode IRQ phases differ.
Ratchet: random fuzz seeds that agree throughout must not drop below FUZZ_BASELINE (20 of 20 on 2026-11-15, after F-091 and F-093; 100 further seeds also agreed).
A lower count means a model change moved away from the netlist.
Provenance: the netlist side is [S][U] (assumed cell behaviours), so a failure means 'the model and the schematic disagree', not 'the model is wrong';
decide with an experiment (tools/gen_boundary_sweeps.py).
Skips (exit 0, with a message) when iverilog is not installed."""
import os, sys, random, shutil, tempfile, subprocess, filecmp
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, "reference"))
FUZZ_BASELINE, FUZZ_SEEDS, FUZZ_N = 20, range(10, 30), 500
D = ["LATCH_ACTIVE_LOW", "CNT_LD_ACTIVE_HIGH", "CNT_NEGEDGE"]


def main():
    if not shutil.which("iverilog"):
        print("netlist regression: iverilog not installed, skipped"); return 0
    import simcompare as sc
    fail = 0
    # 1. generated Verilog current?
    gen = os.path.join(HERE, "gen_verilog.py"); target = os.path.join(ROOT, "hdl", "rambo1_die.v")
    with tempfile.TemporaryDirectory() as wd:
        saved = os.path.join(wd, "saved.v"); shutil.copy(target, saved)
        subprocess.run([sys.executable, "-I", gen], check=True, capture_output=True)
        if not filecmp.cmp(saved, target, shallow=False):
            print("FAIL hdl/rambo1_die.v was stale (regenerated now; commit it)"); fail = 1
    # 2. directed phases
    def compare(ph, n, seed, col):
        rnd = random.Random(seed); s = sc.Stim(); sc.init_all(s, rnd); skip = len(s.lines)
        {"bank": sc.phase_bank, "cpu": sc.phase_cpu, "a12": sc.phase_a12, "fuzz": sc.phase_fuzz}[ph](s, rnd, n)
        with tempfile.TemporaryDirectory() as wd: sim = sc.run_sim(s.lines, s.text(), D, wd)
        mod = sc.run_model(s.lines)
        k = min(len(sim), len(mod))
        return [i for i in range(skip, k) if any(sim[i][c] != mod[i][c] for c in col)], k - skip
    for ph, n, cols in (("bank", 400, (1, 2, 3, 4)), ("cpu", 10, (0,)), ("a12", 10, (0,))):
        bad, k = compare(ph, n, 1, cols)
        print(f"{'FAIL' if bad else 'ok  '} {ph}: {k} cycles, {len(bad)} mismatches")
        fail |= bool(bad)
    # 3. fuzz ratchet
    agree, div = 0, []
    for sd in FUZZ_SEEDS:
        bad, _ = compare("fuzz", FUZZ_N, sd, (0, 1, 2, 3, 4))
        if bad: div.append(sd)
        else: agree += 1
    tot = len(list(FUZZ_SEEDS))
    status = "FAIL" if agree < FUZZ_BASELINE else "ok  "
    print(f"{status} fuzz: {agree}/{tot} seeds agree (baseline {FUZZ_BASELINE}); diverging seeds {div}")
    if agree > FUZZ_BASELINE: print(f"     better than the baseline: raise FUZZ_BASELINE to {agree} in tools/netlist/regress.py")
    fail |= agree < FUZZ_BASELINE
    # 4. power-on replays (tools/netlist/poweron.py): F-088 first expiry 1018 / 1019 and the F-085 filter threshold
    import poweron
    pf = poweron.check()
    for f in pf: print("FAIL", f)
    print(f"{'FAIL' if pf else 'ok  '} power-on replays (F-088, F-098, F-085): {10 - len(pf)}/10")
    fail |= bool(pf)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
