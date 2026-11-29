# RAMBO-1 die schematics: cross-check against our model

Status: first pass, 2026-11-15. Source: `die_schematics/RAMBO-1_schematics.pdf`, five pages, rev A, dated 2026-11-15 in the title
block, traced by the die-photo collaborators (`docs/die_analysis.md`). **Working assumption (the user's instruction): the schematic is
correct.** It is a transcription of a metal-only photo and has not been checked against silicon, so each claim below says
whether it is read straight off the drawing or inferred. Nothing here changes `findings.md` (which holds measurements) or the reference
model; the proposed changes are in section 5.

## Provenance legend (read this first)

This file is the only place where schematic readings are kept in full. Tags follow `docs/findings.md`:

| Tag | Meaning here |
|---|---|
| **[S]** | Read from the schematic only. We have not measured it. Not evidence about the chip until an experiment agrees. |
| **[V][S]** | Measured by us (finding IDs given) **and** drawn the same way. The measurement is the evidence; the drawing explains it. |
| **[S][U]** | A hypothesis that came from the schematic and needs an experiment (H-1, the latch read time). |
| **[S]-conflict** | The drawing and a finding disagree, or my reading of the drawing is unsure. Listed in section 9. |

Rules: a schematic reading never becomes [V]; the F-numbered findings stay measurements only; a model change that rests only on [S] waits for an experiment.

I read the pages by eye from rendered images (the PDF is vector, so `pdftotext` also works). Gate reference designators (E24, G50, ...)
are the collaborators' die-grid coordinates and are used here as names.

`die_schematics/RAMBO-1_trace.svg` is the collaborators' Inkscape working file (a real SVG): 487 cell rectangles, 580 traces and 490 labels in die coordinates, but no photo and no pin-level connectivity (section 10).
An earlier download under the same name turned out to be a saved GitHub web page with no schematic data; it is kept as `die_schematics/RAMBO-1_trace_github_page.html` and can be deleted.

## 1. How to read the drawing

- **Output pad names.** An output net drawn as `/PIN_xxx` (overbar) is the net *before* the pad driver, and the pad driver inverts it.
  Check: PRG /CE is drawn as `INV(NAND(M2 & R/W, /ROMSEL inverted))`, which is high on a read, and the pin is low on a read (F-012).
  CIRAM A10 and the CHR outputs agree (an `INV` after the mux, overbar on the net, true polarity on the pin). `PIN_IRQ_OC` has no overbar
  and is an open-collector driver: the drawn net high pulls the pin low. So **/IRQ is open-collector**, which settles the guess in `CLAUDE.md`.
- Inputs pass through two buffers (page 1, left). The data pins D0-D7 have an input buffer pair named `PIN_CPU_Dn_IN` -> `CPU_Dn_IN` and,
  separately, `PIN_CPU_Dn_OUT` drivers (see section 3).
- The 6 `NC` pads are drawn as pad-to-pad names: outputs `NC_11_12`, `NC_14_15`, `NC_28_29`, `NC_39_40`, inputs `NC_12-13`, `NC_20-21`. They sit
  between bonded pins, so they are the 6 unbonded pads counted in `die_analysis.md`. Pin 19 (`PIN_NC_19`) is drawn as an NC pad too, but we
  have it bonded and it is not unused (section 3).

## 2. Block by block

| Page | Block | What the drawing shows |
|---|---|---|
| 1 | Write decode | `D19` 3-to-8 decoder on CPU A14, A13, A0 (A14 is the high bit). Enable (active low) = `NAND(M2, NOR(/ROMSEL, R/W))`, so a write is a level: **M2 high, R/W low, /ROMSEL low** (F-013). Outputs: X0 `$8000`, X1 `$8001`, X2 `$A000`, X3 **unconnected** (`$A001`), X4 `$C000`, X5 `$C001`, X6 `$E000`, X7 `$E001`. |
| 1 | PRG /CE | `NAND(M2 & R/W, inverted /ROMSEL)`, then pad inversion: low only for M2 = 1, R/W = 1, /ROMSEL = 0 (F-012). One 3-input AND, no state. |
| 1 | Mirroring | `F22` latches D0, `F17` latches D1, both transparent while `/WR_A000` is low. `G41` mux: S = D0, A = PPU A10, B = PPU A11, then pad inversion. D1 reaches only the NC-pad glue. |
| 1 | NC glue | Three NC outputs are gates over the two NC inputs, PPU A11 and the `$A000` bit-1 latch. Not on any bonded pin. |
| 1 | Test outputs | Eight 2:1 muxes drive `PIN_CPU_D0..D7_OUT`. Select = `INV(J18)` (a CIC state latch). Inputs: CIC ROM address bits `ROM_A0..A7` on D4-D7 side, CIC RAM data/control on D0-D3. Enabled by `PIN_CPU_D_OE` (page 4). |
| 2 | Registers | `REG0-5, REG8, REG9`: 8-bit **transparent latches**, enabled by `/WR_REGn`. `REG6, REG7, REGF`: 6-bit **edge-triggered flip-flops**. `$8000` (`WR_8000`): 8 D flip-flops, same edge type. |
| 2 | `$8000` bits | D7 = `CFG_D7` (C), D6 = `CFG_D6` (P), D5 = `CHRMODE` (K), **D4 captured by a flip-flop with both outputs unconnected**, D3-D0 = index `NREG_D3..D0`. |
| 2 | Index decode | `D12` decoder on index bits 2-0, enable `NAND(WR_8001, M2)`; each output is NORed with index bit 3 (or its inverse). Result: `WR_REG0..7` for index 0-7, `WR_REG8` and `WR_REG9` for index 8 and 9, `WR_REGF` for index 15. **Indices 10-14 decode to nothing.** |
| 3 | A12 filter | A chain of 16 resettable flip-flops (J41...J38), 8 clocked on each phase of M2, with a reset path from PPU A12 (`J30` inverter on the input). Output into `H41` and the mode mux. |
| 3 | Prescaler | `H40` and `G52`: a 2-bit counter, reset by `/WR_C001`, clocked by M2: divide by 4. |
| 3 | Clock select | `H37` mux; select = `F30`, a flip-flop that stores `CPU_D0` on `/WR_C001` (the mode bit). One counter serves both modes. |
| 3 | Reload latch | `C32...E40`: eight D flip-flops on `/WR_C000` (`IRQL_D0..D7`). |
| 3 | Counter | Eight `CNTCELL`s with load from the latch, clear, and an XOR/NOR/NAND borrow chain (a down counter). `R2` (set by `/WR_C001`), `R4`, `P4`, `R1`, `R3` form the reload-after-`$C001` and zero-detect logic. |
| 3 | /IRQ | Zero-detect is sampled at the **M2 fall** by `G49`; its output clocks `G50` (D tied to VCC). **`G50`'s reset is held by `E38`**, an SR latch set by `/WR_E001` and cleared by `/WR_E000`. `G50` drives `PIN_IRQ_OC`. |
| 4 | CIC CPU | A 4-bit microcontroller: 12-bit instruction word (`ROM_D0..D11`, latched as `IR0..IR11`), an 8-bit program counter (`ROM_A0..A7`), 4-bit RAM, ALU with carry, I/O to `PIN_CICDIN`, `PIN_CICCLK`, `PIN_CICRST` and `PIN_CICDOUT`. |
| 5 | CHR | Two banks of eight 4:1 muxes (A bank `R0,R8,R1,R9`; B bank `R2,R3,R4,R5`). Final 2:1 mux selected by `C XOR PPU A12`. |
| 5 | PRG | `REG6`/`REGF` chosen by `P XOR CPU A14`; the `$A000` window is `REG7`; the fixed `$E000` window is `CPU A14 OR REG7`, i.e. all ones. Chosen by CPU A13. |

## 3. Cross-check against the model and findings

**Measured and also drawn the same way ([V][S]; the findings in the left column are the evidence):**

| Our statement | Schematic |
|---|---|
| Write = M2 high, R/W low, /ROMSEL low, level-sensitive; A0, A13, A14 only (F-013, F-063) | `D19` + enable gate; no other address input exists |
| `$A001` has no function (F-042, F-053) | X3 output unconnected |
| `$E000`/`$E001` do not use the data byte (F-032) | No data input to `E38` |
| `$8000` bit 4 has no effect (F-039, F-040) | Flip-flop with outputs unconnected |
| Indices 10-14 store nothing (F-039) | Not decoded |
| R0-R5, R8, R9 and `$A000` transparent, R6/R7/RF and `$8000` take effect at the end of the cycle (F-014, F-069, F-089) | Latches vs flip-flops on pages 1 and 2 |
| CHR map, K, C, 2 KB bit-0 replacement (F-006, F-007) | Page 5: select = `K & PPU A10` and `PPU A11`; bit 0 muxed with PPU A10 when K = 0 |
| PRG map, P swap, fixed bank `$1F` (F-009, F-010) | Page 5 |
| Mirroring uses D0 only, PPU A10 vs PPU A11 (F-041) | `G41` |
| Shared 8-bit counter and latch, two clock sources (F-019, F-031) | Page 3 |
| A12 filter is 16 M2 fall counts with a reset on A12 high (F-022, F-051) | 16-stage chain on M2 |
| Enable is a stored level; `$E000` releases /IRQ at once and an expiry while disabled is lost (F-020, F-029, F-031, F-090) | `E38` holds `G50` in reset |
| /IRQ is sampled/asserted at the M2 fall (F-050, F-074) | `G49` clocked by inverted M2 |
| `$C001` restarts the prescaler and the counter (F-024, F-028) | `/WR_C001` resets `G52`, `H40`, `R4`, `P4` |
| /IRQ output type | Open collector (new, section 1) |

**Drawn, not measured, and not visible at the pins ([S] only):**

1. **PRG registers are 6 bits wide**, not 5. The sixth bit (D5) reaches only the unbonded pad `NC_39_40`, a PRG A18. The fixed window is all
   ones, so a 512 KB part would see bank `$3F` there. For this package nothing changes (F-010).
2. **`$A000` bit 1 is stored** (`F17`) and feeds only NC-pad glue. It is invisible on the 40-pin part, consistent with F-041 and F-062.
3. **Fixed PRG window is not a register.** `$E000-$FFFF` is `CPU A14 OR REG7` bit by bit, and `$A000-$BFFF` is `REG7`. There is no hidden constant;
   "bank `$1F`" falls out of the OR (and explains why the power-on PRG banks equal the fixed bank only because the three PRG registers power up as ones).
4. **Index 15 (`RF`) is a real index and 10-14 are not**; this is what the model already does. The decode rule is `index[3] ? {0,1,7} : {0..7}`.

**New, not in our documents (all [S]):**

- **The CIC is on the die as a small CPU** with its own ROM and RAM (page 4): a program counter of 8 bits and a 12-bit instruction, so the ROM is
  at most 256 x 12 = 3072 bits. `die_analysis.md` estimated about 4096 bits from the array; that estimate is now doubtful (the array includes
  decoders and sense cells). Pins 15-18 are `CICDIN`, `CICDOUT`, `CICRST`, `CICCLK` (names from the drawing; which is which pin is in `hardware.md`).
- **Pin 19 is a test-mode input** (next section).
- **A 6-bit PRG and 4 spare outputs/2 spare inputs** exist on unbonded pads; a bigger package variant is plausible.

## 4. Pin 19, and why F-046 is a bus-drive effect (hypothesis H-1: CONFIRMED 2026-11-15, F-099)

Drawn: `PIN_NC_19` -> `M18` buffer -> (a) `G18` inverter -> `PIN_CPU_D_OE`, (b) `M17` AOI22 with `CICRST` and `K17_XQ` -> `/PCRST` (CIC CPU reset),
(c) `M13` NAND with `PIN_CICRST` -> `/CICRST2`. The data-pin test muxes (page 1) drive the CIC's ROM address and RAM bits out on D0-D7.

**H-1:** with pin 19 high the chip enables its data-pin output drivers and drives a CIC internal state onto D0-D7, and the register input
buffers read the pad, so every register "stores" the chip's own constant. The constant `0B` = `0000 1011` fits: the upper nibble would be a CIC ROM
address of 0 (in reset) and the lower nibble `RAM_D3..D0`-type state. This explains data independence (F-046), PPU-line independence, why only writes are
affected, and why the collaborators draw D0-D7 as bidirectional. The polarity of `D_OE` (whether `G18`'s output is active high or low, and whether
`G18` is the enable or a disable) is **not** readable from the drawing.

Predictions: (1) with the Mega's data drivers released and pin 19 high, the bus reads `0B` (or another constant), with pin 19 low it reads `FF` (the
1k pull-ups, R8); (2) the constant may change if the CIC clock (pin 18) is toggled or the CIC reset (pin 17) is pulled, which the jig cannot do now but
the RP2350 adapter's J3 header can. If (1) fails, H-1 is wrong and F-046 stands as measured.

