#!/usr/bin/env python3
"""Generate boundary-probing experiments for the "takes effect at the next X" rules, with PREDICTIONS written into the segment labels.
Run from the repo root with python3 -I (needs iverilog for the netlist predictions; they are skipped without it).

Why: F-091 showed that the model's rule "the latch is read at the expiry" was an inference ([I]) that every earlier experiment missed, because none of them wrote the
register in the few cycles between the expiry and the reload. Rule (docs/inferred_rules.md): for every "applies at the next X" rule, sweep the write time across X in
one-cycle steps and write the prediction down before running.

  62_latch_read_vs_L.txt    CPU mode, F-091 repeated for several latch values: is the read always 3 cycles after the expiry?
  63_latch_read_a12.txt     A12 mode: a $C000 write swept across the clocking cycle of the reload pulse
  64_cpu_latch0_repeat.txt  CPU mode, latch 0: repeated expiries (F-093)
  65_cpu_latch0_resume.txt  CPU mode: latch 0 -> nonzero written at t = 4 .. 22, when does counting resume?

Each segment label ends with pred_model=N (reference/rambo1.py) and pred_netlist=N (die netlist, hdl/, assumptions [S][U]); N is the cycle (62) or the pulse (63) at which
/IRQ first reads low. tools/boundary_report.py compares a result log with the labels.
"""
import os, sys, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "netlist")); sys.path.insert(0, os.path.join(HERE, "..", "reference"))
import simcompare as sc

HAVE_NETLIST = shutil.which("iverilog") is not None
DEFINES = ["LATCH_ACTIVE_LOW", "CNT_LD_ACTIVE_HIGH", "CNT_NEGEDGE"]
EV = ["m 1", "r"]
PULSE = ["a12 1", "m 2", "a12 0", "m 20", "r"]


class Seg:
    """Commands for the jig and the same bus cycles as a Stim for the two predictors. 'mark' = the cycle count at which observation starts."""
    def __init__(s): s.cmds = []; s.st = sc.Stim(); s.a12 = 0; s.reads = []
    def w(s, addr, val): s.cmds.append(f"w {addr:04X} {val:02X}"); s.st.W(addr, val, a12=s.a12)
    def m(s, n, a12=None):
        if n <= 0: return
        s.cmds.append(f"m {n}"); s.st.idle(n, a12=s.a12)
    def set_a12(s, v): s.cmds.append(f"a12 {v}"); s.a12 = v
    def r(s): s.cmds.append("r"); s.reads.append(len(s.st.lines) - 1)
    def clr(s): s.cmds.append("c")                    # clear the firmware's /IRQ falling-edge counter
    def dump(s): s.cmds.append("d")                   # print the state, including irq_falls
    def pulse(s, high=2, low=20):
        s.set_a12(1); s.m(high); s.set_a12(0); s.m(low); s.r()


def predict(seg, first_obs_cycle, extra=0):
    """First cycle >= first_obs_cycle at which /IRQ is low, for the model and (if available) the netlist. `extra` idle cycles are appended to a copy of the stimulus."""
    out = {}
    st = sc.Stim(); st.lines = list(seg.st.lines) + [("I", 0x8000, 0, 0, 0, 0)] * extra
    seg = type("S", (), {"st": st})
    mod = sc.run_model(seg.st.lines)
    out["model"] = next((i for i in range(first_obs_cycle, len(mod)) if mod[i][0] == 0), None)
    if HAVE_NETLIST:
        with tempfile.TemporaryDirectory() as wd:
            sim = sc.run_sim(seg.st.lines, seg.st.text(), DEFINES, wd)
        out["netlist"] = next((i for i in range(first_obs_cycle, len(sim)) if sim[i][0] == 0), None)
    return out


