#!/usr/bin/env python3
"""Run the die netlist (iverilog) and the reference model (reference/rambo1.py) on the same bus stimulus and compare the pins cycle by cycle.
Run with python3 -I:   python3 -I tools/netlist/simcompare.py [--defines LATCH_ACTIVE_LOW,...] [--phase bank|cpu|a12|all] [--seed N]

Provenance: the model side is measured behaviour ([V]/[C]); the netlist side is the schematic [S] with assumed cell behaviours (hdl/rambo1_cells.v).
A mismatch means one of: an assumed cell behaviour, an extraction error, an error in the drawing, or a model error. It does not say which.
"""
import sys, os, random, subprocess, argparse, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "reference"))
from rambo1 import Rambo1


class Stim:
    def __init__(s): s.lines = []
    def cyc(s, kind="I", addr=0x8000, data=0, a12=0, a10=0, a11=0): s.lines.append((kind, addr, data, a12, a10, a11))
    def W(s, addr, data, **k): s.cyc("W", addr, data, **k)
    def R(s, addr, **k): s.cyc("R", addr, 0, **k)
    def idle(s, n, a12=0, addr=0x8000): [s.cyc("I", addr, 0, a12) for _ in range(n)]
    def text(s): return "\n".join(f"{k} {a:04X} {d:02X} {a12} {a10} {a11}" for k, a, d, a12, a10, a11 in s.lines) + "\n"


def init_all(s, rnd):
    """Bring the netlist (power-on 0 in simulation) and the model to a common state by writing every register."""
    for i in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 15):
        s.W(0x8000, i); s.W(0x8001, rnd.randrange(256))
    s.W(0x8000, 0); s.W(0xA000, 0); s.W(0xE000, 0); s.W(0xC000, 0xFF); s.W(0xC001, 1)


def phase_bank(s, rnd, n):
    for _ in range(n):
        r = rnd.random()
        if r < 0.3: s.W(0x8000, rnd.randrange(256))
        elif r < 0.55: s.W(0x8001, rnd.randrange(256))
        elif r < 0.62: s.W(0xA000, rnd.randrange(256) if rnd.random() < .5 else rnd.randrange(4))
        elif r < 0.64: s.W(0xA001, rnd.randrange(256))
        else: s.R(rnd.choice([0x8000, 0xA000, 0xC000, 0xE000, 0x6000]) | rnd.randrange(0x2000) & 0xFFE,
                  a12=rnd.randrange(2), a10=rnd.randrange(2), a11=rnd.randrange(2))


def phase_cpu(s, rnd, n):
    for _ in range(n):
        L = rnd.choice([0, 1, 2, 3, 5, 9, 20]); s.W(0xE000, 0); s.W(0xC000, L); s.W(0xC001, 1); s.W(0xE001, 0)
        s.idle(4 * (L + 1) * rnd.choice([2, 3]) + 12)


def phase_a12(s, rnd, n):
    for _ in range(n):
        L = rnd.choice([0, 1, 2, 3, 5, 8]); s.W(0xE000, 0); s.W(0xC000, L); s.W(0xC001, 0); s.W(0xE001, 0)
        s.idle(24)
        for _ in range(L + 6):
            s.idle(2, a12=1); s.idle(rnd.choice([17, 18, 20, 30]), a12=0)
        s.idle(5)


def phase_fuzz(s, rnd, n):
    """Random IRQ register writes at random times with irregular A12 patterns (short and long lows, 1 to 3 cycle highs)."""
    s.idle(40)                                                   # fill the A12 filter in both
    for _ in range(n):
        r = rnd.random()
        if r < 0.10: s.W(0xC000, rnd.choice([0, 1, 2, 3, 4, 7, 15, 255]), a12=0)
        elif r < 0.18: s.W(0xC001, rnd.randrange(2) | (rnd.randrange(128) << 1))
        elif r < 0.26: s.W(0xE000, rnd.randrange(256))
        elif r < 0.36: s.W(0xE001, rnd.randrange(256))
        elif r < 0.60: s.idle(rnd.randrange(1, 12), a12=0)
        elif r < 0.85: s.idle(rnd.randrange(1, 4), a12=1)
        else: s.idle(rnd.choice([14, 15, 16, 17, 20, 40]), a12=0)


