# Netlist extraction from the die schematics

Turns `die_schematics/RAMBO-1_schematics.pdf` (vector PDF, rev A) into `docs/netlist/rambo1_netlist.json`. Python 3, system `pdftocairo` and `pdftotext`
(poppler). Run every script with `python3 -I`. Provenance: everything here is **[S]** (read from the schematic, not measured); see `docs/die_schematics.md`.

| Script | What it does |
|---|---|
| `pdfgeom.py` | Strokes, junction dots and words of one page, in PDF points |
| `extract.py` | Finds gate bodies, bubbles, boxes, ports and wires; builds instances and nets. `python3 -I tools/netlist/extract.py --out docs/netlist/rambo1_netlist.json` |
| `check.py` | Per-page checks (designators, pin counts, unnamed ports) and net rules (one driver, no floating inputs, no dangling inputs). `python3 -I tools/netlist/check.py 1,2,3,4,5` |
| `crosscheck_svg.py` | Compares the PDF netlist with the collaborators' Inkscape trace (`die_schematics/RAMBO-1_trace.svg`) |

Rules the extractor follows: two wire ends join when they coincide or when collinear segments overlap; an end on the middle of another wire joins only at a junction dot
(otherwise it is reported); an XOR's extra arc and an AOI's several gates are merged into one cell; a pin is a wire end inside a body's box whose other end is outside;
overbars are detected as unattached strokes above a word and become a leading `/`. Port names tie nets across pages. Nothing is repaired silently.

## Status (2026-11-15)

- Pages 1 to 5: 490 instances (487 drawn cells plus 3 extra gates inside the two AOI cells K14 and M17), 741 nets, no extraction issues.
- Net rules: no multi-driven net, no undriven input, no dangling input. 169 outputs are unused (drawn with an x).
- The 487 drawn cells equal the 487 cell rectangles in the Inkscape file.
- Inkscape cross-check: 87 traces touch two or more named cells; 84 agree with the PDF netlist, 3 do not (see `docs/die_schematics.md` section 10).
- NOT done: cell behaviour (what DFFR, CNTCELL, LATCHSR, MUX41N do is not stated in the drawing), HDL generation, simulation.