def l0_cpu():
    """CPU mode, repeated expiries: after $C001 the interrupt is acknowledged and re-enabled every 5 cycles (E000, E001, 3 idle, read; 5 cycles so the phase drifts against the 4-cycle expiries) and the low reads are counted.
    Found by the netlist fuzz (docs/die_schematics.md section 11): the model repeats at 4(L+1) for L = 0, the netlist expires once per $C001 as in A12 mode (F-075).
    Label: pred_model / pred_netlist = number of low reads in 14 rounds."""
    segs = []
    for name, L, change in (("L=0", 0, None), ("L=1 (control)", 1, None), ("L=2 (control)", 2, None), ("L=3 then $C000<-0 at t=8", 3, (8, 0)), ("L=0 then $C000<-2 at t=8", 0, (8, 2))):
        seg = Seg(); seg.st.idle(40)
        seg.w(0xE000, 0); seg.w(0xC000, L); seg.w(0xC001, 1); seg.w(0xE001, 0)
        t = 1
        if change:
            seg.m(change[0] - t - 1); seg.w(0xC000, change[1])
        first_read = len(seg.reads)
        for _ in range(14):
            seg.w(0xE000, 0); seg.w(0xE001, 0); seg.m(3); seg.r()
        res = {"model": sc.run_model(seg.st.lines)}
        if HAVE_NETLIST:
            with tempfile.TemporaryDirectory() as wd: res["netlist"] = sc.run_sim(seg.st.lines, seg.st.text(), DEFINES, wd)
        cnt = lambda k: sum(1 for c in seg.reads[first_read:] if res[k][c][0] == 0) if k in res else None
        segs.append((f"{name} lows_in_14_rounds pred_model={cnt('model')} pred_netlist={cnt('netlist')}", seg.cmds[:]))
    return segs


def l0_resume():
    """CPU mode, latch 0 -> nonzero: after the only expiry (t = 6, L = 0) the counter keeps reloading 0 every 4 cycles (reload clocks at t = 9, 13, 17, ...).
    A nonzero latch found at a reload clock resumes counting: next expiry at (that clock) + 4L + 1. `$C000` <- Lnew is written at t = T; `$E001` at t = te = max(T+1, 7)
    (after the lost first expiry, before any possible next one). Label: te and the predicted cycle (from the $C001 write) of the first /IRQ low."""
    segs = []
    for Lnew in (1, 3):
        for T in range(4, 23):
            seg = Seg(); seg.st.idle(40)
            seg.w(0xE000, 0); seg.w(0xC000, 0); seg.w(0xC001, 1); base = len(seg.st.lines) - 1
            seg.m(T - 1); seg.w(0xC000, Lnew)
            te = max(T + 1, 7); seg.m(te - 1 - T); seg.w(0xE001, 0)
            first = len(seg.st.lines)
            p = predict(seg, first, extra=60)
            lab = lambda k: (p[k] - base) if p.get(k) is not None else None
            horizon = max([v for v in (lab("model"), lab("netlist")) if v is not None] + [te]) + 8
            for _ in range(horizon - te): seg.m(1); seg.r()
            segs.append((f"Lnew={Lnew} T={T} te={te} pred_model={lab('model')} pred_netlist={lab('netlist') if HAVE_NETLIST else None}", seg.cmds[:]))
    return segs


def l0_resume_more(Ls=(2, 5, 15), Ts=range(4, 40)):
    """Experiment 67: the same sweep as 65 (CPU mode, latch 0 -> Lnew written at t = T) for other Lnew and later T. Not run until it is wanted (docs/inferred_rules.md)."""
    segs = []
    for Lnew in Ls:
        for T in Ts:
            seg = Seg(); seg.st.idle(40)
            seg.w(0xE000, 0); seg.w(0xC000, 0); seg.w(0xC001, 1); base = len(seg.st.lines) - 1
            seg.m(T - 1); seg.w(0xC000, Lnew)
            te = max(T + 1, 7); seg.m(te - 1 - T); seg.w(0xE001, 0)
            first = len(seg.st.lines)
            p = predict(seg, first, extra=4 * Lnew * 4 + 80)
            lab = lambda k: (p[k] - base) if p.get(k) is not None else None
            horizon = max([v for v in (lab("model"), lab("netlist")) if v is not None] + [te]) + 6
            for _ in range(horizon - te): seg.m(1); seg.r()
            segs.append((f"Lnew={Lnew} T={T} te={te} pred_model={lab('model')} pred_netlist={lab('netlist') if HAVE_NETLIST else None}", seg.cmds[:]))
    return segs


