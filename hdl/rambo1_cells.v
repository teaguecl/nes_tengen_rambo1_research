// Cell library for the RAMBO-1 die netlist (docs/netlist/rambo1_netlist.json, generated from die_schematics/RAMBO-1_schematics.pdf).
// PROVENANCE: the drawing names the cells but does not define them. Every behaviour below is an ASSUMPTION ([S][U]) chosen to be the
// usual meaning of the symbol; each one that matters is a `define so a different reading can be tried against our measurements.
// Plain gates (AND/NAND/NOR/OR/XOR/XNOR/BUF/INV) have no ambiguity.
//
//   LATCH_ACTIVE_LOW   defined: latches are transparent while LE = 0 (default: transparent while LE = 1)
//   CNT_ASYNC_LOAD     defined: CNTCELL loads D as soon as /LD = 0 (default: loads D at the CLK rising edge)
//   CNT_CLR_ACTIVE_LOW defined: CNTCELL CLR clears when low (default: clears asynchronously when high)
//   DFFR_SYNC_RESET    defined: DFFR resets only at a rising CLK edge while /RESET = 0 (default: asynchronous). Suggested by the user (the
//                      collaborators tend to use Xilinx, where flip-flops have synchronous resets): a guess, not confirmed
//   LATCHSR_RESET_WINS defined: LATCHSR with /S = /R = 0 resets (default: sets)
//   CNT_LD_ACTIVE_HIGH defined: CNTCELL loads D when the pin drawn as /LD is HIGH (the drawn overbar is then not an inversion). Found by simulation:
//                      with /LD active low the counter in rambo1_die loads continuously and never counts ([S][U])
//   CNT_NEGEDGE        defined: CNTCELL is clocked by the FALLING edge of CLK (default: rising). Suggested by the simulation: with the rising edge the
//                      netlist is 2 cycles late in CPU mode and counts when the A12 filter refills instead of at the pulse ([S][U])
//   INIT (module parameter) initial value of every sequential cell, set per instance with defparam from an include file (`INITFILE) for power-on experiments
//   NOCAPTURE          defined: sequential cells ignore clock edges before 1 ns, so the INIT values are the real start state (without it the strobes' x -> 1 edge at t = 0
//                      clocks the flip-flops and they capture the idle data bus: an artefact, F-095 refuted bus capture at power-up)
//   NOINIT             defined: sequential cells start at X (default: start at 0, so the netlist can be simulated without a power-on model)
//   GD, FD             gate delay and flip-flop clock-to-Q delay in ns (default 0.1 and 0.2). Unit delays keep a zero-delay race from deciding
//                      which edge sees which data; the real chip's delays are unknown.
`timescale 1ns/1ps
`ifdef NOCAPTURE
 `define LIVE ($realtime > 1.0)
`else
 `define LIVE 1'b1
`endif
`ifndef GD
`define GD 0.1
`endif
`ifndef FD
`define FD 0.2
`endif

module BUF(input A, output Z); assign #`GD Z = A; endmodule
module INV(input A, output Z); assign #`GD Z = ~A; endmodule
module AND_2(input A, B, output Z); assign #`GD Z = A & B; endmodule
module AND_3(input A, B, C, output Z); assign #`GD Z = A & B & C; endmodule
module OR_2(input A, B, output Z); assign #`GD Z = A | B; endmodule
module NAND_2(input A, B, output Z); assign #`GD Z = ~(A & B); endmodule
module NAND_3(input A, B, C, output Z); assign #`GD Z = ~(A & B & C); endmodule
module NAND_4(input A, B, C, D, output Z); assign #`GD Z = ~(A & B & C & D); endmodule
module NAND_5(input A, B, C, D, E, output Z); assign #`GD Z = ~(A & B & C & D & E); endmodule
module NOR_2(input A, B, output Z); assign #`GD Z = ~(A | B); endmodule
module NOR_3(input A, B, C, output Z); assign #`GD Z = ~(A | B | C); endmodule
module XOR_2(input A, B, output Z); assign #`GD Z = A ^ B; endmodule
module XNOR(input A, B, output Z); assign #`GD Z = ~(A ^ B); endmodule