experiment 60 (`experiments/60_p19_drives_data_bus.txt`, **not yet run**) tests prediction 1. It needs the new firmware command `dz` (release D0-D7 for
about 10 us, print `PINA`, restore); the Mega drivers are off only for that read. The firmware change is not compiled or flashed yet (no arduino-cli in
the environment).

## 5. Proposed model simplifications (not applied; items resting only on [S] wait for an experiment)

The reference model (`reference/rambo1.py`) is behaviourally consistent with everything above. The schematic suggests these changes; each is
a restructuring, not a behaviour change, and I did not touch the code or tests:

1. **Replace the `ctrl` byte by named fields** `K`, `P`, `C`, `index` and drop bit 4 explicitly. Same behaviour.
2. **Make the writable-register timing a property of the register**: a `latch` class (R0-R5, R8, R9, mirror: follows the data while the window is open) and
   an `edge` class (R6, R7, RF, `$8000`: loads at the closing edge). Today this is only a comment (F-089).
3. **Derive the PRG outputs from the schematic's three muxes** instead of the 4-entry table: `a13 ? (a14 ? ALL_ONES : R7) : (P ^ a14 ? RF : R6)`. Same results,
   and the fixed bank is no longer a literal. Widen PRG registers to 6 bits and truncate at the pin.