class LateLatch(Rambo1):
    """The reference model with ONE change: in CPU mode the latch is read `delay` cycles after an expiry (at the counter's reload clock), not at the expiry.
    Not applied to reference/rambo1.py: a proposal from the die schematic ([S][U]) pending experiment 61."""
    delay = 3

    def cycle(self, a12):
        before = self._next
        super().cycle(a12)
        if self._t is not None and before is not None and self._t == before:      # an expiry happened in this cycle
            self._exp_t, self._rl = self._t, self._t + self.delay
        if getattr(self, "_rl", None) is not None and self._t == self._rl:
            self._next = self._exp_t + 4 * (self.latch + 1)
            self._rl = None


def run_model(lines, cls=Rambo1):
    m = cls(); out = []
    for kind, addr, data, a12, a10, a11 in lines:
        if kind == "W": m.write(addr, data)
        m.cycle(a12)
        pa = (a10 << 10) | (a11 << 11) | (a12 << 12)
        out.append((0 if m.irq else 1, m.prg_bank(addr), m.chr_bank(pa), m.ciram_a10(pa),
                    0 if (kind == "R" and addr >= 0x8000) else 1))
    return out


def run_sim(lines, text, defines, wd):
    st = os.path.join(wd, "stim.txt"); open(st, "w").write(text)
    vvp = os.path.join(wd, "sim.vvp")
    cmd = ["iverilog", "-g2012", "-o", vvp] + [f"-D{d}" for d in defines] + [os.path.join(ROOT, "hdl", f) for f in ("rambo1_cells.v", "rambo1_die.v", "tb_rambo1.v")]
    subprocess.run(cmd, check=True, capture_output=True)
    res = subprocess.run(["vvp", vvp, f"+stim={st}"], check=True, capture_output=True, text=True).stdout.splitlines()
    out = []
    for ln in res:
        f = ln.split()
        if len(f) == 8 and f[0].isdigit():
            out.append((int(f[1]), int(f[2], 16), int(f[3], 16), int(f[4]), int(f[5])))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--defines", default="LATCH_ACTIVE_LOW,CNT_LD_ACTIVE_HIGH,CNT_NEGEDGE"); ap.add_argument("--phase", default="all"); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--n", type=int, default=60); ap.add_argument("--late-latch", type=int, default=0); a = ap.parse_args()
    defines = [d for d in a.defines.split(",") if d]
    rnd = random.Random(a.seed)
    names = ("irq_n", "prg", "chr", "ciram", "ce_n")
    for ph in (["bank", "cpu", "a12", "fuzz"] if a.phase == "all" else [a.phase]):
        s = Stim(); init_all(s, rnd); skip = len(s.lines)
        {"bank": phase_bank, "cpu": phase_cpu, "a12": phase_a12, "fuzz": phase_fuzz}[ph](s, rnd, a.n)
        with tempfile.TemporaryDirectory() as wd:
            sim = run_sim(s.lines, s.text(), defines, wd)
        if a.late_latch: LateLatch.delay = a.late_latch
        mod = run_model(s.lines, LateLatch if a.late_latch else Rambo1)
        n = min(len(sim), len(mod)); bad = {k: [] for k in names}
        for i in range(skip, n):
            for j, k in enumerate(names):
                if sim[i][j] != mod[i][j]: bad[k].append(i)
        print(f"phase {ph}: {n-skip} cycles compared (sim {len(sim)}, model {len(mod)} lines); mismatches " + ", ".join(f"{k} {len(v)}" for k, v in bad.items()))
        for k, v in bad.items():
            if v:
                i = v[0]; print(f"   first {k} mismatch at cycle {i}: stimulus {s.lines[i]}, netlist {sim[i]}, model {mod[i]}")


if __name__ == "__main__":
    main()