// Z = S ? B : A   (S = 0 selects A; consistent with CHR bank A at PPU A12 = 0 on page 5, to be confirmed by simulation)
module MUX21(input A, B, S, output Z); assign #`GD Z = S ? B : A; endmodule
// 4:1 mux, select {B, A} with A the least significant bit
module MUX41N(input D0, D1, D2, D3, A, B, output Z, nZ);
  wire z = ({B, A} == 2'd0) ? D0 : ({B, A} == 2'd1) ? D1 : ({B, A} == 2'd2) ? D2 : D3;
  assign #`GD Z = z; assign #`GD nZ = ~z;
endmodule
// 3-to-8 decoder, active-low outputs, active-low enable; A is the most significant select bit
module DEC3(input A, B, C, nE, output X0, X1, X2, X3, X4, X5, X6, X7);
  wire [2:0] s = {A, B, C};
  wire [7:0] o = nE ? 8'hFF : ~(8'h01 << s);
  assign #`GD {X7, X6, X5, X4, X3, X2, X1, X0} = o;
endmodule

`ifdef LATCH_ACTIVE_LOW
 `define LEON (!LE)
`else
 `define LEON (LE)
`endif

// Transparent latch, outputs Q and XQ (= not Q)
module LATCH #(parameter INIT = 1'b0) (input D, LE, output Q, XQ);
  reg q;
`ifndef NOINIT
  initial q = INIT;
`endif
  always @* if (`LEON) q = D;
  assign #`FD Q = q; assign #`FD XQ = ~q;
endmodule
// Latch with an active-low asynchronous reset /R
module LATCHR #(parameter INIT = 1'b0) (input D, LE, nR, output Q, XQ);
  reg q;
`ifndef NOINIT
  initial q = INIT;
`endif
  always @* if (!nR) q = 1'b0; else if (`LEON) q = D;
  assign #`FD Q = q; assign #`FD XQ = ~q;
endmodule
// SR latch with active-low set /S and reset /R (set wins if both are low: unknown)
module LATCHSR #(parameter INIT = 1'b0) (input nS, nR, output Q);
  reg q;
`ifndef NOINIT
  initial q = INIT;
`endif
`ifdef LATCHSR_RESET_WINS
  always @* if (!nR) q = 1'b0; else if (!nS) q = 1'b1;
`else
  always @* if (!nS) q = 1'b1; else if (!nR) q = 1'b0;
`endif
  assign #`FD Q = q;
endmodule
// D flip-flop, rising edge
module DFF #(parameter INIT = 1'b0) (input D, CLK, output Q, nQ);
  reg q;
`ifndef NOINIT
  initial q = INIT;
`endif
  always @(posedge CLK) if (`LIVE) q <= D;
  assign #`FD Q = q; assign #`FD nQ = ~q;
endmodule
// D flip-flop, rising edge, active-low asynchronous reset
module DFFR #(parameter INIT = 1'b0) (input D, nRESET, CLK, output Q, nQ);
  reg q;
`ifndef NOINIT
  initial q = INIT;
`endif
`ifdef DFFR_SYNC_RESET
  always @(posedge CLK) if (`LIVE) begin if (!nRESET) q <= 1'b0; else q <= D; end
`else
  always @(posedge CLK or negedge nRESET) if (!nRESET) q <= 1'b0; else if (`LIVE) q <= D;
`endif
  assign #`FD Q = q; assign #`FD nQ = ~q;
endmodule
// Counter cell: a flip-flop whose next state is IN (computed by the gates around it), or D when /LD = 0; CLR clears.
module CNTCELL #(parameter INIT = 1'b0) (input IN, D, nLD, CLR, CLK, output Q, nQ);
  reg q;
`ifndef NOINIT
  initial q = INIT;
`endif
`ifdef CNT_LD_ACTIVE_HIGH
  wire ldn = !nLD;                     // loading when the pin is high
`else
  wire ldn = nLD;
`endif
`ifdef CNT_CLR_ACTIVE_LOW
  wire clr = !CLR;
`else
  wire clr = CLR;
`endif
`ifdef CNT_NEGEDGE
  wire clkc = !CLK;
`else
  wire clkc = CLK;
`endif
`ifdef CNT_ASYNC_LOAD
  always @(posedge clkc or posedge clr or negedge ldn) if (clr) q <= 1'b0; else if (!ldn) q <= D; else if (`LIVE) q <= IN;
`else
  always @(posedge clkc or posedge clr) if (clr) q <= 1'b0; else if (`LIVE) begin if (!ldn) q <= D; else q <= IN; end
`endif
  assign #`FD Q = q; assign #`FD nQ = ~q;
endmodule
