#!/usr/bin/env python3
"""Extract a netlist from die_schematics/RAMBO-1_schematics.pdf (vector geometry, no OCR). Run with python3 -I.

    python3 -I tools/netlist/extract.py [--pages 1,2,3,5] [--out docs/netlist/rambo1_netlist.json]

Method: bodies (gate outlines, triangles, boxes) are found by shape and named from the words above/below them; the wires are the straight
strokes; two wire ends join when they coincide, and an end that lands on the middle of another wire joins only if a junction dot is there
(otherwise it is reported). Pins are the wire ends inside a body's box (plus its bubbles). Ports are the small flags; the port names tie
nets together across the pages. Every guess is printed by check.py, nothing is silently repaired.
"""
import re, sys, json, os, math, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdfgeom

TYPES = {"BUF", "INV", "AND_2", "NAND_2", "NAND_3", "NAND_4", "NAND_5", "NOR_2", "NOR_3", "OR_2", "OR_3", "XOR_2", "XNOR", "XNOR_2", "AND_3",
         "MUX21", "MUX41N", "DEC3", "LATCH", "LATCHR", "LATCHSR", "LATCHHR", "DFF", "DFFR", "CNTCELL", "AOI22", "AOI31", "AOI21", "OAI22"}
DESIG = re.compile(r'^[A-Z]\d{1,2}B?$')
TOL = 0.6
COMPOSITE = {"AOI22", "AOI31", "AOI21", "OAI22"}


