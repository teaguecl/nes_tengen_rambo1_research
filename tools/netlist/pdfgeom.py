#!/usr/bin/env python3
"""Geometry of one page of die_schematics/RAMBO-1_schematics.pdf: strokes, junction dots and words, in PDF points.

pdftocairo -svg gives the vector drawing; pdftotext -bbox gives the text with positions (the SVG turns text into glyph shapes).
Run with python3 -I. Nothing here knows what a gate is: see symbols.py.
"""
import re, subprocess, sys, os, tempfile
PDF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "die_schematics", "RAMBO-1_schematics.pdf")


def _tokens(d):
    return re.findall(r'[MLCZ]|-?\d+\.?\d*(?:e-?\d+)?', d)


def parse_d(d, k):
    """Return a list of subpaths; each is a list of ('L'|'C', (x,y)) with the first point as ('M', pt). Coordinates scaled by k."""
    t = _tokens(d); i = 0; subs = []; cur = None
    while i < len(t):
        c = t[i]
        if c == 'M':
            cur = [('M', (float(t[i+1])*k, float(t[i+2])*k))]; subs.append(cur); i += 3
        elif c == 'L':
            cur.append(('L', (float(t[i+1])*k, float(t[i+2])*k))); i += 3
        elif c == 'C':
            cur.append(('C', (float(t[i+5])*k, float(t[i+6])*k))); i += 7     # end point only; control points ignored
        elif c == 'Z':
            if cur: cur.append(('Z', cur[0][1]))
            i += 1
        else:
            i += 1
    return subs


def load_page(n, workdir=None):
    wd = workdir or tempfile.mkdtemp(prefix="rambo_pdf_")
    svg = os.path.join(wd, f"p{n}.svg")
    subprocess.run(["pdftocairo", "-svg", "-f", str(n), "-l", str(n), PDF, svg], check=True)
    s = open(svg).read()
    strokes, dots = [], []
    for m in re.finditer(r'<path\b([^>]*)/>', s):
        a = m.group(1)
        tr = re.search(r'transform="matrix\(([^,]+),', a)
        if not tr or ' d="' not in a:
            continue                                  # glyph outlines inside <defs> have no transform
        k = float(tr.group(1))
        d = re.search(r' d="([^"]*)"', a).group(1)
        sw = float(re.search(r'stroke-width="([^"]*)"', a).group(1))
        subs = parse_d(d, k)
        if 'fill-rule="evenodd"' in a and 'fill="rgb(0%, 0%, 0%)"' in a:
            pts = [p for sp in subs for _, p in sp]
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            dots.append(((min(xs)+max(xs))/2, (min(ys)+max(ys))/2, max(xs)-min(xs)))
        else:
            strokes.append({"sw": sw*k, "subs": subs, "curved": any(c == 'C' for sp in subs for c, _ in sp)})
    # words
    out = subprocess.run(["pdftotext", "-f", str(n), "-l", str(n), "-bbox", PDF, "-"], capture_output=True, text=True, check=True).stdout
    words = [(w, float(a), float(b), float(c), float(d)) for a, b, c, d, w in
             re.findall(r'<word xMin="([^"]+)" yMin="([^"]+)" xMax="([^"]+)" yMax="([^"]+)">([^<]*)</word>', out)]
    words = [(re.sub(r'&amp;', '&', w), x0, y0, x1, y1) for w, x0, y0, x1, y1 in words]
    return {"strokes": strokes, "dots": dots, "words": words}


if __name__ == "__main__":
    p = load_page(int(sys.argv[1]))
    print(len(p["strokes"]), "strokes", sum(s["curved"] for s in p["strokes"]), "curved;", len(p["dots"]), "dots;", len(p["words"]), "words")
    print(p["words"][:8])
