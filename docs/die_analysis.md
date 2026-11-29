# RAMBO-1 die analysis (from the furrtek_mz die photo)

Status: first pass, 2026-11-08, **superseded in part on 2026-11-15**: the collaborators have since traced the logic and posted five
schematic pages (`die_schematics/RAMBO-1_schematics.pdf`). Their cross-check against our model is in `docs/die_schematics.md`; where this file
says logic could not be recovered, that statement describes my optical pass only. This file is optical analysis of one metal-only photo. Nothing here is a netlist, and nothing here
changes `functional_description.md` or `findings.md`. Working notes and scratch images are in `die_images/work/`
(`cell_library_notes.md` is the running log).

## Source image

- `die_images/tengen_rambo-1_furrtek_mz.jpg`: 14000 x 14195 px, one stitched image (Photoshop panorama), by the furrtek collaborator.
  Viewer: GroupXIV page on siliconpr0n (interactive tile map). The 2850 downloaded tiles (`die_images/l1-tiles/`, 250 px each)
  are the same data at the same resolution, not an improvement.
- **Layers:** top metal only. Poly and diffusion are visible only as faint shadows. No other layers exist, and none are expected.
- Markings: `X1347171`, `146X148`, and a logo that I could not read.
- Contamination on the right edge and bottom right and some pads with bond-ball remnants. None of it touches the core logic.
- `die_images/` is untracked and contains two cookie files from the viewer download. Do not commit them.

## Scale (provisional)

- The viewer's measuring tool is uncalibrated: it reports the die as 14.012 "um" wide, i.e. 1 nm per pixel (pixels / 1000).
  Its readings, including the five-square mark (0.848 for 851 px), are not real distances.
- Working assumption: `146X148` is the die size in mils (about 3.7 x 3.76 mm), giving about 0.265 um/px. Under that assumption the gate
  pitch is about 6.8 um, pad width about 145 um and pad pitch about 240 um. These are plausible for a ~1990 gate array but unconfirmed.
  A known die dimension would settle it.

## What is established

| Item | Result | Confidence |
|---|---|---|
| Pad count | 46 pads: 11 top, 13 left, 11 bottom, 11 right = 40 pins + 6 NC | High (counted; an earlier count of 47 was my error) |
| Pad-to-pin map | Collaborator's order matches `docs/hardware.md` for all 40 signals (`die_images/work/pad_pin_map.csv`, `pad_pin_map.png`) | Consistent, not independently proven |
| Supply pads | Pin 40 (+5 V) and pin 20 (GND) are the only pads with wide metal bars either side, both at x = 6450 px, symmetric top and bottom | High |
| NC pads | 6 unbonded pads, same I/O cell structure as signal pads (spare or test) | Medium |
| Standard-cell style | Core is a gate array: rows of identical transistor sites at 25.5 px pitch, personalized by metal | High |
| Core rows | 12 rows, pitch 508-644 px, bright horizontal bars about 109-125 px apart in each row | Medium |
| ROM-like array (lower left) | About 100-106 columns (25.6 px) x 39-41 rows (word-line pitch ~29 px, mirrored pairs), 3 blocks, 12 output cells: 3900-4300 sites, consistent with 4096 bits (512 x 8, the Rabbit CIC clone size) within ~5% | Medium; programming layer not visible |
| RAM-like array (lower middle) | 16 columns (102.4 px) in 4 groups of 4, 4 IO blocks, about 12-13 rows: ~190-210 sites | Low; a 32 x 4 (128 b) RAM is not confirmed |
| CIC identification | The two arrays are the CIC: the schematics show a CIC CPU with an 8-bit program counter, 12-bit instruction word and 4-bit RAM (`die_schematics.md`). The ROM is then at most 256 x 12 = 3072 bits, so the 4096-bit match above is doubtful | **[S]**: from the schematics, not measured by us |

## What could not be determined

- **Input vs output pads.** All signal pads share the same comb structure; only supply pads differ. The collaborator marks D0-D7 as
  bidirectional, while this project treats them as inputs (`docs/hardware.md`). The image says nothing either way. *Update 2026-11-15:* the
  schematics give D0-D7 output drivers (test outputs, enabled from pin 19); hypothesis H-1 and experiment 60 in `die_schematics.md`.
- **P-top / N-bottom.** The claim (+5 V on top, GND on the bottom, so P devices on top) is not tested. My measured band heights
  (upper 22-24 px, lower 22-25 px) show no difference, and the bright bands may be M1 rails, not diffusion.
- **Rail-to-supply trace.** Pad 40 connects through a stippled column to the top core bus, and pad 20 to two vertical strips at the
  bottom, but which row rail is VDD and which is GND was not determined (same-layer regions are separated only by hairlines and stacked
  layers hide the connections).
- **Cell decode.** No cell was decoded. A 5x zoom of a single gate site is already blurred; metal-only images hide the connections that
  define the gate. No logic function was recovered from this image.
- **Register and counter blocks.** A self-similarity search along the logic rows found nothing above the 25.5 px gate grid. The logic
  looks auto-placed and routed, so the registers are not obvious bit slices.
- **/IRQ trace.** I located the pad (pin 30, right edge, y = 7760) and its I/O cell. The two long bars into that cell turned out to be
  the row's supply rails, not the signal. The signal wire was not found.

## Where this leaves a reconstruction

*Update 2026-11-15: the collaborators produced the logic schematic anyway (poly and diffusion were not needed for a metal-only trace of a gate array, or
they worked from other data; ask how). The text below is my earlier assessment from the photo alone.* A logic schematic and VHDL from this image alone seemed unrealistic. The task needs the poly and diffusion layers (not available), or
a lot of manual annotation in Degate with cross-checking against our 90 findings and the G1-G6 test ROMs. The most useful next steps, in order:

1. Ask the collaborator what the P/N observation was based on, and whether it applies to this die.
2. Annotate a bounded region in Degate (for example the pad-adjacent output logic) and check each decoded gate against the findings.
3. If any other imaging is ever possible, poly and diffusion layers would make cell decoding tractable.

## Files (`die_images/work/`)

- `cell_library_notes.md`: running log of every measurement above.
- `pad_pin_map.csv`, `pad_pin_map.png`: pad positions and pin assignments.
- `row1_raw.png`, `row1_annotated.png`: one sample row of cells with gate-grid overlay.
- `sheet_input.png`, `sheet_output.png`, `sheet_bidir.png`, `sheet_supply.png`, `sheet_NC.png`: pad contact sheets.
