// Testbench: replays one M2 cycle per stimulus line into rambo1_chip and prints the pins at the end of each cycle.
//   vvp sim.vvp +stim=stimulus.txt [+p19=1]
// stimulus line:  KIND ADDR DATA A12 A10 A11   (KIND: W write, R read, I idle; ADDR hex 16 bit, DATA hex 8 bit, A12 A10 A11 0/1)
// M2 idles HIGH before the first cycle, as on the jig and the console (an idle-low start would give the chain's falling-edge clock a spurious edge at t = 0).
// Cycle timing (ns, an NTSC-like 560 ns cycle, NOT characterised on the chip): address and R/W valid 20 before M2 rises; /ROMSEL falls 26 after
// M2 rises for $8000 and up; write data arrives 100 after the rise; M2 falls at 280; /ROMSEL rises 13 later; R/W rises 330; data held to 350.
// Output line: cycle IRQ_N PRG_A(hex) CHR_A(hex) CIRAM CE_N(at 250 ns) D_OE (the net PIN_CPU_D_OE: active LOW, the chip drives D0-D7 when it is 0) D_OUT(hex, the CIC test byte)
`timescale 1ns/1ps
module tb;
  reg M2 = 1, RW = 1, ROMSEL_N = 1, A0 = 0, A13 = 0, A14 = 0, PPU_A10 = 0, PPU_A11 = 0, PPU_A12 = 0, P19 = 0;
  reg [7:0] didle = 8'hFF;            // the data bus when nothing drives it (the cart's pull-ups give FF); +dinit=HH overrides it for power-on experiments
  reg [7:0] D = 8'hFF;
  wire PRG_CE_N, CIRAM_A10, IRQ_N; wire [17:13] PRG_A; wire [17:10] CHR_A;
  rambo1_chip dut(.M2(M2), .RW(RW), .ROMSEL_N(ROMSEL_N), .A0(A0), .A13(A13), .A14(A14), .PPU_A10(PPU_A10), .PPU_A11(PPU_A11), .PPU_A12(PPU_A12), .P19(P19),
                  .D(D), .PRG_CE_N(PRG_CE_N), .CIRAM_A10(CIRAM_A10), .IRQ_N(IRQ_N), .PRG_A(PRG_A), .CHR_A(CHR_A));
`ifdef INITFILE
 `include `INITFILE
`endif
  integer fd, r, cyc;
  reg [7:0] kind; reg [15:0] addr; reg [7:0] data; reg a12, a10, a11; reg ce250;
  reg [8*512-1:0] path, vpath;
  initial begin
    if (!$value$plusargs("stim=%s", path)) begin $display("no +stim"); $finish; end
    if ($test$plusargs("p19")) P19 = 1;
    if ($value$plusargs("dinit=%h", didle)) D = didle;
    if ($value$plusargs("vcd=%s", vpath)) begin $dumpfile(vpath); $dumpvars(0, tb); end
    fd = $fopen(path, "r"); cyc = 0;
    #100;
    while (!$feof(fd)) begin
      r = $fscanf(fd, " %c %h %h %b %b %b", kind, addr, data, a12, a10, a11);
      if (r == 6) begin
        // t = 0 is the M2 rise
        A0 = addr[0]; A13 = addr[13]; A14 = addr[14]; PPU_A12 = a12; PPU_A10 = a10; PPU_A11 = a11;
        RW = (kind == "W") ? 1'b0 : 1'b1;
        if (cyc == 0 && $test$plusargs("prefall")) M2 = 0;      // the jig's first write cycle drops M2 before the first rise (F-085: the L = 0 anomaly)
        #20 M2 = 1;
        #26 ROMSEL_N = (kind == "I") ? 1'b1 : ~addr[15];
        if (kind == "W") #74 D = data; else #74;
        #150 ce250 = PRG_CE_N;                 // t = 250
        #30 M2 = 0;                             // t = 280
        #13 ROMSEL_N = 1'b1;
        #37 RW = 1'b1;                          // t = 330
        #20 D = didle;                          // t = 350
        #190;                                   // t = 540: sample
        $display("%0d %b %h %h %b %b %b %h", cyc, IRQ_N, PRG_A, CHR_A, CIRAM_A10, ce250, dut.d_oe, dut.d_out);
        cyc = cyc + 1;
        #20;                                    // next cycle's M2 rise is 20 ns later
      end
    end
    $finish;
  end
endmodule
