#!/usr/bin/env python3
"""Cross-check the PDF netlist against the collaborators' Inkscape trace (die_schematics/RAMBO-1_trace.svg). Run with python3 -I.

The SVG has 487 cell rectangles (228 named cellXn, the rest anonymous) and 580 traces in die coordinates. A trace that touches cells
A and B says A and B share a wire. We test: for every trace that touches two or more NAMED cells, do those cells share a net in the PDF netlist?
A failure is either a transcription error in one of the two files or a mistake in my extraction; each is listed.
"""
import re, sys, json, os, collections
HERE = os.path.dirname(os.path.abspath(__file__))
SVG = os.path.join(HERE, "..", "..", "die_schematics", "RAMBO-1_trace.svg")
NL = os.path.join(HERE, "..", "..", "docs", "netlist", "rambo1_netlist.json")


def parse_d(d):
    toks = re.findall(r'[mMlLhHvVzZ]|-?\d*\.?\d+(?:e-?\d+)?', d); i = 0; x = y = 0.0; pts = []; cmd = None
    while i < len(toks):
        if re.match(r'[a-zA-Z]', toks[i]): cmd = toks[i]; i += 1
        if cmd in 'zZ': continue
        if cmd in 'mMlL':
            a, b = float(toks[i]), float(toks[i+1]); i += 2
            x, y = (x+a, y+b) if cmd.islower() else (a, b)
            cmd = 'l' if cmd == 'm' else ('L' if cmd == 'M' else cmd)
        elif cmd in 'hH':
            a = float(toks[i]); i += 1; x = x+a if cmd == 'h' else a
        elif cmd in 'vV':
            a = float(toks[i]); i += 1; y = y+a if cmd == 'v' else a
        pts.append((x, y))
    return pts


def main():
    s = open(SVG, encoding="utf8").read()
    cells = {}
    for m in re.finditer(r'<rect\b(.*?)/>', s, re.S):
        b = m.group(1)
        if 'fill:#00ff00' not in b: continue
        g = lambda k: re.search(k+r'="([^"]*)"', b).group(1)
        i = g('id')
        cells[i] = (float(g('x')), float(g('y')), float(g('width')), float(g('height')))
    named = {k[4:]: v for k, v in cells.items() if re.fullmatch(r'cell[A-Z]\d+B?', k)}
    nl = json.load(open(NL))
    net_of = collections.defaultdict(set)                      # instance -> nets
    for k, net in nl["nets"].items():
        for p in net["pins"]: net_of[p.split(".", 1)[0].split("_")[0].split("@")[0]].add(k)
    paths = re.findall(r'<path\b(.*?)(?:/>|</path>)', s, re.S)
    ok = bad = skipped = 0; bads = []
    for p in paths:
        d = re.search(r' d="([^"]+)"', p)
        if not d: continue
        pts = parse_d(d.group(1)); ends = (pts[0], pts[-1])
        touch = set()
        for nm, (x, y, w, h) in named.items():
            if any(x-3 <= e[0] <= x+w+3 and y-3 <= e[1] <= y+h+3 for e in ends): touch.add(nm)
        if len(touch) < 2: skipped += 1; continue
        common = set.intersection(*[net_of.get(t, set()) for t in touch]) if all(t in net_of for t in touch) else None
        if common: ok += 1
        else:
            bad += 1; bads.append((sorted(touch), re.search(r'<desc[^>]*>([^<]*)', p).group(1) if '<desc' in p else None))
    print(f"traces touching >=2 named cells: {ok+bad}: share a net in the PDF netlist {ok}, do not {bad}; skipped (fewer than 2 named cells) {skipped}")
    for b in bads[:25]: print("  no common net:", b)
    unknown = sorted(set(named) - set(net_of))
    print("named SVG cells not in the PDF netlist:", unknown[:20])
    print("PDF instances with no named SVG rectangle:", len([k for k in net_of if k not in named]), "(the SVG names only 228 of 487 cells)")


if __name__ == "__main__":
    main()