def a12_l0_resume(Ls=(1, 2, 5), ds=range(-3, 4)):
    """Experiment 68: A12 mode, latch 0 gives one expiry; after it /IRQ is acknowledged and re-enabled, then $C000 <- Lnew is written d cycles from the clocking cycle of the next
    pulse (d = 0 is the clocking cycle itself; as in experiment 63). The counter reloads the latch at every pulse while it holds 0, so the write is picked up at that pulse or the next.
    Filter full or not full at $C001. Label: pred = number of the pulse (counted from the one just after the acknowledge) at which /IRQ first reads low."""
    segs = []
    for notfull in (False, True):
        for Lnew in Ls:
            for d in ds:
                seg = Seg(); seg.st.idle(40)
                seg.w(0xE000, 0); seg.w(0xC000, 0)
                if notfull: seg.set_a12(1); seg.m(3); seg.set_a12(0); seg.m(3)
                seg.w(0xC001, 0); seg.w(0xE001, 0)
                for _ in range(3): seg.pulse()
                seg.w(0xE000, 0); seg.w(0xE001, 0)                         # acknowledge the single expiry, re-enable
                ack = len(seg.st.lines)
                if d < 0:
                    seg.m(20 + d); seg.w(0xC000, Lnew); seg.m(-d - 1)
                    seg.set_a12(1); seg.m(2); seg.set_a12(0); seg.m(20); seg.r()
                else:
                    seg.m(20); seg.set_a12(1)
                    if d == 0: seg.w(0xC000, Lnew); seg.m(1)
                    else:
                        seg.m(d); seg.w(0xC000, Lnew)
                        if d < 2: seg.m(2 - d - 1)
                    seg.set_a12(0); seg.m(20); seg.r()
                for _ in range(13): seg.pulse()
                mod = sc.run_model(seg.st.lines)
                sim = None
                if HAVE_NETLIST:
                    with tempfile.TemporaryDirectory() as wd: sim = sc.run_sim(seg.st.lines, seg.st.text(), DEFINES, wd)
                def pulse_no(res):                                          # the number of A12 pulses seen since the acknowledge (the pulse of the write cycle counts when A12 is high there)
                    lines = seg.st.lines
                    for i in range(ack, len(res)):
                        if res[i][0] == 0:
                            return sum(1 for j in range(ack, i + 1) if lines[j][3] and (j == ack or not lines[j - 1][3]))
                    return None
                pm = pulse_no(mod); pn = pulse_no(sim) if sim else None
                segs.append((f"A12 notfull={int(notfull)} Lnew={Lnew} d={d} pred_model={pm} pred_netlist={pn}", seg.cmds[:]))
    return segs


