#!/usr/bin/env python3
"""Compare a jig result log of experiment 61, 62 or 63 with the predictions in its segment labels (model and die netlist). Run with python3 -I.
Usage: python3 -I tools/boundary_report.py results/62_latch_read_vs_L_<stamp>.csv
A segment is 'ok' when the observation equals both predictions, 'MODEL WRONG' when it equals only the netlist's, 'NETLIST WRONG' when only the model's, 'BOTH WRONG' otherwise."""
import csv, re, sys


def main(path):
    rows = [r for r in csv.reader(l for l in open(path) if not l.startswith("#"))]
    hdr = rows[0]; iq = hdr.index("IRQ_N"); rows = rows[1:]
    segs = []; cur = None
    for r in rows:
        if r[4] == "mark": cur = {"label": r[3], "rows": []}; segs.append(cur)
        elif cur: cur["rows"].append(r)
    name = path.split("/")[-1]
    a12resume = "a12_latch0_resume" in name           # experiment 68: pulses counted from the acknowledge
    race = "a12_enable_race" in name                  # experiment 69: the firmware's /IRQ falling-edge count (`d` reply)
    a12mode = "_a12" in name and not a12resume and not race
    counting = "_repeat" in name                      # experiment 64: count the low reads
    bad = 0
    print(f"{'segment':52s} observed  model  netlist  verdict")
    for s in segs:
        m = re.search(r"pred_model=(\w+) pred_netlist=(\w+)", s["label"])
        if not m: continue
        pm, pn = (None if x == "None" else int(x) for x in m.groups())
        obs = None; t = None; pulses = 0; nlow = 0; e001 = 0
        for r in s["rows"]:
            c = r[2].split()
            if c[0] == "w" and c[1] == "C001" and not a12mode and not a12resume: t = 0
            elif c[0] == "w" and t is not None: t += 1
            elif c[0] == "m" and t is not None: t += int(c[1])
            elif a12resume and c[0] == "w" and c[1] == "E001": e001 += 1; pulses = 0
            elif a12resume and c[0] == "r" and e001 >= 2 and r[iq] == "0" and obs is None: obs = pulses
            elif c[0] == "a12" and c[1] == "1": pulses += 1
            elif c[0] == "r" and counting and r[iq] == "0": nlow += 1
            elif c[0] == "r" and r[iq] != "" and r[iq] == "0":
                if a12mode and pulses > 7 and obs is None: obs = pulses - 7
                te = re.search(r"te=(\d+)", s["label"]); t0 = re.search(r"t0=(\d+)", s["label"])
                thr = int(te.group(1)) if te else int(t0.group(1)) + 6 if t0 else 49          # the $E001 write cycle: earlier reads are before the enable
                if not a12mode and obs is None and t is not None and t > thr: obs = t
        if counting: obs = nlow
        if race:
            for r in s["rows"]:
                m2 = re.search(r"irq_falls=(\d+)", r[3]) if r[2] == "d" else None
                if m2: obs = int(m2.group(1))
        verdict = "ok" if obs == pm == pn else "MODEL WRONG" if obs == pn else "NETLIST WRONG" if obs == pm else "BOTH WRONG"
        bad += verdict != "ok"
        print(f"{s['label'].split(' pred_')[0]:52s} {str(obs):8s}  {str(pm):5s}  {str(pn):6s}  {verdict}")
    print(f"{bad} segment(s) not ok")


if __name__ == "__main__":
    main(sys.argv[1])