4. **Make `irq` the output of one flip-flop whose reset is `not enabled`**, with the expiry clocked at the M2 fall (what `G49`/`G50`/`E38` do). The
   current `irq`/`enabled`/`_assert_in` triple expresses the same thing in three variables.
5. **Treat pin 19 as a test mode**, not as a forced value, once H-1 is settled. Until then keep the rule `value = 0x0B`.
6. **Leave the IRQ timing machinery alone.** The odd constants (first expiry at 4(L+1)+2 after `$C001`, the early case of F-087, the 17-state filter) come
   from the interplay of the prescaler, `R2/R4/P4` and the filter chain. They are measured; the drawing does not make them simpler, and I did not derive them
   from the gates. Doing that would be the real proof, but needs a netlist-level simulation of page 3 (see section 6).

## 6. What would make the check stronger

- Convert page 3 to a netlist and simulate it against experiments 16-33 and 52-57 (all IRQ timings). That would confirm the drawing and may explain the "5-cycle"
  and "early" rules.
- Ask the collaborators how `D_OE` and the pad drivers (direction) were decided, and whether the pad inversion convention in section 1 is theirs.
- Run experiment 60.

## 7. F-050 (/IRQ one M2 fall after the clocking fall) against page 3 (F-050 is [V][C]; the mechanism is [S])