def a12_enable_race(Ls=(0, 2), ds=range(-3, 5)):
    """Experiment 69: F-074 in A12 mode, cycle-exact. A12 mode, filter full at $C001. The EXPIRING pulse is the 2nd (L = 0: the reload after $C001 expires) or the 4th (L = 2).
    E001 side: the interrupt is disabled, `$E001` is written d cycles from the clocking cycle of the expiring pulse (d = 0 is the clocking cycle, the assertion comes one fall later, d = 1):
      the model/netlist say the expiry counts iff d <= 1. E000 side: enabled, `$E000` is written at d: the assertion is prevented iff d <= 1 (a later `$E000` releases an assertion that has happened).
    The firmware's falling-edge counter (`c` before, `d` after) says whether /IRQ fell at all, so a brief assertion is not missed. Label: pred = number of /IRQ falls."""
    segs = []
    for side in ("E001", "E000"):
        for L in Ls:
            for d in ds:
                seg = Seg(); seg.st.idle(40)
                seg.w(0xE000, 0); seg.w(0xC000, L); seg.w(0xC001, 0)
                if side == "E000": seg.w(0xE001, 0)
                seg.m(24); seg.r()
                npre = 1 if L == 0 else 3                                      # pulses before the expiring one (the first is swallowed by the full filter)
                for _ in range(npre): seg.pulse()
                seg.clr(); first = len(seg.st.lines)
                wr = (0xE001, 0) if side == "E001" else (0xE000, 0)
                if d < 0:
                    seg.m(20 + d); seg.w(*wr); seg.m(-d - 1)
                    seg.set_a12(1); seg.m(2); seg.set_a12(0); seg.m(20); seg.r()
                else:
                    seg.m(20); seg.set_a12(1)
                    if d == 0: seg.w(*wr); seg.m(1)
                    elif d == 1: seg.m(1); seg.w(*wr)
                    else:
                        seg.m(2); seg.set_a12(0); seg.m(d - 2); seg.w(*wr); seg.m(20 - (d - 2) - 1)
                    if d <= 1: seg.set_a12(0); seg.m(20)
                    seg.r()
                for _ in range(2): seg.pulse()
                seg.dump()
                mod = sc.run_model(seg.st.lines)
                sim = None
                if HAVE_NETLIST:
                    with tempfile.TemporaryDirectory() as wd: sim = sc.run_sim(seg.st.lines, seg.st.text(), DEFINES, wd)
                falls = lambda res: sum(1 for i in range(first, len(res)) if res[i][0] == 0 and (i == 0 or res[i - 1][0] == 1))
                segs.append((f"A12 enable race {side} L={L} d={d} pred_model={falls(mod)} pred_netlist={falls(sim) if sim else None}", seg.cmds[:]))
    return segs


def write(name, header, segs):
    out = ["# GENERATED by tools/gen_boundary_sweeps.py; do not edit by hand.", header]
    for label, cmds in segs: out += [f"mark {label}"] + cmds
    open(os.path.join(HERE, "..", "experiments", name), "w").write("\n".join(out) + "\n")


def cpu_sweep():
    """CPU mode: L_old, new latch L2 written at t = T around the first expiry t0 = 4(L_old+1)+2; $E001 at t = t0 + 4 (after every T); watch /IRQ. Same method as run 61."""
    segs = []
    for L_old, L2 in ((0, 3), (1, 5), (2, 4), (5, 1), (20, 2), (63, 1)):
        t0 = 4 * (L_old + 1) + 2
        for T in range(t0 - 1, t0 + 5):
            seg = Seg(); seg.st.idle(40)
            seg.w(0xE000, 0); seg.w(0xC000, L_old); seg.w(0xC001, 1); base = len(seg.st.lines) - 1          # t = 0 is the $C001 cycle
            seg.m(T - 1)
            seg.w(0xC000, L2)
            te = t0 + 6
            seg.m(te - 1 - T); seg.w(0xE001, 0)
            first = len(seg.st.lines)
            p = predict(seg, first, extra=4 * (L_old + 1) * 3 + 30)
            lab = lambda k: (p[k] - base) if p.get(k) is not None else None
            horizon = max([v for v in (lab("model"), lab("netlist")) if v is not None] + [te]) + 8
            for _ in range(horizon - te): seg.m(1); seg.r()          # observe until just after the latest predicted expiry
            segs.append((f"L={L_old}->{L2} t0={t0} T={T} pred_model={lab('model')} pred_netlist={lab('netlist') if HAVE_NETLIST else None}", seg.cmds[:]))
    return segs