def bbox(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def inside(p, b, e=0.0):
    return b[0]-e <= p[0] <= b[2]+e and b[1]-e <= p[1] <= b[3]+e


class UF:
    def __init__(s): s.p = {}
    def f(s, a):
        s.p.setdefault(a, a)
        while s.p[a] != a:
            s.p[a] = s.p[s.p[a]]; a = s.p[a]
        return a
    def u(s, a, b): s.p[s.f(a)] = s.f(b)


def classify(page):
    lines, bubbles, bodies, small, dots = [], [], [], [], page["dots"]
    for s in page["strokes"]:
        for sp in s["subs"]:
            closed = sp[-1][0] == 'Z' or (len(sp) > 2 and sp[-1][1] == sp[0][1])
            pts = [p for c, p in sp if c != 'Z']
            if closed and len(pts) > 2 and pts[0] == pts[-1]:
                pts = pts[:-1]
            if len(pts) < 2:
                continue
            b = bbox(pts)
            w, h = b[2]-b[0], b[3]-b[1]
            kinds = {c for c, _ in sp[1:]}
            if 'C' in kinds:
                if w <= 5.5 and h <= 5.5 and len(sp) <= 6 and all(c == 'C' for c, _ in sp[1:-1]):
                    bubbles.append(((b[0]+b[2])/2, (b[1]+b[3])/2, w))
                else:
                    bodies.append({"shape": "gate", "bbox": b, "sp": sp})
            elif len(pts) == 2:
                lines.append((pts[0], pts[1]))
            elif closed and len(pts) == 3 and w > 0 and h > 0:     # closed triangle
                (small if (h < 12 or w < 8) else bodies).append({"shape": "tri", "bbox": b, "pts": pts})
            elif closed and len(pts) == 4 and w > 0 and h > 0:                          # closed rectangle
                (small if (w < 12 or h < 12) else bodies).append({"shape": "box", "bbox": b})
            else:
                lines.extend((pts[i], pts[i+1]) for i in range(len(pts)-1))   # open polyline: treat as separate wire segments
    return lines, bubbles, bodies, small, dots


def extract_page(n, wd=None):
    page = pdfgeom.load_page(n, wd)
    lines, bubbles, bodies, small, dots = classify(page)
    words = page["words"]
    # XOR/XNOR carry a second, thin arc on the input side: fold it into the gate body next to it
    arcs = [b for b in bodies if b["shape"] == "gate" and b["bbox"][2]-b["bbox"][0] < 9]
    for a in arcs:
        ab = a["bbox"]
        host = [b for b in bodies if b is not a and b["shape"] == "gate" and b["bbox"][2]-b["bbox"][0] > 20 and b["bbox"][1]-1 <= ab[1] and ab[3] <= b["bbox"][3]+1
                and b["bbox"][0]-9 <= ab[0] <= b["bbox"][0]+12]
        if host:
            h = host[0]; h["bbox"] = (min(h["bbox"][0], ab[0]), h["bbox"][1], h["bbox"][2], h["bbox"][3]); bodies.remove(a)
    # ---- diagonal strokes are 'x' marks (no connection), keep them apart from wires
    xmarks = [(a, b) for a, b in lines if abs(a[0]-b[0]) > TOL and abs(a[1]-b[1]) > TOL]
    segs = [(a, b) for a, b in lines if not (abs(a[0]-b[0]) > TOL and abs(a[1]-b[1]) > TOL)]
    # ---- name the bodies from words (type below, designator above)
    tw = [w for w in words if w[0] in TYPES]
    dw = [w for w in words if DESIG.match(w[0])]
    for bd in bodies:
        b = bd["bbox"]
        cands = [w for w in tw if b[0]-2 <= (w[1]+w[3])/2 <= b[2]+2 and 0 <= w[2]-b[3] <= 14 and abs(w[1]-b[0]) < 60]
        bd["type"] = min(cands, key=lambda w: w[2]-b[3])[0] if cands else None
        cands = [w for w in dw if 0 <= b[1]-w[4] <= 12 and w[1] <= b[2] and w[3] >= b[0]-2]
        bd["name"] = min(cands, key=lambda w: b[1]-w[4])[0] if cands else None
    # an AOI's type word sits under its lowest gate, the designator above its highest: give the type to the named gate
    for bd in bodies:
        if bd["name"] and not bd["type"]:
            for o in bodies:
                if o is not bd and o["type"] in COMPOSITE and o["name"] is None and o["bbox"][0] < bd["bbox"][2] and bd["bbox"][0] < o["bbox"][2] and 0 <= o["bbox"][1]-bd["bbox"][3] <= 25:
                    bd["type"], o["type"] = o["type"], None
    # ---- composite cells (AOI): the first stage carries the name and the AOI type word; the other gates are drawn unnamed beside it
    for bd in [b for b in bodies if b["type"] in COMPOSITE]:
        bb = bd["bbox"]; k = 0
        near = [o for o in bodies if o is not bd and o["shape"] == "gate" and o["name"] is None and o["type"] is None
                and bb[0] <= o["bbox"][0] <= bb[2]+60 and bb[1]-30 <= o["bbox"][1] <= bb[3]+30]
        for o in sorted(near, key=lambda o: (o["bbox"][0], o["bbox"][1])):
            k += 1; o["name"] = f"{bd['name']}_{k}"; o["type"] = "GATE?"
        bd["composite"] = True
    # ---- wires: union-find on endpoints
    uf = UF()
    key = lambda p: (round(p[0]/TOL), round(p[1]/TOL))
    pts_idx = collections.defaultdict(list)
    for i, (a, b) in enumerate(segs):
        uf.u(("s", i), ("s", i))
    ends = []
    for i, (a, b) in enumerate(segs):
        ends += [(a, i), (b, i)]
    for (p, i) in ends:
        for (q, j) in ends:
            if i < j and abs(p[0]-q[0]) < TOL and abs(p[1]-q[1]) < TOL:
                uf.u(("s", i), ("s", j))
    for i, (a, b) in enumerate(segs):                      # collinear segments that overlap are one wire (a stub drawn over a wire end)
        for j in range(i+1, len(segs)):
            c, e = segs[j]
            if abs(a[1]-b[1]) < TOL and abs(c[1]-e[1]) < TOL and abs(a[1]-c[1]) < TOL:
                if min(max(a[0], b[0]), max(c[0], e[0])) - max(min(a[0], b[0]), min(c[0], e[0])) > TOL: uf.u(("s", i), ("s", j))
            elif abs(a[0]-b[0]) < TOL and abs(c[0]-e[0]) < TOL and abs(a[0]-c[0]) < TOL:
                if min(max(a[1], b[1]), max(c[1], e[1])) - max(min(a[1], b[1]), min(c[1], e[1])) > TOL: uf.u(("s", i), ("s", j))
    warns = []
    for d in dots:
        c = (d[0], d[1]); hit = []
        for i, (a, b) in enumerate(segs):
            lo = (min(a[0], b[0])-TOL, min(a[1], b[1])-TOL, max(a[0], b[0])+TOL, max(a[1], b[1])+TOL)
            if inside(c, lo, 0.5) and (abs(a[0]-b[0]) < TOL and abs(c[0]-a[0]) < 1.0 or abs(a[1]-b[1]) < TOL and abs(c[1]-a[1]) < 1.0):
                hit.append(i)
        for i in hit[1:]:
            uf.u(("s", hit[0]), ("s", i))
        if len(hit) < 2: warns.append(f"junction dot at ({c[0]:.1f},{c[1]:.1f}) touches {len(hit)} wire(s)")
    # T-ends without a dot
    for (p, i) in ends:
        for j, (a, b) in enumerate(segs):
            if j == i: continue
            if abs(a[0]-b[0]) < TOL and a[1] != b[1]:
                on = abs(p[0]-a[0]) < TOL and min(a[1], b[1])+TOL < p[1] < max(a[1], b[1])-TOL
            elif abs(a[1]-b[1]) < TOL:
                on = abs(p[1]-a[1]) < TOL and min(a[0], b[0])+TOL < p[0] < max(a[0], b[0])-TOL
            else:
                on = False
            if on and uf.f(("s", i)) != uf.f(("s", j)):
                if not any(abs(d[0]-p[0]) < 1.5 and abs(d[1]-p[1]) < 1.5 for d in dots):
                    warns.append(f"wire end at ({p[0]:.1f},{p[1]:.1f}) lies on another wire with no dot (not joined)")
    # ---- overbars: wire segments that sit just above a word and are not connected to anything else
    deg = collections.Counter(uf.f(("s", i)) for i in range(len(segs)))
    bar = set()
    wordbar = {}
    for i, (a, b) in enumerate(segs):
        if deg[uf.f(("s", i))] == 1 and abs(a[1]-b[1]) < TOL:
            for w in words:
                if min(a[0], b[0]) >= w[1]-3 and max(a[0], b[0]) <= w[3]+3 and -3.5 <= (w[2]-a[1]) <= 1.5 and abs((b[0]-a[0])) > 0.5*(w[3]-w[1]):
                    wordbar[w] = True; bar.add(i)
    name_of = lambda w: ("/" if wordbar.get(w) else "") + w[0]
    # ---- bubbles attach to bodies
    for bd in bodies:
        bb = bd["bbox"]; bd["bubbles"] = []; ub = list(bb)
        for bu in bubbles:
            if bb[0]-5 <= bu[0] <= bb[2]+5 and bb[1]-1 <= bu[1] <= bb[3]+1 and not (bb[0] < bu[0] < bb[2]-0.5 and bd["shape"] != "gate" and False):
                # a bubble is on the body edge: its centre is within 4.5 pt of the left or right edge
                if abs(bu[0]-bb[2]) < 4.6 or abs(bu[0]-bb[0]) < 4.6:
                    bd["bubbles"].append(bu)
                    ub = [min(ub[0], bu[0]-bu[2]/2), min(ub[1], bu[1]), max(ub[2], bu[0]+bu[2]/2), max(ub[3], bu[1])]
        bd["ubox"] = tuple(ub)
    netid_of = lambda i: uf.f(("s", i))
    # ---- pins: wire ends inside the union box of a body (and no other body claims them)
    pins = collections.defaultdict(list)       # body index -> [(pt, seg index)]
    claimed = {}
    for k, bd in enumerate(bodies):
        for (p, i) in ends:
            if i in bar: continue
            if inside(p, bd["ubox"], 0.8) and abs(p[1]-(bd["bbox"][1]+bd["bbox"][3])/2) <= (bd["bbox"][3]-bd["bbox"][1])/2+0.8:
                # the wire must come from outside: its other end is outside the body's box (a segment drawn inside the symbol is part of it)
                a, b = segs[i]; q = b if p == a else a
                if not inside(q, bd["bbox"], 0.5):
                    claimed.setdefault((p, i), []).append(k)
    for (p, i), ks in claimed.items():
        if len(ks) == 1:
            k = ks[0]; bb = bodies[k]["bbox"]; side = p[0] < (bb[0]+bb[2])/2
            dup = [x for x in pins[k] if abs(x[0][1]-p[1]) < 1.0 and (x[0][0] < (bb[0]+bb[2])/2) == side]
            if dup:                                           # a stub inside the body plus the wire beyond a bubble: the outer end is the pin
                cx = (bb[0]+bb[2])/2
                if abs(p[0]-cx) > abs(dup[0][0][0]-cx):
                    pins[k].remove(dup[0]); pins[k].append((p, i))
            else:
                pins[k].append((p, i))
        else: warns.append(f"wire end ({p[0]:.1f},{p[1]:.1f}) is inside {len(ks)} bodies: {[bodies[k]['name'] for k in ks]}")
    # ---- ports: small triangles with a name beside them
    ports = []
    for sm in small:
        b = sm["bbox"]; w, h = b[2]-b[0], b[3]-b[1]
        if not (6.5 < w < 8.5 and 4.5 < h < 7): continue
        yc = (b[1]+b[3])/2
        att = [(p, i) for (p, i) in ends if i not in bar and inside(p, (b[0]-0.3, yc-1, b[2]+0.3, yc+1), 0.7) and (abs(p[0]-b[0]) < 1.0 or abs(p[0]-b[2]) < 1.0)]
        cand = [w2 for w2 in words if w2[0] not in TYPES and abs((w2[2]+w2[4])/2-yc) < 4.5 and (-1 <= b[0]-w2[3] <= 6 or -1 <= w2[1]-b[2] <= 6)]
        cand = [c for c in cand if c[0] not in ("D", "Q", "A", "B", "S", "Z", "CLK", "LE", "XQ", "LD", "CLR", "IN", "RESET", "R", "E", "C")]
        if cand and att:
            # name is on the side with no wire end
            side = "left" if att and abs(att[0][0][0]-b[2]) < 1.0 else "right"
            cc = [c for c in cand if (c[3] <= b[0]+1) == (side == "left")] or cand
            w2 = min(cc, key=lambda c: min(abs(b[0]-c[3]), abs(c[1]-b[2])))
            ports.append({"name": name_of(w2), "bbox": b, "att": att[0], "shape": sm["pts"]})
        else:
            ports.append({"name": None, "bbox": b, "att": att[0] if att else None, "shape": sm["pts"]})
    # ---- nets
    netid = lambda i: uf.f(("s", i))
    pin_names = {}
    insts = []
    for k, bd in enumerate(bodies):
        bb = bd["bbox"]; ps = pins.get(k, [])
        L = sorted([x for x in ps if x[0][0] < (bb[0]+bb[2])/2], key=lambda x: x[0][1])
        R = sorted([x for x in ps if x[0][0] >= (bb[0]+bb[2])/2], key=lambda x: x[0][1])
        inner = [w for w in words if bb[0]-0.5 <= (w[1]+w[3])/2 <= bb[2]+0.5 and bb[1] <= (w[2]+w[4])/2 <= bb[3] and w[0] not in TYPES]
        pinmap = {}
        if bd["shape"] == "box":
            for side, lst in (("L", L), ("R", R)):
                for (p, i) in lst:
                    cw = [w for w in inner if ((w[1]+w[3])/2 < (bb[0]+bb[2])/2) == (side == "L") and abs((w[2]+w[4])/2-p[1]) < 5]
                    nm = name_of(min(cw, key=lambda w: abs((w[2]+w[4])/2-p[1]))) if cw else f"{side}{p[1]:.0f}"
                    if cw and nm in pinmap: nm = nm + "'"
                    pinmap[nm] = (netid(i), p)
        else:
            for j, (p, i) in enumerate(L): pinmap["ABCDEFGHIJKLMNOP"[j]] = (netid(i), p)
            for j, (p, i) in enumerate(R): pinmap["Z" if j == 0 else f"Z{j}"] = (netid(i), p)
        if bd.get("composite") or bd["type"] == "GATE?":
            nin = len(L)
            if bd["type"] == "GATE?":
                sp = bd["sp"]; x0 = bd["bbox"][0]
                andlike = any(c in ('L', 'Z') and abs(p0[0]-x0) < 0.3 and abs(p1[0]-x0) < 0.3 for (c0, p0), (c, p1) in zip(sp, sp[1:]))
                bd["type"] = ("AND_" if andlike else ("NOR_" if bd["bubbles"] else "OR_")) + str(nin)
                if andlike and bd["bubbles"]: bd["type"] = "NAND_" + str(nin)
            else:
                bd["type"] = "AND_" + str(nin)
        insts.append({"name": bd["name"], "type": bd["type"], "shape": bd["shape"], "bbox": bb, "bubbles": bd["bubbles"], "pins": pinmap})
    return {"page": n, "insts": insts, "ports": ports, "warns": warns, "segs": segs, "netid": [netid(i) for i in range(len(segs))],
            "xmarks": xmarks, "dots": dots, "nwords": len(words), "bodies": len(bodies), "bubbles": len(bubbles)}


def _main_pages(a):
    for n in map(int, a.pages.split(",")):
        r = extract_page(n)
        t = collections.Counter(i["type"] for i in r["insts"])
        print(f"page {n}: {len(r['insts'])} bodies, types {dict(t)}, {len(r['ports'])} ports ({sum(1 for p in r['ports'] if not p['name'])} unnamed), {len(r['warns'])} warnings")
        un = [i for i in r["insts"] if i["name"] is None or i["type"] is None]
        print("  unnamed/untyped bodies:", [(i["name"], i["type"], [round(v) for v in i["bbox"]]) for i in un][:8])
        for w in r["warns"][:6]: print("  warn:", w)


def build(pages):
    """Combine the pages: nets are named by their port flags (a name used on several pages is one net)."""
    insts, nets, issues = {}, collections.defaultdict(lambda: {"pins": [], "ports": []}), []
    raw = {n: extract_page(n) for n in pages}
    uf = UF(); alias = {}
    for n, r in raw.items():
        seen = {}
        for pt in r["ports"]:
            if not pt["att"]:
                issues.append(f"page {n}: port {pt['name']} at ({pt['bbox'][0]:.0f},{pt['bbox'][1]:.0f}) has no wire"); continue
            seen.setdefault(r["netid"][pt["att"][1]], []).append(pt["name"])
        for nid, names in seen.items():
            for nm in names[1:]:
                uf.u(("n", names[0]), ("n", nm))                       # two port names on one wire are the same net
            uf.f(("n", names[0]))
    for n, r in raw.items():
        local = {}
        for pt in r["ports"]:
            if pt["att"]: local[r["netid"][pt["att"][1]]] = uf.f(("n", pt["name"]))
        nm = lambda nid: local.get(nid) and local[nid][1] or f"p{n}_{nid[1]}"
        for i in r["insts"]:
            if not i["name"] or i["type"] is None: continue
            key = i["name"]
            if key in insts: issues.append(f"duplicate instance {key} (pages {insts[key]['page']} and {n})"); key = f"{key}@p{n}"
            insts[key] = {"type": i["type"], "page": n, "pins": {p: nm(net) for p, (net, pt) in i["pins"].items()}}
            for p, (net, pt) in i["pins"].items(): nets[nm(net)]["pins"].append(f"{key}.{p}")
        for pt in r["ports"]:
            if pt["att"]: nets[nm(r["netid"][pt["att"][1]])]["ports"].append(f"p{n}:{pt['name']}")
    return {"insts": insts, "nets": {k: v for k, v in nets.items()}, "issues": issues}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--pages", default="1,2,3,4,5"); ap.add_argument("--out"); a = ap.parse_args()
    if a.out:
        nl = build([int(x) for x in a.pages.split(",")])
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        json.dump(nl, open(a.out, "w"), indent=1, sort_keys=True)
        print(f"wrote {a.out}: {len(nl['insts'])} instances, {len(nl['nets'])} nets, {len(nl['issues'])} issues")
    else:
        _main_pages(a)