Disputed by the collaborators; checked 2026-11-15. **The pin-level statement of F-050 is consistent with the schematic**, with one internal detail to correct.

- Measured: /IRQ falls 8 to 10 ns after the M2 fall that follows the fall where A12 is first seen high (jig run 52 at M2-edge steps; console capture F-065, 10 events; CPU mode F-067, 455 events).
- Drawn: the zero-detect (`R1` NOR, `R3` INV) is sampled by `G49`, a flip-flop clocked by inverted M2, so it samples at an **M2 fall**. `G49`'s output clocks `G50` (D = VCC), which drives the open-collector pin. So /IRQ can only change just after an M2 fall (about one gate delay, matching 8 to 10 ns), and never at the fall that sampled A12 if the counter is clocked after it (next point).
- Drawn: the A12-mode counter clock comes from `H41`, a flip-flop clocked by **M2 rising** (`M2_BUF`, not inverted), fed by `J41`, the last stage of the filter chain (clocked by inverted M2). The prescaler `G52`/`H40` is also clocked on M2. So the counter advances at the M2 rise **after** the fall where A12 is seen, and `G49` samples its result at the **next fall**: one M2 cycle after the sampling fall, as F-050 says.
- **Correction:** F-051 and the model say the counter is clocked by the M2 fall at which A12 is high. The schematic says the counter itself moves half a cycle later, at the following M2 rise. This is not visible at the pins (the counter value is not observable) and does not change F-050, but it matters for the order of a `$C000`/`$C001` write against a counted pulse, because the write window opens at that same M2 rise.
- **Not resolved:** I could not read from the drawing how the A12 level resets the filter chain (async level vs sampled). If it were asynchronous, a glitch between falls would count, which F-051 and F-084 measured not to happen; so my reading of that wire is probably wrong. Ask the collaborators what exactly they dispute (the delay count, the edge that clocks the counter, or the filter reset) and which wire they used.

## 8. When is the latch read for a reload? ([S][U]; the model's rule is [I])

Claim: the schematic shows the latch being read about 4 cycles **after** an expiry (at the reload clock), not at the expiry as `reference/rambo1.py` has it
(`self._next = self._t + 4 * (self.latch + 1)`, comment "with the latch at the expiry [I]").

- **Status of our rule:** it was inferred ([I]), never measured. F-028 (run 23) wrote `$C000` only up to t = 17, before the first expiry at t = 22, and F-038 only
  before the expiry in A12 mode. No run wrote `$C000` between an expiry and the next reload, so **none of our data separates the two rules**, and none contradicts the claim.
- **It fits the drawing's structure:** a down counter reloads from the latch on the clock after it reaches zero (load line from `R2`/`R4`/`P4`), and the model's own A12-mode branch
  already does that (`elif self.counter == 0: self.counter = self.latch` on the next clock). Only the CPU-mode branch reads the latch early. By the F-028 analogy (first load 5 cycles after `$C001`, expiry
  one cycle after the counter reaches zero) the read would be about 3 cycles after the expiry; "4" is the prescaler period. I did not derive the exact offset from the gates.
- **Effect on the model:** the repeat period stays 4(L+1) in every case measured; only a `$C000` write in the window between the expiry and the reload differs.
- **Test:** `experiments/61_latch_read_after_expiry.txt`, generated by `tools/gen_irq_latch_read.py`, not yet run. L = 9 (first expiry t = 42, disabled so lost), `$C000` <- 1 written at t = T,
  `$E001` at t = 49. The second expiry is at 50 if the new latch was used and 82 if the old one was; the T at which it flips gives the read time (model: T <= 42; claim: T about 45 or 46).
  One `$C000` write costs one cycle, so this is within the jig's 1-cycle resolution (as run 23).
- Until run 59 is done the model keeps the [I] rule, and `functional_description.md` section 6.2 should not say more than F-028 does.

## 9. Status of every schematic-derived claim

