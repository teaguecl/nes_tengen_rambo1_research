# RAMBO-1 test ROM suite: design

**Status (2026-11-02): all six groups are built (62 tests, `rom/`) and all pass on the real chip and cart.** Sections 1 to 9 are the original design of 2026-10-31 and are kept as the record of the plan (the words "nothing is built" below refer to that date); sections 10 to 17 are the build log with the hardware results. The current test list is in `rom/README.txt`. Expected hardware results came from `docs/findings.md`
(at the time F-001 to F-054, one chip, jig resolution of whole M2 cycles). Emulator behaviour comes from **reading source code, not
from running the emulators**: every "Mesen2" or "Nestopia" prediction below is a prediction until the ROM has run on that
emulator. Where the hardware result is not yet known, the test is an exploratory discovery test (section 6) and the first
real-hardware run defines the expected value.

## 1. Goals

1. Test as much of the chip's functional behaviour as a NES program can observe.
2. Include tests that pass on real hardware and fail on Nestopia and Mesen2, so the suite also corrects the emulators.
3. Blargg style: small ROMs ordered from basic to advanced, a later test runs only if the earlier ones it depends on
   passed, every ROM reports on screen (visual) and in a fixed machine-readable form (automation).

## 2. Sources examined

| Emulator | File(s) read | Notes |
|---|---|---|
| MesenCE | `Core/NES/Mappers/Tengen/Rambo1.h`, `Core/NES/Mappers/A12Watcher.h`, `BaseMapper.h/.cpp` from `nesdev-org/MesenCE` master (pushed 2026-10-07) | The emulator the user named. Its `Rambo1.h` differs from upstream (section 3.1). |
| Mesen2 (upstream) | same files from `SourMesen/Mesen2` master | Kept for comparison; columns headed "Mesen2" below are upstream. |
| Nestopia | `source/core/board/NstBoardTengenRambo1.cpp` and `.hpp` from `0ldsk00l/nestopia` master | Uses `Timer::A12`/`Timer::M2` helper classes, which were not read (filter 16, IRQ delay 2 from the header). |

The source was downloaded as untrusted data into the session scratchpad and only read.

## 3. Where the emulators differ from the measured chip

"HW" = measured on the jig. "Predicted" = derived by reading the code above. The Mesen2 column is upstream Mesen2;
section 3.1 gives MesenCE, the user's target.