def a12_sweep():
    """A12 mode, L_old = 4: expiry at pulse L+2 = 6; ack and re-enable; $C000 <- 01 swept across the clocking cycle of pulse 7 (d = cycle offset, 0 = the clocking cycle itself)."""
    segs = []
    for d in range(-3, 4):
        seg = Seg(); seg.st.idle(40)
        seg.w(0xE000, 0); seg.w(0xC000, 4); seg.w(0xC001, 0); seg.w(0xE001, 0); seg.m(24); seg.r()
        for _ in range(6): seg.pulse()                                          # pulses 1..6: expiry at the sixth
        seg.w(0xE000, 0); seg.w(0xE001, 0)                                      # acknowledge, re-enable
        # pulse 7: the clocking cycle is the first cycle with A12 high
        if d < 0:
            seg.m(20 + d); seg.w(0xC000, 1); seg.m(-d - 1)                      # write |d| cycles before A12 rises
            seg.set_a12(1); seg.m(2); seg.set_a12(0); seg.m(20); seg.r()
        else:
            seg.m(20 - 0)                                                       # filter refill before the pulse
            seg.set_a12(1)
            if d == 0: seg.w(0xC000, 1); seg.m(1)
            else:
                seg.m(d); seg.w(0xC000, 1)
                if d < 2: seg.m(2 - d - 1)
            seg.set_a12(0); seg.m(20); seg.r()
        pulse7_end = len(seg.st.lines)
        for _ in range(8): seg.pulse()
        mod = sc.run_model(seg.st.lines)
        def first_pulse(res_iter):
            for i in res_iter:
                if i >= pulse7_end:
                    return 1 + (i - pulse7_end) // 22
            return None
        pm = first_pulse(i for i in range(len(mod)) if mod[i][0] == 0)
        pn = None
        if HAVE_NETLIST:
            with tempfile.TemporaryDirectory() as wd: sim = sc.run_sim(seg.st.lines, seg.st.text(), DEFINES, wd)
            pn = first_pulse(i for i in range(len(sim)) if sim[i][0] == 0)
        segs.append((f"A12 L=4->1 d={d} pred_model={pm} pred_netlist={pn}", seg.cmds[:]))
    return segs


if __name__ == "__main__":
    write("62_latch_read_vs_L.txt", "# CPU mode: F-091 for several latch values; the label carries the predicted cycle (counted from the $C001 write) of the first /IRQ low.", cpu_sweep())
    write("63_latch_read_a12.txt", "# A12 mode: $C000 swept across the clocking cycle of the reload pulse; the label carries the predicted pulse (after pulse 7) of the first /IRQ low.", a12_sweep())
    write("69_a12_enable_race.txt", "# A12 mode (F-074): $E001 / $E000 written d cycles from the clocking cycle of the expiring pulse; the label carries the predicted number of /IRQ falls (firmware counter).", a12_enable_race())
    write("67_cpu_latch0_resume_more.txt", "# CPU mode: latch 0 -> Lnew (2, 5, 15) written at t = T (4 to 39); the label carries the predicted cycle of the first /IRQ low.", l0_resume_more())
    write("68_a12_latch0_resume.txt", "# A12 mode, latch 0 -> Lnew after the single expiry; the label carries the predicted pulse of the first /IRQ low after the second $E001.", a12_l0_resume())
    write("65_cpu_latch0_resume.txt", "# CPU mode: latch 0 then a nonzero latch written at t = T; the label carries the predicted cycle of the first /IRQ low.", l0_resume())
    write("64_cpu_latch0_repeat.txt", "# CPU mode: repeated expiries with latch 0 (and controls); the label carries the predicted number of low reads.", l0_cpu())
    print("wrote experiments/62_latch_read_vs_L.txt and 63_latch_read_a12.txt", "(netlist predictions included)" if HAVE_NETLIST else "(no iverilog: model predictions only)")
