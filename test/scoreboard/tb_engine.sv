// Replays a recorded model run into one RTL engine and prints the engine's
// state after every clock edge, for scoreboard.py to compare with the model.
//
// Input  program.hex : one 32-bit word per line ($readmemh)
//        stim.txt    : line 1 "own wait_limit entry prog_len"
//                      then one line per edge "pins start stop clear txp txd rxp" (hex)
// Output trace.txt   : one line per edge, fields in scoreboard.FIELDS order (hex)
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
`timescale 1ns/1ps
module tb_engine;
  logic clk = 1'b0, rst_n = 1'b0;
  always #5 clk = ~clk;

  // ---- configuration and per-edge stimulus ----
  logic [7:0]  own, entry, pins, txd;
  logic [15:0] wait_limit;
  logic [8:0]  prog_len;
  logic        start, stop, clear, txp, rxp;

  // ---- instruction memory: synchronous read ----
  logic [31:0] imem [256];
  logic [31:0] imem_rdata;
  wire         imem_ren;
  wire  [7:0]  imem_raddr;
  always_ff @(posedge clk) if (imem_ren) imem_rdata <= imem[imem_raddr];

  // ---- shared event flags: takes clear, then posts set ----
  logic [1:0] events;
  wire  [1:0] evt_post, evt_take;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) events <= 2'd0;
    else        events <= (events & ~evt_take) | evt_post;

  wire [4:0]  tx_count, rx_count;
  wire [7:0]  rx_head, out_val, out_oe, mark_tag, fault_pc, fault_mask;
  wire [1:0]  state, qcount;
  wire [3:0]  fault_code;
  wire [31:0] fault_word, fault_time, anchor, now;
  wire [63:0] regs;
  wire [15:0] isr, osr;
  wire        commit, z, lt, mark_valid, more_errors;

  pemu_engine dut (
      .clk(clk), .rst_n(rst_n),
      .start(start), .stop(stop), .clear_fault(clear), .entry_pc(entry), .prog_len(prog_len),
      .image_valid(1'b1), .own_mask(own), .wait_limit(wait_limit),
      .imem_ren(imem_ren), .imem_raddr(imem_raddr), .imem_rdata(imem_rdata),
      .tx_push(txp), .tx_data(txd), .tx_count(tx_count), .rx_pop(rxp), .rx_head(rx_head),
      .rx_count(rx_count),
      .dmem_host_we(1'b0), .dmem_host_addr(6'd0), .dmem_host_wdata(8'd0), .dmem_host_rdata(),
      .pins_sync(pins), .evt_in(events), .evt_post(evt_post), .evt_take(evt_take),
      .out_val(out_val), .out_oe(out_oe), .pin_release(),
      .pin_dec_we(), .pin_dec_mask(), .pin_dec_val(), .pin_oe_we(), .pin_oe_mask(), .pin_oe_val(),
      .pin_tx_en(), .pin_tx_sel(), .pin_tx_bit(),
      .act_valid(), .act_kind(), .act_mask(), .act_value(),
      .mark_valid(mark_valid), .mark_tag(mark_tag),
      .state(state), .fault_code(fault_code), .fault_pc(fault_pc), .fault_word(fault_word),
      .fault_time(fault_time), .fault_mask(fault_mask), .more_errors(more_errors),
      .dbg_commit(commit), .dbg_pc(), .dbg_ir(), .dbg_regs(regs), .dbg_z(z), .dbg_lt(lt),
      .dbg_isr(isr), .dbg_osr(osr), .dbg_anchor(anchor), .dbg_queue_count(qcount),
      .dbg_time(now));

  integer fin, fout, n;
  logic c_commit, c_mark;
  logic [7:0] c_tag;
  logic [31:0] c_time;
  initial begin
    $readmemh("program.hex", imem);
    fin  = $fopen("stim.txt", "r");
    fout = $fopen("trace.txt", "w");
    n = $fscanf(fin, "%h %h %h %h\n", own, wait_limit, entry, prog_len);
    {pins, start, stop, clear, txp, txd, rxp} = '0;
    #17 rst_n = 1'b1;                       // after the edge at 15 ns: the first stimulated edge sees time 0
    forever begin
      @(negedge clk);
      n = $fscanf(fin, "%h %h %h %h %h %h %h\n", pins, start, stop, clear, txp, txd, rxp);
      if (n != 7) begin $fclose(fout); $finish; end
      #1;                                   // combinational values for this edge
      c_commit = commit; c_mark = mark_valid; c_tag = mark_tag; c_time = now;
      @(posedge clk); #1;
      // Registered state after the edge; commit and marker belong to the edge itself.
      $fwrite(fout, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
              c_time, state, dut.pc, regs, z, lt, isr, osr, anchor, qcount,
              out_val, out_oe, fault_code, fault_pc, fault_word, fault_time, fault_mask,
              more_errors, tx_count, rx_count, rx_count != 0 ? rx_head : 8'h00, events,
              c_commit, c_mark ? {1'b1, c_tag} : 9'h000);
    end
  end
endmodule
`default_nettype wire
