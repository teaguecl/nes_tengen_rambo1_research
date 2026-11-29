#!/usr/bin/env python3
"""Checks on the extracted netlist: designators, pin counts, unnamed ports, multiply driven or floating nets. Run with python3 -I."""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract, pdfgeom

EXPECT = {"BUF": (1, 1), "INV": (1, 1), "AND_2": (2, 1), "NAND_2": (2, 1), "NOR_2": (2, 1), "OR_2": (2, 1), "XOR_2": (2, 1), "XNOR": (2, 1),
          "NAND_3": (3, 1), "NOR_3": (3, 1), "AND_3": (3, 1), "NAND_4": (4, 1), "NAND_5": (5, 1), "MUX21": (3, 1), "DEC3": (4, 8), "LATCH": (2, 2),
          "LATCHR": (3, 2), "LATCHSR": (2, 1), "DFF": (2, 2), "DFFR": (3, 2), "CNTCELL": (5, 2), "MUX41N": (6, 2), "AOI22": (4, 1)}


def report(r):
    n = r["page"]; pg = pdfgeom.load_page(n)
    des = [w[0] for w in pg["words"] if extract.DESIG.match(w[0])]
    got = [i["name"] for i in r["insts"] if i["name"]]
    print(f"page {n}: {len(got)} named bodies, {len(des)} designator words; "
          f"missing {sorted(set(des)-set(got))[:12]}; extra {sorted(set(got)-set(des))[:12]}; dup {[k for k,v in collections.Counter(got).items() if v>1][:8]}")
    bad = []
    for i in r["insts"]:
        if not i["name"]: continue
        exp = EXPECT.get(i["type"])
        L = sum(1 for p, (net, pt) in i["pins"].items() if pt[0] < (i["bbox"][0]+i["bbox"][2])/2)
        R = len(i["pins"]) - L
        if exp and (L, R) != exp: bad.append((i["name"], i["type"], f"in={L}/{exp[0]} out={R}/{exp[1]}"))
        if not exp: bad.append((i["name"], i["type"], "unknown type"))
    print(f"  pin-count mismatches ({len(bad)}):", bad[:14])
    print(f"  ports: {len(r['ports'])}, unnamed {[ (round(p['bbox'][0]),round(p['bbox'][1])) for p in r['ports'] if not p['name']]}")
    print(f"  warnings: {len(r['warns'])}", r["warns"][:4])


if __name__ == "__main__":
    for n in map(int, (sys.argv[1] if len(sys.argv) > 1 else "1,2,3,5").split(",")):
        report(extract.extract_page(n))


OUTS = re.compile(r'^(Z\d*|/Z|Q|/Q|XQ|X[0-7]|Y)$')


def netcheck(nl):
    """Net-level design rules: one driver per net, no floating inputs, no dangling nets."""
    out = []
    for nm, net in nl["nets"].items():
        drivers = [p for p in net["pins"] if OUTS.match(p.split(".", 1)[1])]
        loads = [p for p in net["pins"] if not OUTS.match(p.split(".", 1)[1])]
        if len(drivers) > 1: out.append(("multi-driver", nm, drivers))
        if not drivers and loads and not net["ports"]: out.append(("undriven, no port", nm, loads))
        if len(net["pins"]) + len(net["ports"]) == 1: out.append(("dangling", nm, net["pins"] + net["ports"]))
        if not drivers and loads and net["ports"] and not any(True for _ in net["ports"]): out.append(("no source", nm, loads))
    return out


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[2] == "nets":
    pass
