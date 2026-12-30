// cocotb wrapper
`timescale 1ns/1ps
`default_nettype none

// stand-in for unused sram
module gf180mcu_fd_ip_sram__sram512x8m8wm1 (
  input wire CLK, CEN, GWEN, input wire [7:0] WEN, input wire [8:0] A,
  input wire [7:0] D, output wire [7:0] Q
`ifdef USE_POWER_PINS
  , inout wire VDD, VSS
`endif
);
  assign Q = 8'h00;
endmodule

module tb_as16 (
  input  wire        clk,
  input  wire        rst_n,
  input  wire [15:0] datain,    // what external memory drives on D0-D15
  output wire [15:0] dataout,
  output wire [15:0] data_oe,
  output wire [15:0] address,
  output wire        rnw,
  output wire        dirs_ok    // address and rnw driven, spare pads not driven
);
  wire [45:0] out, oe, ie, pu, pd, cs, sl;
  wire [3:0]  ipu, ipd, analog;

  assign dataout = out[15:0];
  assign data_oe = oe[15:0];
  assign address = out[31:16];
  assign rnw     = out[32];
  assign dirs_ok = (oe[32:16] === 17'h1FFFF) && (oe[45:33] === 13'h0);
  // the pad itself: the CPU wins the bus while output is enabled
  wire [15:0] bus = oe[0] ? out[15:0] : datain;

  chip_core #(.NUM_INPUT_PADS(4), .NUM_BIDIR_PADS(46), .NUM_ANALOG_PADS(4)) dut (
    .clk(clk), .rst_n(rst_n), .input_in(4'b0), .input_pu(ipu), .input_pd(ipd),
    .bidir_in({30'b0, bus}), .bidir_out(out), .bidir_oe(oe), .bidir_cs(cs), .bidir_sl(sl),
    .bidir_ie(ie), .bidir_pu(pu), .bidir_pd(pd), .analog(analog));
endmodule