| # | Behaviour | HW (evidence) | Mesen2 (predicted) | Nestopia (predicted) |
|---|---|---|---|---|
| D1 | Power-on PRG windows $8000/$A000/$C000 | all bank $1F (F-002) | registers zeroed: bank 0 expected for the windows; not mapped explicitly by the source read | banks 0, 1, 2 |
| D2 | Power-on CHR | all outputs bank 0, 1 KB layout (F-003) | no explicit mapping in `InitMapper` | 2 KB layout, banks 0..7 (`chr[i]=i`) |
| D3 | Power-on mirroring | vertical (F-004) | taken from the iNES header | taken from the header |
| D4 | Power-on /IRQ | asserted until $E000 (F-001, F-034) | not asserted | not asserted |
| D5 | Power-on IRQ latch | $FF (F-035) | 0 | 0 |
| D6 | R0/R1 odd value, 2 KB mode | bit 0 replaced by PPU A10, so banks (R0 & ~1) and (R0 | 1) (F-007) | maps R0 and R0+1, so odd R0 = 3 gives banks 3, 4 | masks bit 0 (`>> 1`): matches HW |
| D7 | Change K, P or C by writing $8000 only | **mapping changes at once, no $8001 needed** (F-040 and F-006/F-009, run 35: every high-nibble value, fingerprint taken with no $8001 write) | `$8000` write only stores the byte; mapping refreshes at the next $8001 write | refreshes at once |
| D8 | A12-mode first expiry, L = 0, 1 | counted edge L+2 = 2, 3 (F-021) | edge 1, 2 (the Hard-Drivin' special case `L <= 1`) | L = 1: every edge (`latch == 1` forces count 0) |
| D9 | A12-mode first expiry, odd L | edge L+2 for L = 3, 5 (F-021) | L+2 | L+1 (the `latch | 1` rule) |
| D10 | A12 filter | 16 M2 falls with A12 low (F-022, F-051) | rise counts when A12 was low for more than 30 PPU cycles (about 10 CPU cycles) | 16 (header constant) |
| D11 | $C000 written between counted edges 1 and 2 | takes effect for the first interval (F-038) | latch copied at edge 1: late write ignored | same: copied at the first clock |
| D12 | Filter not full at $C001 | first edge counts, expiry at L+1 (F-052) | no such rule: L+2 or the edge is lost | reload path depends on a `cycles` heuristic |
| D13 | CPU mode first expiry | 4(L+1)+2 (F-018) | first clock at 4 cycles, then `L+2` or `L+1` clocks: about 4L+9 for L >= 2, 9 for L = 1, 5 for L = 0 (offset convention unverified) | `count |= 2` and `cycles` heuristics: not worked out |
| D14 | CPU to A12 switch at $C001 | clean restart, nothing carries over (F-026) | `_forceClock` hack gives an extra clock, so the counter has already reloaded | none |
| D15 | Registers at aliased addresses (A1-A12) | **unknown**: the jig does not wire them | whole 8 KB window decodes with `addr & 0xE001` | same (maps every 2nd address in 8 KB) |

D7 (upstream Mesen2 only; MesenCE fixed it, section 3.1) is a discriminator: it is already measured on hardware (run 35), so the ROM test needs no new jig data.
(I first thought it was unmeasured, because runs 05 and 07 always write $8001 last. Run 35 covers it: from a K=1 baseline
it writes only $8000 with each high nibble and the CHR/PRG fingerprint changes straight away.)

### 3.1 MesenCE versus the chip

MesenCE reworked `Rambo1.h` (power-on state, register split, mirroring). The IRQ code is unchanged from upstream, so
D8-D14 apply to MesenCE as they do to Mesen2. Predicted results (source reading only):

| # | MesenCE | vs HW |
|---|---|---|
| D1, D2, D5 | power-on registers come from `GetPowerOnByte(default)`: with the default setting (not randomised) R6=0, R7=1, RF=2, R0..R5 = 0,2,4,5,6,7, R8=8, R9=9, `Reg8000`=0 (2 KB layout), latch 0, counter 0 | PRG windows show banks 0/1/2 instead of $1F; CHR windows show distinct banks instead of all bank 0; latch 0 instead of $FF: fail. With `RandomizeMapperPowerOnState` on, they are random |
| D3 | `UpdateMirroring()` at init, `RegA000` = 0, so vertical regardless of the header | passes; the header trick fails to catch CE (still catches upstream Mesen2 and Nestopia) |
| D4 | no IRQ source set at power-on; `_irqEnabled` = 0 | fails (/IRQ not asserted) |
| D6 | 2 KB mode maps half 1 as `R0 | 1` (fixed) but half 0 as raw `R0` | odd R0 = 3 gives banks 3, 3 instead of 2, 3: **still fails**, on the first half only |
| D7 | `$8000` write now calls `UpdateState()` | passes (this discriminator catches upstream Mesen2, not CE) |
| new D16 | `UpdateChrMapping` uses `a12Inversion = _chrMode << 6` (0x40); upstream used 0x04 | **Confirmed by running (section 10):** the slot times the 1 KB page size wraps in a 16-bit address, so slot 64 maps to slot 0 and C = 1 never inverts. Any ROM that sets the C bit sees the wrong banks |
| new D17 | CHR/PRG state is rebuilt from `Reg8000` at every `$8000` write | none observed; the same state machine as HW for the registers measured |

## 4. Test-ROM conventions

### 4.1 ROM layout

- iNES 2.0, mapper 64, PRG 256 KiB, CHR 256 KiB, so every bank bit (5 PRG bits, 8 CHR bits) is visible. Header
  mirroring is set to **horizontal** on purpose: the chip powers on vertical, so an emulator that honours the header fails D3.
- Flash: U2 (PRG) and U3 (CHR) are 4 Mbit parts (512 KiB each; the user's part number SST39F040-70, the netlist says
  SST39SF040). Pin A18 of each is tied to GND on the cart (`docs/cart_netlist.csv`), so exactly 256 KiB of each is
  addressable, which matches the RAMBO's 5 PRG and 8 CHR bank bits: the whole suite fits and nothing is wasted.
- Cart caveat for Group 3: the flash PRG chip's /CE is /ROMSEL (U2-30) and its /OE is switched by SW2 between the RAMBO
  PRG /CE output and another source (netlist: `PRG_OE_N`, `RAMBO_PRG_CE_N`). SW2 must select the RAMBO output for any
  test that depends on /CE gating (bus-conflict test). Which SW2 position that is has to be confirmed on the board.
- **No PRG-RAM** exists on this mapper, so Blargg's `$6000` protocol cannot be used. Section 4.3 replaces it.
- Every 8 KiB PRG bank n starts with a 16-byte identity block (n, ~n, then a fixed pattern). Every 1 KiB CHR bank n starts
  the same way. Mapping tests read the identity block back: PRG through the CPU, CHR through $2006/$2007. They do not rely
  on what the screen looks like.
- Bank $1F ($E000-$FFFF, always mapped) holds the shared library (print, delay, status, IRQ handler, test framework) and the
  tests. Code that must execute while a window is remapped runs from this fixed bank or from RAM. A ROM per group keeps
  the 8 KiB fixed bank sufficient.
- A font bank is reserved in CHR (the same 64-tile font in a fixed, known bank). The text screen maps it with a known
  register setup before drawing.

### 4.2 Test structure

- A test is a routine that returns a result code in A: 0 = pass, 1 = not run (dependency failed), 2 or more = fail code
  unique within the ROM.
- Tests are ordered. A test names its dependencies; if a dependency failed, the test reports "skipped", not "fail", so a
  single basic fault does not produce pages of noise.
- Where possible, a test compares **differences** (period, slope, bank deltas) rather than absolute cycle counts, which
  removes the unknown fixed interrupt latency (section 5.1).
- Discovery tests (section 6) record a value and print it. They are never marked fail.

### 4.3 Reporting (visual and programmatic)

1. **Screen:** one line per test: name, `PASS`, `FAIL nn` or `SKIP`, with a green or red background (palette entry $3F00)
   for the whole run. Final line: `ALL PASSED` or `n FAILED`.
2. **RAM block** (replaces `$6000`): `$0300` status (`$80` running, `$00` all passed, otherwise first failing code),
   `$0301-$0303` signature `DE B0 61`, `$0304...` zero-terminated text of the report. Emulator harnesses read it through
   a debugger or Lua script. Same layout and status values as Blargg, relocated.
3. **Audio:** beep count equals the status code (Blargg's convention) for runs without a display.
4. **Hardware automation (optional):** the status and text are also shifted out on controller port 1 strobe (`$4016` bit 0)
   at a slow fixed rate, so an Arduino on the controller port can read them. This needs the user's agreement (section 8).

## 5. Test groups

Each group is one ROM, ordered by dependency. "Em." marks the emulator-discriminating tests (section 3 number).

### Group 1: power-on state (valid only after a power cycle)

The reset button does not reset the mapper, so these results are meaningful only after power-up. Nothing in this ROM writes
any mapper register before the checks finish. The ROM prints "POWER CYCLE REQUIRED" and runs the group last-state-safe
(the checks never write registers). It cannot tell power-up from reset; this is stated on screen.

1. PRG window identity at $8000, $A000, $C000 reads bank $1F (D1).
2. CHR identity through $2007 for all 8 windows reads bank 0 in 1 KB layout (D2).
3. Nametable mirroring is vertical (write $2000/$2800 test bytes, read back) (D3). Header deliberately says horizontal.
4. /IRQ asserted: disable APU frame IRQ first (`$4017 = $40`, read `$4015`), clear I, expect an interrupt at once. Without that
   first step the APU frame IRQ would be mistaken for the mapper (D4). Then write $E000 and confirm /IRQ is released.
5. Latch is $FF: write $C001 = 1 (CPU mode) without writing $C000, enable, and measure 1026 cycles +- 8 to the interrupt (D5).

### Group 2: PRG and CHR banking

1. PRG: each of R6, R7, RF with several bank numbers; P bit swaps $8000/$C000 (F-009).
2. PRG width: values `$20+n`, `$40+n`, `$80+n` read bank n (bits 5-7 ignored) (F-010).
3. CHR: R0-R5 in 2 KB and 1 KB layouts; C inversion; every window (F-006).
4. CHR 2 KB pair: odd R0 and R1 values map the pair (R&~1, R|1) (D6).
5. R8 and R9 appear only with K = 1; they keep a value written while K = 0 (F-049).
6. Index $A-$E and $8000 bit 4 change nothing (F-039, F-040).
7. **Mode change alone** (D7): load the registers, then change only the K, P or C bit with an $8000 write (no $8001) and
   read the mapping back at once; it must follow the new bits (run 35).
8. Mirroring: $A000 bit 0 only; bits 1-7 ignored; $A001 changes nothing (F-041, F-042).
9. Hidden-effect sweep: write $A001 with several values and check banks, mirroring and IRQ are unchanged (F-053).

### Group 3: bus behaviour

1. **No bus conflict:** write a value to ROM addresses whose ROM byte differs (and AND/OR of the two differs from the
   value). The register must take the written value, not a conflict result (consistent with /CE high on writes, F-012).
2. Read-modify-write (`INC`, `DEC`, `ASL`, `LSR`) on $8001, $A000, $C000 produces the final computed value (the double
   write) (discovery if the jig cannot state the result: back-to-back windows are open item in the functional description).
3. **Address aliasing** (D15): write the same data to $8002, $8004, $8010, $8100, $9000... and observe whether it acts as
   $8000/$8001. Discovery test; records which aliases work.

### Group 4: CPU-cycle IRQ (needs the cycle-accurate delay routine)

All timings via the threshold method (5.1).

1. /IRQ held after E000: released; disabled gives no interrupt (F-020).
2. First expiry for L = 0, 1, 2, 3, 4, 8, 16, 255: **slope check**: threshold(L+1) - threshold(L) = 4, including L = 1 -> 2
   (D13: Mesen2's special case gives 8).
3. **Start-up**: first interval is the period plus a fixed 2 cycles (F-018, F-019). Needs the offset-free method (5.1).
4. Period 4(L+1): second and third interval (F-019).
5. Expiry while disabled is lost; enable later; next expiry fires (F-031).
6. Counter keeps running disabled; $E000 + $E001 does not restart it (F-029, F-030).
7. $C001 does not release /IRQ; $C001 restarts the counter (F-024, F-025).
8. Latch capture window: $C000 written 1..5 cycles after $C001 sets the first interval; later does not (F-028).
9. **Mode switch CPU -> A12** at $C001: next A12 sequence behaves as a clean start (D14).

### Group 5: A12-mode (scanline) IRQ

A12 is toggled with $2006 pairs (rendering off), with exact CPU-cycle spacing, so the pulse count and the low time are
controlled. $2006 timing alignment to M2 is tolerated by testing thresholds.

1. Edge count to first IRQ for L = 0..8 with a full filter: expiry at L+2 (F-021) (D8, D9).
2. Period L+1 for L = 1, 2, 3, 4 (F-037). Then L = 5..8 and 16 as discovery.
3. **Filter threshold:** sweep the low time between rises from 5 to 24 CPU cycles; find the smallest that counts. HW expected
   near 16-17 cycles; Mesen2 about 11 (D10).
4. A12 high without an M2 fall never counts; a long high counts once (F-023). The $2006 method cannot make sub-M2 pulses:
   this part stays on the jig, not in the ROM (stated as not testable).
5. **$C000 between edge 1 and edge 2** changes the first interval; after edge 2 it does not (D11).
6. **Filter not full at $C001** (A12 recently high): first edge counts, expiry at L+1 (D12).
7. $E000/$E001 behaviour with A12: sticky, expiry while disabled lost, E001 does not release (F-029, F-031).
8. Mode switch A12 -> CPU restarts cleanly (F-026).

### Group 6: real rendering (the visual tests)

1. Raster split: background at $0000, sprites at $1000, `$C000` = 15, enabled: the screen changes colour at a stable scanline and
   the colour bands are straight. Visual proof for people, and a numeric scanline for automation (the scanline of the
   change is read by an in-frame sprite-0 hit or counter, then compared with the prediction from group 5).
2. Several consecutive splits (re-arm with $C001 in the handler); 8x16 sprites; sprite pattern table swapped; the same on
   inversion bit C. This is the type of result an emulator author would use.
3. Cycle-mode split: same with CPU-cycle IRQ, steady across frames.

## 5.1 Measurement method (CPU timing)

- No cycle counter exists. A test starts the IRQ source, runs a cycle-exact delay of D cycles, then opens a short window
  (`CLI`, two or three `NOP`, `SEI`) and records whether the interrupt was taken. The smallest D that is taken is the
  threshold D*, found by a binary search over D.
- D* contains a fixed offset (instruction polling, 7-cycle interrupt entry) that is the same for every measurement, so
  differences of thresholds are exact, and an absolute 4(L+1)+2 claim is checked as "difference to a calibration".
  The calibration is the first real-hardware run. The start-up offset needs an extra step: the same threshold method on
  the interval between two expiries (acknowledge at a fixed delay) isolates the 2-cycle start-up.
- Cycle accuracy depends on the CPU/PPU alignment, which differs at each power-up. The threshold is therefore taken as
  unchanged only when the same value comes out on repeated runs; the harness runs each threshold search 3 times and
  reports "unstable" if they differ.
- A12 tests are counts of pulses, not times, and need no alignment.

## 6. Discovery tests (record, do not assert)

| Item | Why |
|---|---|
| Aliasing over A1-A12 (D15) | the jig cannot wire A1-A12 |
| RMW back-to-back writes | open item in the functional description (settled later: F-063) |
| A12-mode periods L >= 5 | the jig only measured the first expiry for L = 8 |
| Reset (not power-up) leaves mapper state unchanged | cannot be done on the jig; a NES run decides it |
| Raster-split scanline for a given latch | gives real PPU-timed behaviour the jig cannot reach |

After the first hardware run, each discovery result becomes an assertion in the next version and a finding in
`docs/findings.md` with its own evidence line.

## 7. Jig experiments to run first

| ID | Experiment | Why |
|---|---|---|
| J1 | (not needed) mode bits changed by $8000 alone | already covered by run 35 / F-040; D7 is confirmed |
| J2 | A12 mode, filter not full at $C001, L = 0 and 1 | D12/D8 at the lowest latches. **Done: run 57, F-055** (L+1 not full, L+2 full) |
| J3 | A12 mode, periods for L = 5..16 | removes the "untested" gap before the discovery test. **Done: run 58, F-056** (period L+1 for all L = 5..16), so Group 5 test 2 can assert L = 5..16 and 5.2's discovery part is not needed |
| J4 | CPU mode, $C001 written while a CPU-mode expiry is 1-3 cycles away, switch to A12 | exercises D14 directly. **Done: run 59, F-057** (a switch up to the cycle before the expiry cancels it; the A12 counter then starts clean, first expiry at pulse L+2) |

These need the Mega connected with SW1C ON and are run through the existing scripts and `tools/rambo_run.py`.

## 8. Decisions needed

1. ~~Mesen2 CE source~~ Resolved: `nesdev-org/MesenCE`, read (section 3.1).
2. ~~Flash size~~ Resolved: 512 KiB parts, 256 KiB addressable each (section 4.1). Still open: how the chips are programmed
   (external programmer, or in-system through SW1/SW2 and the cart's write-enable lines).
3. ~~Toolchain~~ Resolved: ca65/cc65. To check on this machine before building: `ca65`, `ld65` installed; which emulators
   to run routinely (MesenCE, Mesen2, Nestopia).
4. **Hardware automation:** controller-port tap, explained to the user; decision pending (optional, can be added later).
5. **Order of work:** Group 1 and 2 ROMs, then the cycle-timing library and Groups 4 and 5.

## 9. Revision history

| Version | Date | Notes |
|---|---|---|
| 0.1 | 2026-10-31 | First design from findings F-001 to F-054 and a source reading of Mesen2 `Rambo1.h` and Nestopia `NstBoardTengenRambo1.cpp` |
| 0.2 | 2026-10-31 | Groups 1 and 2 built (`rom/`), section 10 added |
| 0.3 | 2026-11-02 | Status line: all six groups built and passing on the chip (62 tests); G4 test 13 (F-087) recorded; section 10 and 17 notes updated |

## 10. Build status: Groups 1 and 2

Built in `rom/` (see `rom/README.md`): `g1_power_on.nes` (5 tests at the time; 6 since 2026-11-15, see the end of section 11) and `g2_banking.nes` (14 tests), 256 KiB PRG + 256 KiB CHR, ca65/ld65.
The report mechanism is the one in section 4.3 without the controller-port tap (skipped by decision).

| Check | Result |
|---|---|
| Hardware-model harness (`rom/tools/hwsim.py`, a 6502 harness with the chip as measured) | all 19 tests pass. This validates the ROM logic against our findings; it is not a test on real hardware |
| Fault injection in the harness (`noirq`, `zeroprg`, `hdrmirror`, `noinv`, `r0raw`, `defer`) | each fault fails exactly the intended tests and no others |
| MesenCE binary from `~/Downloads/Mesen` (MesenCE 2.2.1 zip; the binary's build date is not known and may predate the master source read in 3.1), headless | G1: tests 1, 2, 3, 5 fail (power-on /IRQ, PRG bank, CHR bank, latch); the mirroring test passes. G2: tests 7 (CHR inversion), 9 (odd R0), 11 (C bit by `$8000` alone, step 6) fail. All match the predictions in 3.1, including D16 |
| Upstream Mesen2 2.1.1, Nestopia, FCEUX | not run: no headless runner worked (Mesen 2.1.1 hung in `--testRunner`; the others need a display). The predictions for them stay predictions |
| Real hardware | not run at the time of writing; see section 11 (G1 and G2 pass on the console) |

Not covered by Groups 1 and 2 (design groups 3 to 6): bus conflicts, read-modify-write, aliasing, the IRQ counters and the raster tests.
Known limits of these two ROMs: the timing check in G1 test 5 accepts a 72 to 86 pass window of a 13-cycle loop (about 936 to 1118 cycles) because
there is no absolute cycle calibration yet; G1 cannot tell a power-up from a reset.

## 11. Hardware results

- 2026-11-01, G1 (`g1_power_on`) on a real NES (front loader), U2/U3 programmed with an XGecu T48 (`minipro -p SST39SF040`, read-back verified): cold power-on shows **ALL TESTS PASSED** (5 of 5). Photo: `PXL_20261101_060446215.jpg`. This agrees with the chip model and disagrees with MesenCE (fails tests 1, 2, 3, 5).
- Console reset then G1 again (`PXL_20261101_060411948.jpg`): only test 1 fails (`CODE 02 GOT 00 EXP 01 AT 00`: /IRQ not asserted). Tests 2-5 still pass because G1 never changes banks or mirroring. Consistent with the first run's `$E000` having disabled the IRQ and reset not restoring it, i.e. no chip reset input. Only the IRQ-enable state is shown to persist; bank persistence is not tested by this.
- Display bug found from the photo: text lines over 32 columns were not wrapped and the first rows are lost to TV overscan. Fixed in `common/lib.s` (wrap at 32, text starts on row 3). The G1 ROM on the cart predates the fix; reflash to get the clean layout.
- 2026-11-01, G2 (`g2_banking`) on the same cart, after a display fix (all CHR windows set to bank 0 and vertical mirroring before drawing the report): **ALL TESTS PASSED, 14 of 14** (`PXL_20261101_065506451.jpg`). MesenCE fails tests 7, 9 and 11, so this confirms D16 and the odd R0/R1 and mode-bit differences on real hardware: the chip inverts CHR with the C bit, and R0/R1 odd values behave as the chip model says.
- An earlier G2 build showed a corrupted screen (`PXL_20261101_062023027.MP.jpg`, `PXL_20261101_062109411.MP.jpg`) including a `FAIL CODE 02 GOT 20 EXP ..` line. The cause is **not isolated**: the build changed two things at once (CHR windows to bank 0, `$A000` to vertical) and U2 was reprogrammed. Open: a flaky contact, a state-dependent fetch problem during rendering, or a real failure that does not repeat. Check by repeating cold starts.
- 2026-11-01 repeatability: G2 gave 14/14 on five cold power cycles and on several console resets (all green). The earlier corrupted run did not recur, so it is attributed (unproven) to the pre-fix display state or a contact problem.
- SW2 (user, 2026-11-01): slide away from the edge connector = position A, silkscreen "RAMBO*" (flash /OE = RAMBO PRG /CE); other position silkscreen "U4" (flash /OE = RW_INV from U4). The position used for the G1/G2 runs is not yet recorded. Bus-related tests (G3) are meaningful only in "RAMBO*", where a wrong /CE would make the flash drive the bus on writes.
- G1 and G2 runs were in SW2 position A ("RAMBO*"), so the flash /OE followed the RAMBO PRG /CE output: reads of $8000-$FFFF returned correct data through it (confirms /CE low on those reads).

## 12. Build status: Group 3 (`rom/g3_bus.s`)

Seven tests, run with SW2 in "RAMBO*": no bus conflict (AND and OR cases, writes with the ROM byte differing); read-modify-write
on `$8001` (INC, DEC, ASL, LSR), `$8000` and `$A000` (the final write wins; the byte read is the ROM byte, so expected values are
computed from the identity block); aliases at `$8000|(1<<k)` and `$A000|(1<<k)` for k = 1..12; writes below `$8000` do not reach the
IRQ registers (only A14 = 1 addresses can be tried, so they alias `$C000`/`$E000`); reads of `$8000-$E001` change neither banks nor
index; reads of `$E001`, `$E000` do not enable or acknowledge the IRQ; open-bus values at `$4020`, `$5000`, `$6000` (discovery, printed
as an INFO line, never a failure).
- Hardware model: 7 of 7 pass. Fault injection in `hwsim.py` (`conflict`, `rddec`, `lowdec`, `rmwfirst`) fails the intended tests.
- MesenCE: 7 of 7 pass. G3 is a check on the chip, not an emulator discriminator.
- Framework changes: `disc` flag and INFO line in `common/lib.s`; helpers moved to `common/banking.s` (shared by G2 and G3).
- Not yet run on real hardware.
- 2026-11-01, G3 (`g3_bus`) on real hardware, SW2 = "RAMBO*": **ALL TESTS PASSED, 7 of 7** (`PXL_20261101_071233730.jpg`). Open-bus discovery: `$4020`, `$5000`, `$6000` all read `$FF` (`INFO FF FF FF`), so the cart's 1 kohm data-line pull-ups (R8) win over the classic open-bus value (the address high byte). Cosmetic: the font has no `*` glyph, so the title shows "RAMBO ." instead of "RAMBO*".

**Design rule (user, 2026-11-01):** a test ROM must not refer to or depend on features of the development cart (SW2, flash write enables, pull-up resistors). It has to run on an original RAMBO-1 board and in an emulator. G3's on-screen note was changed from "SW2 TO RAMBO*" to "ANY START. PRG OE = RAMBO CE." (the font also has no `*`). Cart-specific setup lives in `rom/README.md`. The open-bus values in G3 test 7 are cart-dependent and are only recorded, never asserted.

## 13. Build status: Group 4 (`rom/g4_cpu_irq.s`) and the delay primitive

**Method change from section 5.1.** A delay-and-poll threshold sweep cannot reach L = 0 to 8 (the expiry, 6 to 38 cycles after `$C001`, comes before any delay routine can finish). G4 uses **interrupt-PC capture**: a sled of NOPs follows the `$C001` write with interrupts enabled; the handler reads the interrupted PC from the stack, so the expiry time is known to 2 cycles, and a second trial whose `$E001` store is one cycle longer gives 1-cycle resolution (`tau = a + 2*kA - 2 + par`). Only differences of taus are asserted. The 32-cycle delay block (`common/cycles.s`, `delay_q`, 32q + 11 cycles) is used only to reach L = 40 and 255.

Tests: release/disable; first-expiry slope (L = 0 1 2 3 4 8 16 40 255; Mesen2's L <= 1 special case, D13, fails here); repeatable; repeat period (second interrupt); expiry while disabled is lost; `$E000` + `$E001` leave the counter alone; `$C001` restarts the counter and keeps /IRQ; latch taken within 5 cycles of `$C001`; `$C001` bit 0 = 0 cancels a pending expiry; absolute first expiry (discovery INFO).

- Hardware model: 10 of 10 pass; injected faults (`l1`, `lost`, `ackrestart`, `c001keep`, `c001rel`, `noswitch`, `latch8`, `period3`) each fail the intended tests. The simulator was made cycle-aware for this (mapper writes land on the last cycle of the instruction).
- MesenCE 2.2.1: fails the slope test at L = 0 to 1 (`GOT 00 EXP 04`: it gives tau(0) = tau(1), the special case); the dependent tests are skipped. Measured taus there: L = 0 1 2 3 4 8 16 = 9 9 17 21 25 41 73. In a probe, MesenCE also leaves /IRQ asserted at the start of the next trial (L = 40).
- `delay_q` measured in MesenCE (`tools/delay_check.sh`, probe ROM `rom/delay_probe.s`): exactly 32q + 11 cycles for q = 1, 2, 3, 7, 30, 34.
- **Real hardware (2026-11-01): 10 of 10 pass** (PXL_20261101_173407801.jpg). INFO `07 17 03`: tau(L) = 4L + 7, so the slope is exactly 4 including L 0 to 1 (recorded as F-058). The simulator's absolute offset is 3 cycles lower (its tau(0) is 4).

## 14. Build status: Group 5 (`rom/g5_a12_irq.s`)

A12 is driven with PPUADDR pairs (`$10,$00` high, `$00,$00` low) with rendering off. After every pulse the ROM opens a CLI/NOP/NOP/SEI window and reads the interrupt count, so the unit is a whole pulse; only the filter sweep needs cycle spacing (a jump into a NOP sled gives gaps of 13, 15, 16, ... 24 cycles from fall to next rise). Expiry model the tests rely on: IRQ after L+1 counted pulses, the first pulse after `$C001` swallowed when the filter was full (F-021, F-037, F-052, F-055, F-056).

Tests: 1 first expiry at pulse L+2 for L = 2..8, 16 (F-021); 2 the same for L = 0, 1 (D8, kept separate so the other tests still run in emulators with the special case); 3 repeat period L+1 for L = 1..8, 16 (F-037, F-056); 4 filter needs about 16 falls (gap 13, 15 must not count; 18..24 must; 16 and 17 are not asserted, alignment moves the threshold by a cycle); 5 filter threshold (INFO: smallest counted gap, then the result bits); 6 `$C000` before the first counted pulse is used, after it is not (F-038); 7 filter not full at `$C001` gives L+1 (F-052, F-055); 8 `$E000`/`$E001` in A12 mode: `$E001` does not release, `$E000` does, an expiry while disabled is lost (F-029..F-031); 9 A12 to CPU mode restarts cleanly (F-026); 10 CPU to A12 mode gives pulse 6, nothing carried over (F-026, F-057, D14).

- Hardware model: 10 of 10 pass. The simulator now models A12 from PPUADDR writes, the 16-cycle filter and the counter. Injected faults `fastfilter`, `a12l1`, `noswallow`, `alwaysswallow`, `oddlatch`, `latchearly`, `swextra`, `e1rel`, `lost` each fail the intended test.
- MesenCE 2.2.1: passes 1 and 9 and fails 2, 3, 4, 6, 7, 8 and 10, all as predicted from the source: L <= 1 special case (2, 3, 8), filter about 10 cycles (4: gap 13 counts), latch timing (6), no non-full rule (7), extra clock on the CPU to A12 switch (10: pulse 5).
- **Real hardware (2026-11-01): 10 of 10 pass** (PXL_20261101_180621473.jpg), INFO `10 FC 07`: smallest counted gap 16 cycles, 13 and 15 not counted (F-059). Flash image: `rom/build/<name>_prg.bin` from `tools/mkimage.sh` (U2; U3 unchanged).

## 15. Build status: Group 6 (`rom/g6_raster.s`)

Real rendering with the A12 scanline counter. Rendering and NMI are on during the tests (the NMI only counts frames); every test starts from a clean state (`gfx_setup`: palette, a column of 'L' tiles at x = 200, sprite 0, other sprites off screen) and ends with rendering off (`gfx_off`), so the result screen is drawn as in the other groups. Each frame has 241 counted A12 pulses (240 lines plus the pre-render line) when the background is at $0000 and the sprites at $1000: one rise per line at dot 260, the shorter toggles inside the sprite fetches being removed by the 16-fall filter.

Method for the line of the interrupt: sprite 0 is placed so that its hit lands on line H0 (late on the line, dot 202). The handler reads `$2002` at once: the hit flag is seen only if the interrupt came on a line at or after H0. The smallest latch L that sees the flag therefore marks the IRQ line = H0, with no cycle counting. The pulse model (first pulse after `$C001` swallowed, expiry at pulse L+2) predicts L = H0, offset 0.

Tests: 1 demo (never fails; four colour bands from PPUMASK emphasis changed in the IRQ, rearmed every frame; the bands must be straight); 2 sprite 0 hit reference (no mapper); 3 the interrupt line follows the latch (same offset for H0 = 40, 96, 152); 4 the offset itself (INFO: offset, L for H0 = 40 and 152); 5 background at $1000, sprites at $0000 (A12 rises at dot 324): same offset; 6 8x16 sprites: same offset; 7 CHR inversion bit set: same offset; 8 both tables at $0000: no A12 rise, no interrupt in 8 frames; 9 repeated splits: L = 15, 7, 127 give 120, 240, 15 interrupts in 8 frames (F-037, F-056); 10 CPU-cycle mode, L = 255: 232 interrupts in 8 frames; 11 both tables at $1000 (INFO: interrupts in 8 frames, L = 0).

- Hardware model: 11 of 11 pass. The simulator gained a PPU timing model (NMI, vblank flag, sprite-0 hit, OAM, A12 per line by pattern-table configuration). Fault `noswallow` fails test 9 and changes the offset INFO.
- MesenCE 2.2.1 (a real PPU model): passes 10 of 11. Test 5 fails (`GOT 61 EXP 60`): with the background at $1000 MesenCE delivers the interrupt one line earlier than with the sprites at $1000. Offset 0 for the normal configuration, exact repeat counts 120/240/15 and 232 in CPU mode all agree with the chip model. Test 11 INFO: MesenCE counts 8, the model 7.
- Not run on real hardware yet. Open points the hardware run will settle: the offset in test 4, whether test 5 holds (assumes the BG-prefetch rise at dot 324 and a handler that reads `$2002` after about 35 dots), and the INFO of test 11. Flash image: `tools/mkimage.sh g6_raster`.

**G6 on real hardware (2026-11-01):** 10 of 11 passed with the first build; test 5 (background at $1000) failed with smallest latch 97 instead of 96, as MesenCE does. My model was wrong, not the chip: A12 stays high through vblank in that configuration, so the first pulse after `$C001` is not swallowed and the interrupt comes one line earlier (F-060). Test 5 now expects L-1 (name "BG $1000: LINE L-1") and passes in the model (corrected) and in MesenCE. Test 4 INFO `00 28 98` (offset 0), test 11 INFO `01`. The corrected image passes 11 of 11 on the cart (PXL_20261101_184033171.jpg), and the demo video shows straight, stable bands (the frames before the demo are the monitor's no-signal blue). **Groups 1 to 6 are all confirmed on real hardware.**

## 16. The timing probe (`rom/timing_probe.s`): a tool, not a test group

Added after G6 for the logic-analyser work (`docs/logic_analyzer_guide.md` section 10). It has no pass/fail result and depends on no development-cart feature. Each phase repeats one bus pattern so a capture holds thousands of examples; the phase is chosen by the
controller buttons held at reset. Phases: 1 mirroring writes, 2 control writes, 3 CPU-mode IRQ acknowledge loop, 4 PRG bank outputs, 5 CHR outputs, 6 bank data writes, 7 and 8 an `$E001` / `$E000` placed 18 to 26 cycles after `$C001` against a
CPU-mode expiry, 9 and 10 the same against an A12-mode clock, 11 and 12 a sweep of the gaps between `$E000`, `$C001` and `$E001` with no A12 pulses, 13 to 17 variants of the phase 10 loop kept as regression checks for the probe bug below,
18 and 19 a free-running A12 counter with latch 0 and 1. Findings F-064 to F-076.

The simulator check (`rom/tools/probe_check.py`, run by `run_checks.sh`, a few minutes) compares each phase's bus pattern with what the analysis expects, checks cycle counts, and verifies the data of every `$C001` write.
The capture analysers are `tools/la_p*_analysis.py` and `la_d0_analysis.py`; the A12-mode ones (`la_p9_analysis.py`, `la_p18_analysis.py`) replay the captured bus through `reference/rambo1.py`.

**Two probe-writing lessons, both from this work.** (1) A taken branch costs an extra cycle when it crosses a 256-byte page, so a `dex`/`bne` delay loop that straddles a boundary after an edit runs 30 or more cycles long; the exact-timing phases use straight-line padding
(`PAD`, `PADG`) and close their loops with `jmp`. (2) A write whose data matters must take it from a register nothing else touches: the padding macros once loaded a stray RAM byte into A with `lda $00`, so `$C001` was written with a random mode bit, which looked like a
chip anomaly (F-073, withdrawn) until the D0 capture showed the data. The padding now uses `bit $00`.

## 17. Tests added after the first hardware runs (G4 tests 11 and 12, G5 tests 11 and 12) and the design of the F-074 test

Why: F-071, F-072 and F-075 are rules an emulator can get wrong, found with the timing probe. Each now has a pass/fail test, built on the helpers of the ROM it belongs to.

| Test | Finding | What it does | Expected on the chip | MesenCE 2.2.1 |
|---|---|---|---|---|
| G4 11 `E001 IN EXPIRY CYCLE` | F-071 | CPU mode, L = 4. `$E001` written in cycle 22 after `$C001` (the expiry's own cycle), then in cycle 23, each followed by a 100-NOP sled with interrupts enabled; the NOP at which the interrupt is taken gives its time | cycle 22: interrupt at once (NOP index below 4); cycle 23: the expiry is lost, the next one comes 20 cycles later (index 7 to 13) | fails: interrupt at once in both |
| G4 12 `E000 IN EXPIRY CYCLE` | F-072 | the interrupt enabled early; `$E000` written in cycle 22; a control stores to RAM in the same cycle | no interrupt; the control interrupts at once | passes |
| G4 13 `A12 TO CPU, FILTER LOW` | F-087 | latch 2; A12 mode; A12 raised and lowered through PPUADDR; `$C001` := 1 about 4 cycles after the fall (arm A) or after 44 more cycles (arm B); interrupt-PC capture in a NOP sled | the interrupt of arm B is taken exactly 2 NOPs after that of arm A (expiries at 10 and 14 cycles) | built; passes on the hardware and reference models and on the console (2026-11-02), fails on MesenCE |
| G5 11 `LATCH 0: ONE EXPIRY` | F-075 | latch 0, twelve `$2006` pulses, acknowledge and enable after each interrupt taken; counts the interrupts | 1 | fails: 12 |
| G5 12 `LATCH 1: EVERY 2ND PULSE` | F-059 | the same with latch 1 (control) | 5 | fails: 6 |

Built with the same machinery as the existing tests (`RACE` trials in G4 next to `MEAS`; `countirq` in G5 next to `firstirq`). The simulator `hw` model got the two rules (a write in the expiry's own cycle precedes a CPU-mode expiry; the automatic reload at zero does not
expire), with faults `e1late` and `l0repeat` that make G4 test 11 and G5 test 11 fail (checked). Expectations come from the logic-analyser runs; **all four pass on the console (F-077, 2026-11-01).**
G4 test 12 cannot tell an `$E000` that prevents the expiry from one that releases /IRQ within the same cycle (neither can the CPU); it guards against an emulator that ignores an `$E000` in that cycle.

**F-074 (the A12-mode enable flag is tested at the fall at which /IRQ falls, one fall after the clocking fall): analysed, not buildable as a reliable pass/fail ROM with CPU-side timing.**
A test has to place a write in a given cycle against the A12 clocking fall, to one cycle. Two things stop that:
(1) Two stores are at least 4 cycles apart on the 6502 (a read-modify-write puts two writes in consecutive cycles, but only to the same address), and the clocking fall is 1 to 3 cycles after the `$2006` write that makes the A12 rise (the delay depends on the CPU/PPU alignment, which changes at every power-up).
So the cycles that matter (the clocking fall c and the assertion fall c + 1) lie in the 3-cycle gap that no store sequence reaches; stores at 4 or more cycles after the rise are after the assertion, stores 4 or more before are before the clocking.
(2) The only way across is to let a loop slide against the PPU's scanlines (period 113 or 114 cycles against 113.667: 2/3 or 1/3 cycle per iteration, as the timing probe does) and compare two flip points: the iteration at which a `$C001` stops swallowing the pulse (threshold c) and the one at which an `$E000` stops preventing the expiry (threshold c + 1;
the old model: c); the rule shows as 3 iterations of difference at 1/3 cycle per iteration, and as 0 for the old model. That comparison needs both thresholds in the same run to sub-cycle accuracy: across separate frames the NMI start jitters by several cycles (about 9 iterations, more than the 3 being measured), and inside one loop a `$C001` arms a swallow of the next pulse
(so the two measurements disturb each other), because a `$C001` with a full filter sets it to 17. No variant avoiding both problems was found.
What stays: F-074 is verified by the replay of two logic-analyser runs (0 mismatches in 371,265 cycles each, F-074), is in the reference model and in `reference/test_rambo1.py` (`A12EnableTiming`), and affects only a write in a one-cycle window. A direct test needed the RP2350 adapter (an A12 edge and a mapper write placed independently, at nanosecond steps); it was done there (experiment E3, F-081 and F-090), not as a ROM.

**G4 test 13** (`A12 TO CPU, FILTER LOW`, F-087) was added later; it passes on the console (2026-11-02, 13 of 13 in G4). With it the suite is 62 tests: G1 5, G2 14, G3 7, G4 13, G5 12, G6 11.

## 13. G1 test 6 (2026-11-15)
G1 gained a sixth test, `$8001 FIRST WRITES RF` (`rom/g1_power_on.s`, last in the table): after a power cycle the control register is index F with P = 1 (F-096), so a `$8001` write before any `$8000` write lands in RF. Why: the model had assumed index 0, P = 0, and no test wrote `$8001` first, so the
assumption survived the whole project until the die netlist predicted otherwise (docs/inferred_rules.md, `docs/findings.md` F-096). Checked: the hardware model and the reference model (both power up at $EF now) pass G1; a chip that powers up at $20 fails it (`status $02`). Real hardware: measured 9 of 9 on the RP2350 adapter; the ROM itself has **not yet been run on the console** (reflash U2/U3 with `rom/tools/mkimage.sh`, then power-cycle).
MesenCE is expected to fail it (its power-on `$8000` is 0); not run.

### 13.1 To do later (recorded 2026-11-15, do not lose)
1. ~~Run G1 test 6 on a console~~ **Done 2026-11-29**: G1 REV 2 on the console after a cold power-on, all 6 tests pass (`docs/images/PXL_20261129_014714111.jpg`); G4 REV 2 all 15 tests pass, including 14 (`LATCH 0: ONE EXPIRY`, F-093) and 15 (`LATCH READ AT EXPIRY+3`, F-091), INFO of test 0A `07 17 03` (`docs/images/PXL_20261129_015105449.jpg`).
2. **Power-on free-running counter test (F-088)**: with `$E000` and `$E001` written early and no `$C001`, the first interrupt arrives after about 1000 cycles (1014 to 1019 M2 falls depending on the power history, F-098), so the check needs a window of about +-8 cycles, and the offset from power-on to the first instruction is not calibrated. Needs a power cycle first, like all of G1. Lower priority.

### 13.2 G4 tests 14 and 15, and the netlist replay (2026-11-15)
- **G4 14 `LATCH 0: ONE EXPIRY`** (F-093): L = 0 gives one interrupt per `$C001` in CPU mode; a handler that acknowledges, re-enables and counts (capped at 8, so a repeating chip cannot starve the main loop) sees exactly 1; control L = 8 sees at least 5.
- **G4 15 `LATCH READ AT EXPIRY+3`** (F-091, F-092): L = 9, the first expiry lost; `$C000` := 1 written in cycle 44, 45 (new latch, interrupt within the first NOPs) or 46, 47 (old latch, about 15 NOPs in). Same interrupt-PC capture and cycle-exact write placement as tests 10 and 11 (`STA abs` writes in cycle 4 + 2M, `STA abs,Y` in 5 + 2M).
- **Discrimination:** both pass on the hardware model (`rom/tools/hwsim.py`, updated for F-091 and F-093) and on the reference model; test 14 fails on `--model hw,l0repeat`, test 15 on `--model hw,latchatexp`. Not run on a console.
- **Netlist replay (`tools/netlist/rom_replay.py`, wired into `rom/tools/run_checks.sh`):** `hwsim.py --model ref --record FILE` writes every register write and A12 change the ROM causes; the replay turns that into one bus cycle per CPU cycle, runs it through the Verilog netlist and compares /IRQ, PRG, CHR, CIRAM and /CE with the reference model on every cycle. G1 to G5 (about 640,000 cycles, 1,100 writes): **0 mismatches**. G6, the raster demo, replayed in full (11,232,133 cycles, 4,297 writes, 165,366 A12 changes): **0 mismatches** (`run_checks.sh` replays only its first 1.5 million cycles to stay quick). This tests the netlist on exactly the traffic of ROMs that pass on a console.
- **Revision line (2026-11-15):** every ROM prints `REV n` (REV 2 with the date 2026-11-15 for G1 and G4, REV 1 for the others) under its title, so photos of result screens identify the build; the history is at the end of `rom/README.txt`. All six images changed (the shared runner prints the line); new MD5 sums are in the top-level README. G4 needed its new measuring code trimmed (the fixed bank overflowed by 24 bytes: the 100-NOP sleds of the new trials are 40 NOPs, a 200-NOP wait became a loop).

