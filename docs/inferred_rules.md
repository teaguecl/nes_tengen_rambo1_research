# Register of inferred rules (the model's [I] items)

Created 2026-11-15 after F-091. The reference model (`reference/rambo1.py`) and the narrative documents state many rules as fact. Each rule below is **inferred ([I]) or only
partly measured**: no experiment brackets it, or it was measured at one value only. Anyone relying on the model (emulator or FPGA authors) should read this list.
A rule leaves the register when an experiment that sweeps its boundary has been run (give the finding ID). Provenance tags follow `docs/findings.md`.

**Rule for new experiments.** For every "takes effect at the next X" or "is read at X" rule, write the experiment as a sweep of the write time across X in one-cycle steps,
including the cycles before and after X, and write the prediction into the script before running it (`tools/gen_boundary_sweeps.py` shows the pattern, with predictions from the model and from the die netlist).
A test that only varies "before X" cannot find where the boundary is (F-028 and F-091: the latch-read offset was missed for the whole project because every write came before the expiry).

| # | Rule (where it is stated) | Status | What would settle it |
|---|---|---|---|
| 1 | *(retired 2026-11-15)* CPU mode: the latch is read 3 cycles after an expiry | **[V]** for L = 0 to 63 (F-091, F-092) | done |
| 2 | *(retired 2026-11-15)* A12 mode: a `$C000` write in the clocking cycle of the reload pulse counts, one cycle later does not | **[V]** (F-092, run 63) | done |
| 3 | CPU mode repeat period 4(L+1) after the first expiry, for L other than the tested values (`emulator_guide.md` section 2.1) | **[V]** for the tested latch values; F-088's power-on period (1024) is assumed | measure the second and third expiry at L = 0, 255 and after power-on (F-088 note) |
| 4 | Latch 0: expiry only on the reload after `$C001`, never again (F-075) | **[C]** with a full filter; the interaction with CPU mode and filter-not-full not swept | sweep `$C001` and `$C000` across the pulse, latch 0 |
| 5 | The A12 filter is full at power-on (model default) | **[U]**: F-085 measured 2 to 8 falls | already in F-085; the model's value matters only for the first 8 falls |
| 6 | *(retired 2026-11-15)* `$E001` / `$E000` written in the expiry cycle: in time; one cycle later: too late | **[C]** for CPU mode (F-071, F-072); **[V]** in A12 mode to the cycle (F-074, run 69: 32 of 32 segments) | done |
| 7 | *(retired 2026-11-15)* The netlist's fuzz disagreements: one cause, CPU-mode latch 0 repeating (F-093); 120 of 120 seeds now agree | **[V]** (F-093, run 64) | done |
| 8 | *(retired 2026-11-15)* After latch 0 in CPU mode a nonzero latch resumes counting 4L+1 cycles after the next reload clock | **[V]** (F-094, run 65; Lnew = 1 and 3, T = 4 to 22) | done |
| 9 | *(updated 2026-11-15)* Power-on state: bus capture **refuted** (F-095); the rule "flip-flops start 1, latches 0" predicted `$8000` = index F, P = 1 (**measured 9 of 9**, F-096); the first expiry's four values (F-098) fit the prescaler pair and the counter's lowest cell; an observability map shows that no further power-on cell is visible at the pins (`docs/die_schematics.md` section 12.7). The A12 filter's start value against powered history is measured: 7 after a short history, 10 after 10 s or more (F-100, E14). Open: why it stops at 10, and the CIC cells (pin 19 byte) | partly **[V]** | E14 with `$E000` during the prehold and other off times, more repeats |
| 10 | Sub-cycle timing and the strobe order during the supply ramp are not simulated | open | RP2350 adapter timing runs against a delay-annotated netlist |

Related: the schematic-derived items ([S], [S][U]) are in `docs/die_schematics.md` section 9, not here.
| 11 | *(retired 2026-11-15)* Why pin 19 high stores $0B on every write | **[V]** F-099: the chip drives D0-D7 with $0B | done |
| 12 | What the pin-19 byte encodes and whether it moves with the CIC clock/reset (pins 18, 17, header J3) | open, **[S]** (CIC test outputs) | drive J3 CIC_CLK/CIC_RST while reading D0-D7 with `dz` (a window into the CIC's state; do not do this without deciding it is wanted) |
| 13 | *(retired 2026-11-15)* F-085's L = 0 anomaly (n* = 3, model/netlist 4) | **[V]** it is the jig's extra M2 fall before the first rise: `e4b_poweron.py --nofall` gives 4 (F-085) | done |

