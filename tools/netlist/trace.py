#!/usr/bin/env python3
"""Print selected internal nets of the die netlist at the end of each M2 cycle, for a stimulus built in Python. Run with python3 -I (see the examples at the end)."""
import sys, os, re, json, subprocess, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import simcompare as sc
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
NL = json.load(open(os.path.join(ROOT, "docs", "netlist", "rambo1_netlist.json")))
net_of = {}
for k, n in NL["nets"].items():
    for p in n["pins"]: net_of[p] = k
sane = lambda n: re.sub(r"[^A-Za-z0-9_]", "_", "n_" + n[1:] if n.startswith("/") else n)


def vcd_values(path, wanted):
    """wanted: {name: vcd_identifier_search} -> dict name -> list of (time_ps, value)"""
    ids = {}; cur = []; vals = {}
    scope = []
    with open(path) as f:
        for ln in f:
            if ln.startswith("$scope"): scope.append(ln.split()[2])
            elif ln.startswith("$upscope"): scope.pop()
            elif ln.startswith("$var"):
                t = ln.split(); full = ".".join(scope + [t[4]])
                if full in wanted: ids.setdefault(t[3], []).append(wanted[full]); vals[wanted[full]] = []
            elif ln.startswith("$enddefinitions"): break
        t = 0
        for ln in f:
            ln = ln.strip()
            if not ln: continue
            if ln[0] == "#": t = int(ln[1:]); continue
            if ln[0] in "01xz" and len(ln) > 1 and ln[1:] in ids:
                for n in ids[ln[1:]]: vals[n].append((t, ln[0]))
    return vals


def at(series, t):
    v = "x"
    for tt, x in series:
        if tt <= t: v = x
        else: break
    return v


def run(stim, pins, defines=("LATCH_ACTIVE_LOW",), t0_cycle=0, plusargs=()):
    """pins: list of 'INST.PIN' (netlist pins) or net names. Returns rows of values at each cycle's sample time (540 ns after the M2 rise)."""
    want = {}
    for p in pins:
        net = net_of.get(p, p); want[f"tb.dut.die.{sane(net)}"] = net_of.get(p, p)
    with tempfile.TemporaryDirectory() as wd:
        st = os.path.join(wd, "s.txt"); open(st, "w").write(stim.text()); vcd = os.path.join(wd, "o.vcd"); vvp = os.path.join(wd, "s.vvp")
        subprocess.run(["iverilog", "-g2012", "-o", vvp] + [f"-D{d}" for d in defines] + [os.path.join(ROOT, "hdl", f) for f in ("rambo1_cells.v", "rambo1_die.v", "tb_rambo1.v")], check=True, capture_output=True)
        subprocess.run(["vvp", vvp, f"+stim={st}", f"+vcd={vcd}"] + list(plusargs), check=True, capture_output=True)
        vals = vcd_values(vcd, want)
    rows = []
    for c in range(len(stim.lines)):
        t = int((100 + c * 580 + 20 + 520) * 1000)           # ps: 100 ns start, 580 ns per cycle (20 + 560), sample at +540 from the M2 rise
        rows.append({p: at(vals[net_of.get(p, p)], t) for p in pins})
    return rows
