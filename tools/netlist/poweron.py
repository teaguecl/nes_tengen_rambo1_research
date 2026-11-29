#!/usr/bin/env python3
"""Power-on experiments on the die netlist: give chosen sequential cells initial values (hdl cells have an INIT parameter) and replay a bus sequence.
Provenance: [S][U]. Run with python3 -I.  Functions: run(init, stim) -> per-cycle (irq_n, prg, chr, ciram, ce_n);  FILTER = the A12 filter chain in order."""
import os, sys, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
import simcompare as sc

FILTER = ["J38", "H35", "J39", "K30", "K31", "L33", "L34", "M42", "M43", "M48", "L36", "L35", "K33", "K34", "J40", "J41"]   # stage k sets at the k-th M2 fall with A12 low
DEFAULT_DEFINES = ["LATCH_ACTIVE_LOW", "CNT_LD_ACTIVE_HIGH", "CNT_NEGEDGE"]


def run(init, stim, defines=DEFAULT_DEFINES, dinit=None, prefall=False, p19=False, full=False):
    """init: {instance_name: 0/1}. stim: sc.Stim. Cells not named start at 0."""
    with tempfile.TemporaryDirectory() as wd:
        inc = os.path.join(wd, "init.vh")
        open(inc, "w").write("".join(f"  defparam dut.die.u_{k}.INIT = 1'b{v};\n" for k, v in init.items()))
        st = os.path.join(wd, "s.txt"); open(st, "w").write(stim.text()); vvp = os.path.join(wd, "s.vvp")
        cmd = ["iverilog", "-g2012", "-o", vvp, f'-DINITFILE="{inc}"'] + [f"-D{d}" for d in defines] + [os.path.join(ROOT, "hdl", f) for f in ("rambo1_cells.v", "rambo1_die.v", "tb_rambo1.v")]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode: raise RuntimeError(r.stderr[:400])
        out = subprocess.run(["vvp", vvp, f"+stim={st}"] + ([f"+dinit={dinit:02x}"] if dinit is not None else []) + (["+prefall"] if prefall else []) + (["+p19"] if p19 else []), capture_output=True, text=True, check=True).stdout.splitlines()
    res = []
    for ln in out:
        f = ln.split()
        if len(f) == 8 and f[0].isdigit(): res.append((int(f[1]), int(f[2], 16), int(f[3], 16), int(f[4]), int(f[5]), f[6], int(f[7], 16)) if full else (int(f[1]), int(f[2], 16), int(f[3], 16), int(f[4]), int(f[5])))
    return res


def filter_init(f0):
    """A12 filter thermometer code with f0 stages set."""
    return {n: (1 if i < f0 else 0) for i, n in enumerate(FILTER)}


def e4b(init, L, n, prefall=False):
    """The jig's experiment E4b (firmware/rp2350_jig/tools/e4b_poweron.py) on the netlist: L idle cycles, $E000, $C000=0, $E001, $C001 (data 0), n idle cycles,
    one cycle with A12 high, 6 idle; counted when /IRQ ends asserted. A12 low from before the first M2 fall."""
    s = sc.Stim()
    s.idle(L)
    s.W(0xE000, 0); s.W(0xC000, 0); s.W(0xE001, 0); s.W(0xC001, 0)
    s.idle(n); s.idle(1, a12=1); s.idle(6)
    out = run(init, s, prefall=prefall)
    return out[-1][0] == 0


# Power-on start states for F-088 / F-098 (first /IRQ fall after $E000, $E001 only), 2026-11-15, with the REAL start state (hdl NOCAPTURE: clock edges at t = 0 ignored; bus capture at
# power-up was refuted, F-095) and the jig's first-cycle edge pattern (tb +prefall, the cause of F-085's L = 0 anomaly). Base = the rule "flip-flops (DFF) 1, every other sequential cell 0"
# plus E38 = 1 and G50 = 1 (the asserted /IRQ). Searching the free cells gives a simple account of the four measured values:
#   prescaler pair (H40 = G52): (0, 0) -> 1018, (1, 1) -> 1019, with the counter's lowest cell N2 = 0;  N2 = 1 (one counter count more) -> 1014 and 1015, each 4 cycles earlier.
#   R2 = R4 = P4 = 0 needed; H41 and G49 do not matter. F-098: short powered history 1018/1019 (N2 = 0), long history 1014/1015 (N2 = 1).
POWERON_BASE = {"E38": 1, "G50": 1, "R2": 0, "R4": 0, "P4": 0}
POWERON_A = {**POWERON_BASE, "H40": 0, "G52": 0, "N2": 0}       # first fall 1018
POWERON_B = {**POWERON_BASE, "H40": 1, "G52": 1, "N2": 0}       # first fall 1019
POWERON_C = {**POWERON_BASE, "H40": 0, "G52": 0, "N2": 1}       # first fall 1014
POWERON_D = {**POWERON_BASE, "H40": 1, "G52": 1, "N2": 1}       # first fall 1015


