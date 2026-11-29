# Verilog model of the die netlist

`rambo1_die.v` is GENERATED (`python3 -I tools/netlist/gen_verilog.py`) from `docs/netlist/rambo1_netlist.json`, which is extracted from the collaborators' schematic
(`die_schematics/RAMBO-1_schematics.pdf`, rev A). `rambo1_cells.v` is the cell library: the drawing names the cells but never defines them, so each behaviour is an
**assumption**, selectable with a `-D` macro. `tb_rambo1.v` replays bus cycles. Provenance of everything here: **[S]** (schematic), with the cell choices **[S][U]**; see `docs/die_schematics.md` section 11.

    python3 -I tools/netlist/gen_verilog.py
    python3 -I tools/netlist/simcompare.py --phase all      # netlist vs reference/rambo1.py, needs iverilog
    python3 -I tools/netlist/variants.py                    # every combination of the cell assumptions

Cell assumptions that the comparison with the measured model selected (defaults of `simcompare.py`): `LATCH_ACTIVE_LOW`, `CNT_LD_ACTIVE_HIGH`, `CNT_NEGEDGE`
(asynchronous-reset `DFFR`, synchronous counter load, CLR active high). Unit delays (0.1 ns gate, 0.2 ns flip-flop) stand in for unknown real delays.
Not modelled: power-on state (flip-flops start at 0), the CIC (its ROM and RAM are not in the schematic; their pins are tied to 0), pad levels.

Power-on experiments: every sequential cell has an `INIT` parameter (default 0); `tools/netlist/poweron.py` sets chosen cells through a `defparam` include (`-DINITFILE`) and `+dinit=HH` sets the idle data bus
(the data bus value at the supply rise decides the register power-on state in this netlist: `docs/die_schematics.md` section 12). M2 idles high in the testbench.
`-DNOCAPTURE` makes the cells ignore clock edges before 1 ns, so `INIT` is the real start state (otherwise the strobes' x -> 1 edge at t = 0 clocks the flip-flops, which then capture the idle data bus: an artefact, F-095). `tools/netlist/poweron.py` uses it (`rule_state`, `NOCAP`); `poweron_map.py` writes the observability map. The testbench prints the CIC test byte (`D_OE`, active low, and `D_OUT`) in the last two output fields.