| Claim | Source | Status |
|---|---|---|
| Write decode, `$A001` unconnected, `$8000` bit 4 unused, indices 10-14 undecoded, latch/flip-flop split, CHR/PRG/mirror maps, shared counter, /IRQ sampled at M2 fall | schematic p.1-3, 5 | **[V][S]**: each matches findings F-006 to F-014, F-039 to F-042, F-050, F-053, F-069, F-089 |
| /IRQ is open-collector | schematic p.3 | **[S]**; the 10k pull-up on the cart is consistent but does not prove it |
| Output nets with an overbar are before an inverting pad driver | my reading, three consistent cases | **[S]**; ask the collaborators |
| PRG registers are 6 bits, fixed window is `A14 OR REG7`, `$A000` bit 1 stored | schematic p.2, 5 | **[S]**: invisible at the 40-pin pins, cannot be measured |
| CIC is a 4-bit CPU, 8-bit PC, 12-bit instructions, ROM at most 3072 bits | schematic p.4 | **[S]**; the 4096-bit figure in `die_analysis.md` is an optical estimate |
| Pin 19 enables CIC test outputs on D0-D7; this explains F-046 | schematic p.1, 4 | **[V][S]**: F-099 (the chip drives $0B on D0-D7 with pin 19 high); `PIN_CPU_D_OE` is active low (netlist and measurement agree); the byte's lower nibble depends on CIC state not in the drawing |
| Counter advances at the M2 rise after the sampling fall (`H41` clocked by M2 rising) | schematic p.3 | **[S]**; conflicts in wording with F-051 (which states the fall); not visible at the pins; unsettled |
| A12 resets the filter chain asynchronously | my reading of p.3 | **[S]-conflict**: contradicts F-051, F-084 (measured); probably a misreading |
| Latch is read at the reload clock, 3-4 cycles after an expiry | collaborators' reading of p.3 | **[V]** by F-091 (run 61); the netlist predicted the 45/46 boundary before the run; the model's old rule [I] was wrong |
| Four spare outputs and two spare inputs on unbonded pads | schematic p.1 | **[S]** |

## 10. Machine-extracted netlist ([S]) and its checks (2026-11-15)

`tools/netlist/` extracts the netlist from the PDF's vector drawing (no eyeballing): `docs/netlist/rambo1_netlist.json`, 490 instances and 741 nets. Method, rules and status: `tools/netlist/README.md`.

- **Structure checks passed:** every drawn designator became one body; every body has the pin count its type requires; no multi-driven net, no undriven input, no dangling input
  (169 unused outputs, each drawn with an x). The count of drawn cells (487) equals the number of cell rectangles in the Inkscape file.
- **Page 4 is included** (the CIC, including K14 and M17, the two compound cells), so the pin 19 and CIC-reset paths can now be read from the netlist rather than by eye.
- **Independent cross-check against the Inkscape trace:** of 87 traces that touch two or more named cells, 84 agree with the PDF netlist. The 3 that do not:
  (a) a trace between `R2` and a cell the SVG calls `R5` (a DFFR beside the IRQ latch `R2` and `P4`); the PDF has an `R4` there and no `R5`, so this is probably a naming difference between the two files (same type, same place), to be confirmed with the collaborators;
  (b) a second trace touching `R5`, same cause; (c) a trace named `H2` that touches `L1` (a CIC counter cell and a mapper register latch, which cannot share a wire), most likely a false hit from my 3-unit touch tolerance.
  Only 228 of the 487 SVG cells carry a designator, so this check covers a minority of the wiring.
- **Not yet known:** what the cell types do (no definitions are in the drawing). Behaviour of `DFFR` reset (async or sync), `CNTCELL` (load and clear priority), `LATCHSR` and `MUX41N` select order must be assumed, and the disputed
  timing questions in sections 7 and 8 depend on exactly those. A simulation that matches our measurements supports the assumptions; one that does not leaves the assumption, the drawing and the extraction all in doubt.
- **Next:** generate an HDL model (cell library plus structural top) and run it against the experiment data; language choice (VHDL with the installed `ghdl`, or Verilog if `iverilog` is installed) is open.

## 11. Simulating the netlist against our measurements (2026-11-15)

`hdl/rambo1_die.v` (generated, 490 cells) was run in iverilog and compared cycle by cycle with `reference/rambo1.py` on identical bus stimulus (`tools/netlist/simcompare.py`).
Everything on the netlist side is **[S]**; the model side is measured behaviour ([V]/[C]). Method and files: `hdl/README.md`.