NOCAP = DEFAULT_DEFINES + ["NOCAPTURE"]


def rule_state(extra=None):
    """The start state of every sequential cell under the rule fitted to F-002, F-003, F-035, F-088 (flip-flops 1, everything else 0), plus the cells the fits set (E38, G50, the
    prescaler and edge-detector pairs). With NOCAPTURE (clock edges at t = 0 ignored) this is the real start state, not the bus capture artefact."""
    import json
    nl = json.load(open(os.path.join(ROOT, "docs", "netlist", "rambo1_netlist.json")))
    init = {k: (1 if i["type"] == "DFF" else 0) for k, i in nl["insts"].items() if i["type"] in ("DFF", "DFFR", "LATCH", "LATCHR", "LATCHSR", "CNTCELL")}
    init.update(POWERON_BASE)
    if extra: init.update(extra)
    return init


def first_expiry(overlay, ncyc=1300, dinit=None, prefall=True, defines=None):
    """First /IRQ fall as an M2 fall number (the $E000 write cycle is number 1) after $E000, $E001 only, from the given power-on state."""
    init = rule_state(overlay)
    s = sc.Stim(); s.W(0xE000, 0); s.W(0xE001, 0); s.idle(ncyc)
    return next((i + 1 for i, o in enumerate(run(init, s, defines=defines or NOCAP, dinit=dinit, prefall=prefall)) if o[0] == 0 and i >= 2), None)


def check():
    """Regression checks for tools/netlist/regress.py: returns a list of failure strings."""
    fails = []
    for name, st, want in (("A", POWERON_A, 1018), ("B", POWERON_B, 1019), ("C", POWERON_C, 1014), ("D", POWERON_D, 1015)):
        got = first_expiry(st)
        if got != want: fails.append(f"power-on counter, state {name}: first expiry {got}, expected {want} (F-088)")
    s = sc.Stim()
    for a in (0x8000, 0xA000, 0xC000, 0xE000): s.R(a)
    for a10 in (0, 1): s.cyc("I", 0x8000, 0, 0, a10, 0)
    o = run(rule_state(POWERON_A), s, defines=NOCAP, prefall=True)
    if [x[1] for x in o[:4]] != [0x1F] * 4 or [x[2] for x in o[4:]] != [0, 0]: fails.append("power-on image with the data bus at $FF is not PRG 1F everywhere, CHR 0 in 1 KB mode (F-002, F-003)")
    s = sc.Stim(); s.W(0x8001, 0x05)
    for a in (0x8000, 0xA000, 0xC000, 0xE000): s.R(a)
    o = run(rule_state(POWERON_A), s, defines=NOCAP, prefall=True)
    if [x[1] for x in o[1:5]] != [0x05, 0x1F, 0x1F, 0x1F]: fails.append("power-on state: a $8001 write before any $8000 write must set RF, PRG $8000 = 05 and the other windows $1F (F-096)")
    base = {"E38": 1, "G50": 1}
    init = dict(base); init.update(filter_init(8))                         # F-085's L = 0 anomaly: n* = 3 (not 4) only with the jig's extra M2 fall before the first rise
    for pf, want in ((False, 4), (True, 3)):
        got = next((n for n in range(0, 10) if e4b(init, 0, n, prefall=pf)), None)
        if got != want: fails.append(f"A12 filter replay f0=8 L=0 prefall={pf}: n*={got}, expected {want} (F-085 anomaly)")
    for f0, L in ((5, 0), (5, 3), (8, 4), (8, 5)):
        init = dict(base); init.update(filter_init(f0))
        n_star = next((n for n in range(0, 17) if e4b(init, L, n)), None)
        want = max(12 - f0 - L, 0) if 12 - f0 - L >= 0 and not (f0 == 8 and L == 5) else None
        if f0 == 8 and L == 5: want = None                     # filter already full at $C001: the pulse is swallowed for every n
        if n_star != want: fails.append(f"A12 filter replay f0={f0} L={L}: n*={n_star}, expected {want} (the model's 12-f0-L)")
    return fails


if __name__ == "__main__":
    base = {"E38": 1, "G50": 1}
    print("A12 filter after power-on, E4b replay on the netlist. threshold n* = smallest n for which the test pulse counts (measured on the chip: n* = 12 - f0 - L, but 3 at L = 0 and f0 = 8)")
    print("f0   L:" + "".join(f"{L:4d}" for L in range(7)))
    for f0 in (8, 5, 4, 3, 2):
        row = []
        for L in range(7):
            init = dict(base); init.update(filter_init(f0))
            n_star = next((n for n in range(0, 17) if e4b(init, L, n)), None)
            row.append(n_star)
        print(f"{f0:2d}      " + "".join(f"{'-' if x is None else x:>4}" for x in row), "  model 12-f0-L:", [max(12 - f0 - L, 0) for L in range(7)])