**1. Banking, mirroring, /CE: exact.** 800 random cycles (writes to every register, indices 0 to F, random PPU A10 to A12, reads at the four PRG windows): 0 mismatches on PRG A13-A17,
CHR A10-A17, CIRAM A10 and /CE. Needs one cell assumption, **[S][U]**: the drawing's `LATCH` is transparent while `LE` is **low** (the `/WR_REGn` nets idle high). That agrees with F-066/F-070 (transparent in the window)
and with F-089 (the PRG registers load at the window's end: flip-flops clocked by the rising `/WR_REGn`).

**2. IRQ: the cell assumptions were found by search, then matched exactly.** The drawing does not define `DFFR`, `CNTCELL`, `LATCHSR`. Trying every combination (`tools/netlist/variants.py`) against the model:
exactly one set gives **0 mismatches over 252 CPU-mode cycles and 1010 A12-mode cycles** (first expiry 4(L+1)+2; A12 expiry at pulse L+2; period; $C001 restart):
`CNTCELL` loads when the pin drawn as `/LD` is **high**, `CNTCELL` is clocked on the **falling** edge, `DFFR` resets **asynchronously**, load is synchronous, CLR is active high. **[S][U]**, each is a guess that the data selected.
- *A synchronous-reset `DFFR`* (suggested by the user, unconfirmed) is rejected in this assumption context: 80 to 450 mismatches whatever else is chosen. A different, still-unknown error elsewhere could hide a correct reading, so this is evidence, not proof.
- New structure **[S]**: the reload latch drives the counter from the flip-flops' **inverted** outputs (`IRQL_Dn` is `/Q` of `C32`..`E40`), so the counter loads ~L and counts **up**; the load happens at the first counter clock after the zero-detect, or after `$C001` (`R2`/`R4`/`P4`).

**3. The latch is read after the expiry, not at it** (the collaborators' claim, section 8): reproduced by the netlist. Prediction for experiment 61 (`tools/gen_irq_latch_read.py`): after an expiry at t = 42, a `$C000` write in cycle **45 or earlier** is used for the next interval,
one in cycle **46 or later** is not (second expiry at 50 or 82). The model as it stands uses 42 as the boundary. A model with the read moved to 3 cycles after the expiry (`simcompare.py --late-latch 3`, not applied to `reference/rambo1.py`) removes the mismatches in the two fuzz seeds I analysed in detail.
**Run 61 on the jig (2026-11-15): the boundary is exactly T = 45/46, as predicted** (F-091). The model was corrected (`reference/rambo1.py`, test added). Boundary sweeps with predictions written first (runs 62 and 63, F-092) then matched the model and the netlist in all 43 segments, for L = 0 to 63 and in A12 mode.

**4. Fuzz divergences: one cause found (2026-11-15).** The 10 of 20 seeds that still diverged after F-091 all shrank (`tools/netlist/shrink.py`) to a minimal sequence containing a `$C000` write of 0: the model repeated CPU-mode expiries at 4 cycles for L = 0, the netlist expires once per `$C001`.
Run 64 on the jig confirmed the netlist (F-093: 1 expiry, model predicted 14). The model was corrected. The resume timing after latch 0 was then swept on the jig (run 65, F-094: 38 of 38 segments as predicted). Now **120 of 120** random fuzz seeds agree with the netlist, the 40 unit tests and the six test ROMs pass; the regression gate's baseline is 20 of 20.

**5. Not covered:** power-on state (netlist flip-flops start at 0, so F-001 to F-004 and F-034 are not tested), the A12 filter against F-084/F-087 timing at sub-cycle resolution, pin 19 (the CIC's ROM and RAM are not in the drawing, so H-1 cannot be simulated), and anything below one M2 cycle.

## 12. Power-on state in the netlist (2026-11-15)

Everything here is **[S]** or **[S][U]**; the measured facts it is compared with are F-001 to F-004, F-034, F-035, F-078, F-079, F-085 and F-088. Tools: `tools/netlist/poweron.py` (per-cell initial values through the `INIT` parameter, replays of the jig's experiments), `hdl/tb_rambo1.v` (`+dinit=HH` sets the idle data bus).

**1. The A12 filter chain only has thermometer states.** The 16 `DFFR` stages of page 3 have `D` and `/RESET` both wired to the previous stage's `Q` (only the first has `D` = not A12, no reset). A stage is therefore forced to 0 as soon as the previous one is 0, and a 1 reaches the next stage one M2 fall later. Valid states are "the first f stages set". Consequences:
- The reset by A12 high is one fall wide only if the reset is **asynchronous**: with a synchronous reset the clearing would ripple one stage per fall. The `DFFR_SYNC_RESET` variant (the user's Xilinx-style guess) fails the model comparison badly (80 to 450 mismatches whatever else is chosen, `tools/netlist/variants.py`). So `DFFR` is asynchronous in this netlist, **[S][U]**.
- F-085's start values (8 after a short power cycle, 5, 4, 3, 2 after longer ones) are the length of the leading run of surviving 1s; a leakage that clears stages one by one would shorten the run with off time. Hypothesis only, **[S][U]**.
- Replaying the jig's experiment E4b (L idle cycles, `$E000`, `$C000`, `$E001`, `$C001`, n idle cycles, a test pulse) on the netlist with a thermometer start of f0 stages gives the threshold **n\* = 12 - f0 - L** (swallowed when the filter is full at `$C001`), the same as the model. The measured anomaly (F-085: n\* = 3 at L = 0 and f0 = 8, the formula gives 4) is **not explained** by the netlist; it is probably an artefact of the first cycle after power-on (one more M2 fall), unresolved.
- A testbench pitfall found on the way: starting the simulation with M2 low gives the chain's falling-edge clock a spurious edge at t = 0 (one count too many). M2 now idles high, as on the jig.

**2. Power-on state (hypothesis H-PO, bus capture, was the first idea). REFUTED (F-095): D0 held low (Mega jumper, twice) and then ALL of D0 to D7 held low (RP2350 `coldlow`, 4 starts) left the power-on state unchanged. The power-on state is intrinsic to the cells.** The flip-flops of the register file have no reset pin and are clocked by the rising edge of the decode strobes (`/WR_REGn`, `/WR_8000`, `/WR_C000`, `/WR_C001`). When the supply rises these strobes rise too, and the flip-flops **capture whatever is on the data bus; the cart's pull-ups (R8) hold it at $FF**. The latches (CHR registers, `$A000`) are transparent only while their strobe is low, so they keep their start value, 0. The netlist simulation shows this directly (it happened by accident first: with every cell initialised to 0 the PRG banks still read $1F). With D = $FF it gives:

| Measured | Where it comes from in the netlist |
|---|---|
| PRG banks $1F in all windows (F-002) | `REG6`, `REG7`, `REGF` flip-flops capture bits 0 to 4 of $FF |
| CHR 0 and 1 KB layout, A10 not following PPU A10 (F-003) | CHR latches stay 0; `CHRMODE` (`$8000` bit 5) captures 1, so K = 1 |
| Latch $FF (F-035, F-036) | the eight `IRQL` flip-flops capture $FF |
| The counter runs in CPU mode from power-on (F-088) | the mode flip-flop `F30` captures D0 = 1 |
| Mirroring vertical (F-004) | the `$A000` latch is not clocked, stays 0 |
| The registers survive a supply that only drops to about 1 V (F-078) | no rising strobe edge, so no new capture |

The original Tengen board's D0-D7 pull-ups (R8, copied to the jig cart) would then be there to give this defined start state (a reset vector must be reachable at power-on).
**Prediction, testable:** the power-on state depends on the data bus at the supply rise. With D = $FE (D0 held low during power-up): PRG bank $1E in the three switchable windows, no CPU-mode counter (A12 mode), so no /IRQ fall in 1400 idle cycles after `$E000`, `$E001`. D5 low: K = 0 (CHR A10 follows PPU A10). Procedure and expected values: `experiments/66_poweron_bus_capture.txt`. **Run 2026-11-15: the prediction ($1E, no CPU-mode /IRQ) did not occur** (F-095).
Not explained by capture (no data input): the asserted /IRQ at power-on (needs `E38` = 1 and `G50` = 1, because `G50`'s reset is level-sensitive, so `G50` = 1 with `E38` = 0 cannot persist) and the counter's own state.

**3. F-088 and F-098 (first /IRQ fall 1014 to 1019).** Revised 2026-11-15 after the testbench was made to ignore the strobes' edge at t = 0 (`NOCAPTURE`): with the capture artefact gone, the rule state (flip-flops 1, everything else 0, plus `E38` = `G50` = 1 for the asserted /IRQ) and the jig's first-cycle edge, the four values are: prescaler pair (`H40` = `G52`) (0, 0) -> 1018, (1, 1) -> 1019, with the counter's lowest cell `N2` = 0; `N2` = 1 (one counter count) -> 1014 and 1015. `R2` = `R4` = `P4` = 0. F-098: short powered history N2 = 0, 150 s of power N2 = 1. Higher counter cells at 1 would move the first fall by 8 cycles or more (never seen), so they start at 0. A fit, exact in the cells named. (Two earlier versions of this paragraph, with the capture artefact and then without the jig's edge, attributed the values to other cells; both superseded.)
**4. Limits.** Zero-delay-class simulation: the real order in which the strobes rise during the supply ramp is not modelled (my testbench has all strobes settle within a nanosecond), nor the analogue retention of F-078/F-079 (/IRQ's seconds-long decay). The capture hypothesis was tested twice with a D0 jumper and not confirmed (F-095); it stays a plausibility argument. Next steps: verify the jumper with a meter on the chip's pin 33 during power-up, try holding all of D0 to D7 low (RP2350 firmware 0.5 `coldlow`, `firmware/rp2350_jig/tools/e11_poweron_bus.py`; netlist prediction for all-low: PRG banks $00 in the three switchable windows, K = 0, no CPU-mode /IRQ), and consider that the power-on state is intrinsic to each cell.

**5. What replaced H-PO (2026-11-15), [S][U] with one confirmed prediction.** All measured register power-on values fit one rule: **every `DFF` cell starts at 1 and every `LATCH` cell at 0**. DFF: PRG registers $1F (F-002), `CHRMODE` K = 1 (F-003), the reload latch $FF (F-035), the mode flop = CPU mode (F-088). LATCH: CHR registers 0 (F-003), `$A000` 0, vertical (F-004).
The rule also predicted what had never been measured: the `$8000` register's index flops (`DFF`) start F and its P flop 1, so a `$8001` write before any `$8000` write lands in RF. **Measured on 9 of 9 cold starts (F-096, E12): confirmed**, and the model's assumed power-on value (index 0, P = 0) was wrong; the model is corrected.
Still open: the `DFFR`, `LATCHSR` and `CNTCELL` start values (the counter's first expiry ranged 1015 to 1019 over the starts of this session, so some of those cells are not fixed), and `C` (unobservable).

**6. The counter's start-state spread (2026-11-15, F-097, F-098; attribution corrected, see section 12.3).** The first /IRQ fall after power-on is a reproducible function of the powered history before the cold start (20 starts: 0 s 1019, 10 s 1018, 60 s with `$E000` 1019, 150 s with `$E000` 1014, 150 s 1015; 4 of 4 repeats each). In the netlist, single flips of `H40`, `G52`, `H41` (prescaler and edge-detector flops) move the value by 3, 2 and 4 cycles, `R2` by 4 the other way: those are the cells whose start state depends on history. Not toggling lines before the first M2 cycle: no effect. Provenance: measurement [V] (F-098); the cell attribution [S][U].

**7a. Resolution (2026-11-15).** The unresolved point of section 7 (how A12 resets the filter chain) is settled by the netlist: only the first chain stage reads A12 (its `D` is not A12), at the M2 fall; every later stage is forced to 0 by the previous stage going low (section 12). So A12 is sampled at the fall only, as F-081 and F-084 measured, and my "asynchronous level reset" reading was wrong.
Simulated timeline of a counted A12 pulse (unit delays, 580 ns cycle, A12 high from 20 ns before the M2 rise): M2 fall (+280 ns): the filter's last stage clears; the next M2 rise (+580): the edge detector `H41` changes and the counter's clock edge occurs, the zero-detect goes high; the next M2 fall (+860): `G49` samples it, `G50` is clocked, **/IRQ asserts about 1 ns later**. That is one M2 fall after the sampling fall: **F-050 is reproduced by the netlist.** (F-050 measured: jig run 52 and console 8 to 10 ns after the M2 fall, F-065, F-067.)

## 13. Pin 19 and the Rabbit CIC's lock/key pin (external information, 2026-11-15)

**Source and status.** The user supplied a description (origin not given) saying that the Tengen "Rabbit" CIC clone (337002-001) enters a factory test mode when its lock/key pin (CIC pin 4) is pulled high outside a console, with the chip's serial output then streaming internal ROM and state data while it is clocked. **This is an unverified external claim, [E].** A web search (2026-11-15) supports only the background: on a standard CIC, pin 4 is the lock/key select (high = lock, low = key; carts tie it low), the Rabbit was fully reverse-engineered in 2006 and cloned with a PIC, and a NESdev thread says the Tengen chip had a debug port that showed the internal state of the processor and that **no ROM was dumped**. No source found confirms a pin-4 test mode or a ROM dump (https://nesdev.org/wiki/CIC, https://www.nesdev.org/wiki/CIC_lockout_chip_pinout, https://nesdev.nes.science/f9/t1219.xhtml).

**How it fits what we measured and drew** ([S] and [V]):
- RAMBO pin 19 is tied to GND on the original board, exactly as a cart CIC's pin 4 is (key mode). The schematic (page 4) feeds pin 19 into the CIC reset logic (`M17`, `M13`) and to the data-pin output enable, so it plays the role of the CIC's lock/key and test-select input. Pin 19 high = the chip drives D0-D7 with the CIC's test outputs (F-099, **[V]**).
- The test outputs the drawing shows are the CIC **program counter** (`ROM_A0..A7`) and RAM/control bits on the eight data pins, selected by a CIC state latch: a parallel view of the processor's internal state, as the NESdev thread describes ("shows the internal status"), **not a serial dump of ROM data**. The ROM data bits (`ROM_D0..D11`) go only to the instruction latches; the drawing has no path that puts them on a pin, so reading the CIC program would need inference from a long address and state trace, not a direct readout.
- The cart's J3 header gives access to the CIC pins (`docs/cart_netlist.csv`): J3 pin 1 and 6 GND, pin 2 CIC toPak (RAMBO 15), pin 3 CIC toMB (16), pin 4 CIC reset (17), pin 5 CIC clock (18).

**Not done.** Clocking the CIC while pin 19 is high and reading D0-D7 (`dz`) was not tried; the user closed the pin 19 work earlier. If reopened it would need two Mega outputs wired to J3 pins 4 and 5 (the J2 map does not carry them) and a slow clock; whether the CIC is static (survives a slow clock) is not known.

**7. What is left of the power-on state: an observability map (2026-11-15).** `tools/netlist/poweron_map.py` flips each of the 181 sequential cells' start value (from the rule state) and runs three batteries (bank/mirroring image with a `$8001` write, the first expiry, an A12-mode sequence); a cell is observable if any pin differs. Result (`docs/netlist/poweron_observability.json`):
- **101 cells change a pin**: the 88 bank and control register cells (CHR 64 latches, PRG 3 x 5 visible bits, `$A000` bit 0, K, P and the index: all measured, F-002, F-003, F-004, F-096) and 13 counter-side cells (the mode flop `F30`, the prescaler pair, the eight counter cells, `R2`, `R4`: F-035, F-088, F-098).
- **80 cells change no pin** in these batteries: the 16 A12 filter stages (one flipped stage is forced back by the stage before it; only a thermometer pattern of several is visible, F-085), the 47 CIC cells (visible only through the pin 19 byte, F-099), the three sixth PRG bank bits, `$8000` bit 4 and C, `$A000` bit 1, the eight reload-latch flops (visible only after the first expiry: they are $FF, F-035), and `G49`, `H41`, `P4`.
So there is no further observable power-on cell to find at the pins. The filter's start pattern against powered history was then measured (E14, F-100): 7 stages set after a short history, 10 after 10 s or more, constant out to 150 s. What is not settled: why the start pattern stops at 10 stages, and the 47 CIC cells (the pin 19 byte is $0B on the chip; the netlist gives $05 with the CIC cells in the rule state or all zero: the lower nibble comes from CIC RAM and ROM contents the drawing does not contain).

