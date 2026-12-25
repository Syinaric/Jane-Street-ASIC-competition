// One protocol engine: structural skeleton.
//
// Instantiates the functional units in src/fu/ with their own port names
// and shows how decoded instruction fields drive them. The FETCH/EXEC state
// machine, register writes, fault capture and data memory come next; until
// then every control strobe below is tied low (marked TODO).
//
// Timing (isa.md): START on edge k, fetch on k+1, first commit on k+2;
// ordinary instructions then commit every two edges. Blocking instructions
// stay in EXEC and re-evaluate every edge. Units answer combinationally or
// on the commit edge, so no unit adds a cycle.
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module pemu_engine (
    input  wire        clk,
    input  wire        rst_n,

    // ---- control from management (host-interface.md) ----
    input  wire        start,          // accepted only when stopped, image valid, entry < length
    input  wire        stop,           // release outputs, cancel actions
    input  wire        clear_fault,    // FAULT -> STOPPED
    input  wire [7:0]  entry_pc,
    input  wire [8:0]  prog_len,       // 1..256 words of the validated image
    input  wire        image_valid,    // set after the CRC32 check
    input  wire [7:0]  own_mask,       // pins this engine owns
    input  wire [15:0] wait_limit,     // WAITPIN timeout, 0 = none

    // ---- instruction memory (synchronous read: data the edge after ren) ----
    output wire        imem_ren,
    output wire [7:0]  imem_raddr,
    input  wire [31:0] imem_rdata,

    // ---- host side of the byte queues ----
    input  wire        tx_push,
    input  wire [7:0]  tx_data,
    output wire [4:0]  tx_count,
    input  wire        rx_pop,
    output wire [7:0]  rx_head,
    output wire [4:0]  rx_count,

    // ---- device data memory host port (engine stopped) ----
    input  wire        dmem_host_we,
    input  wire [5:0]  dmem_host_addr,
    input  wire [7:0]  dmem_host_wdata,
    output wire [7:0]  dmem_host_rdata,

    // ---- shared pins and events ----
    input  wire [7:0]  pins_sync,      // from pin_ctrl
    input  wire [1:0]  evt_in,
    output wire [1:0]  evt_post,
    output wire [1:0]  evt_take,

    // ---- pin requests to pin_ctrl (its three driver tiers, plus output enable) ----
    output wire        pin_dec_we,     // GPIO value write, on the commit edge
    output wire [7:0]  pin_dec_mask,
    output wire [7:0]  pin_dec_val,
    output wire        pin_oe_we,      // GPIO output-enable write
    output wire [7:0]  pin_oe_mask,
    output wire [7:0]  pin_oe_val,
    output wire        pin_tx_en,      // SHIFT TX: one bit to one pin, on the commit edge
    output wire [2:0]  pin_tx_sel,
    output wire        pin_tx_bit,
    output wire        act_valid,      // scheduled action firing on its due edge
    output wire [1:0]  act_kind,       // DRIVE sets value and enable, RELEASE clears enable
    output wire [7:0]  act_mask,
    output wire [7:0]  act_value,

    // ---- capture marker ----
    output wire        mark_valid,
    output wire [7:0]  mark_tag,

    // ---- status and first fault ----
    output wire [1:0]  state,          // pemu_pkg::ST_*
    output wire [3:0]  fault_code,
    output wire [7:0]  fault_pc,
    output wire [31:0] fault_word,
    output wire [31:0] fault_time,
    output wire [7:0]  fault_mask,
    output wire        more_errors,

    // ---- debug for the model-vs-RTL scoreboard (pruned in synthesis) ----
    output wire        dbg_commit,
    output wire [7:0]  dbg_pc,
    output wire [31:0] dbg_ir,
    output wire [63:0] dbg_regs,       // {R3, R2, R1, R0}
    output wire        dbg_z,
    output wire        dbg_lt,
    output wire [31:0] dbg_anchor,
    output wire [1:0]  dbg_queue_count     // actions queued, 0..2
);
  // ---- decode ----------------------------------------------------------------
  wire [4:0]  opcode;
  wire [1:0]  rd, ra;
  wire [6:0]  opt;
  wire [15:0] imm;
  wire        legal;
  pemu_decode u_decode (.instr(imem_rdata), .opcode(opcode), .rd(rd), .ra(ra), .opt(opt),
                        .imm(imm), .legal(legal));

  // ---- architectural state (written by the state machine, TODO) ---------------
  logic [15:0] regs [4];
  logic        flag_z, flag_lt;
  logic [31:0] anchor;
  logic [31:0] last_due;              // due time of the newest queued action
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      regs[0] <= '0; regs[1] <= '0; regs[2] <= '0; regs[3] <= '0;
      {flag_z, flag_lt} <= '0;
      anchor <= '0; last_due <= '0;
    end

  // ---- ALU: R[rd] = R[rd] op (imm or R[ra]) ------------------------------------
  wire [15:0] alu_y;
  wire        alu_z, alu_c, alu_n, alu_v;
  alu u_alu (.alu_op(opt[3:0]), .op_a(regs[rd]), .op_b(opt[6] ? imm : regs[ra]),
             .result(alu_y), .flag_z(alu_z), .flag_c(alu_c), .flag_n(alu_n), .flag_v(alu_v));
  // The engine keeps two flags. CMP writes no register; every other ALU op clears LT.
  wire alu_is_cmp = (opt[3:0] == pemu_pkg::ALU_CMP);
  wire alu_next_lt = alu_is_cmp & ~alu_c;     // unsigned R[rd] < operand
  wire alu_writes_rd = ~alu_is_cmp;

  // ---- shifters --------------------------------------------------------------
  logic        shf_osr_load, shf_osr_shift, shf_isr_clear, shf_isr_shift;
  logic [15:0] shf_load_value;
  assign {shf_osr_load, shf_osr_shift, shf_isr_clear, shf_isr_shift, shf_load_value} = '0;   // TODO
  wire        shf_msb_first = opt[2];
  wire [2:0]  shf_tx_pin = imm[2:0];
  wire [2:0]  shf_rx_pin = imm[5:3];
  wire        shf_tx_bit, osr_empty, isr_full;
  wire [4:0]  osr_cnt, isr_cnt;
  wire [15:0] isr_word;
  io_shift u_shift (.clk(clk), .rst_n(rst_n),
                    .osr_shift_dir(~shf_msb_first), .isr_shift_dir(~shf_msb_first),
                    .osr_load(shf_osr_load), .osr_load_cnt(5'd0), .osr_shift(shf_osr_shift),
                    .data_in(shf_load_value), .serial_out(shf_tx_bit), .osr_empty(osr_empty),
                    .osr_cnt(osr_cnt), .isr_clear(shf_isr_clear), .isr_shift(shf_isr_shift),
                    .isr_thresh(5'd0), .serial_in(pins_sync[shf_rx_pin]), .data_out(isr_word),
                    .isr_full(isr_full), .isr_cnt(isr_cnt));

  // ---- wait unit: WAIT n and WAITPIN on one pin --------------------------------
  logic wt_start, wt_abort;
  assign {wt_start, wt_abort} = '0;                                                       // TODO
  wire       is_waitpin = (opcode == pemu_pkg::OP_WAITPIN);
  wire [7:0] wp_mask    = 8'd1 << imm[2:0];
  logic [2:0] wt_mode;
  always_comb
    if (!is_waitpin)                         wt_mode = pemu_pkg::WU_DELAY;
    else case (opt[1:0])
      pemu_pkg::WP_RISE:                     wt_mode = pemu_pkg::WU_RISE;
      pemu_pkg::WP_FALL:                     wt_mode = pemu_pkg::WU_FALL;
      default:                               wt_mode = pemu_pkg::WU_LEVEL;   // LOW, HIGH
    endcase
  wire wt_busy, wt_done, wt_timeout;
  wait_unit u_wait (.clk(clk), .rst_n(rst_n), .start_wait(wt_start), .abort_wait(wt_abort),
                    .wait_mode(wt_mode), .wait_ticks({16'd0, imm}),
                    .timeout_val(is_waitpin ? {16'd0, wait_limit} : 32'd0),
                    .pins_sync(pins_sync), .wait_mask(wp_mask),
                    .wait_val(opt[1:0] == pemu_pkg::WP_HIGH ? wp_mask : 8'd0),
                    .wait_busy(wt_busy), .wait_done(wt_done), .wait_timeout(wt_timeout));
  // WAITPIN ..., latch: on the wait_done edge the state machine sets anchor <= now (TODO).

  // ---- timing unit: due = anchor + imm, checked here before admission ----------
  logic        sch_req, sch_flush;
  assign {sch_req, sch_flush} = '0;                                                      // TODO
  wire [31:0] now;
  wire        q_full, q_empty;
  wire [31:0] due      = anchor + {16'd0, imm};
  wire [31:0] lead     = due - now;
  wire [1:0]  sch_kind = opt[1:0];
  wire [7:0]  sch_mask = regs[rd][15:8];
  wire        sch_lead_ok  = $signed(lead) >= $signed(32'(pemu_pkg::MIN_LEAD));   // else ACTION_LATE
  wire        sch_order_ok = q_empty || $signed(due - last_due) > 0;              // else ACTION_ORDER
  wire        sch_own_ok   = (sch_kind == pemu_pkg::ACT_SAMPLE) || ((sch_mask & ~own_mask) == 8'd0);
  wire        admit_ok, admit_err, fire_valid;
  wire [17:0] fire_payload;                                     // {kind, mask, value}
  sched_unit #(.TIMER_W(32), .NUM_PINS(8), .PAYLOAD_W(18), .DEPTH(2)) u_sched (
      .clk(clk), .rst_n(rst_n), .now_time(now), .flush(sch_flush),
      .req_valid(sch_req), .offset_ticks(lead), .req_payload({sch_kind, regs[rd]}),
      .admit_ok(admit_ok), .admit_err(admit_err), .queue_full(q_full), .queue_empty(q_empty),
      .fire_valid(fire_valid), .fire_payload(fire_payload));
  // The state machine raises sch_req only when the lead, order and ownership checks
  // pass and the queue is not full (a full queue stalls SCHED, as in the model).

  // ---- byte queues -----------------------------------------------------------
  logic       txq_pop, rxq_push, q_clear;
  logic [7:0] rxq_data;
  assign {txq_pop, rxq_push, q_clear, rxq_data} = '0;                                    // TODO
  wire [7:0] txq_head;
  wire       txq_full, txq_empty, rxq_full, rxq_empty;
  fifo #(.WIDTH(8), .DEPTH(pemu_pkg::FIFO_DEPTH)) u_txq (
      .clk(clk), .rst_n(rst_n), .flush(q_clear), .push(tx_push), .data_in(tx_data),
      .pop(txq_pop), .data_out(txq_head), .full(txq_full), .empty(txq_empty), .count(tx_count));
  fifo #(.WIDTH(8), .DEPTH(pemu_pkg::FIFO_DEPTH)) u_rxq (
      .clk(clk), .rst_n(rst_n), .flush(q_clear), .push(rxq_push), .data_in(rxq_data),
      .pop(rx_pop), .data_out(rx_head), .full(rxq_full), .empty(rxq_empty), .count(rx_count));

  // ---- outputs ---------------------------------------------------------------
  assign {act_kind, act_mask, act_value} = fire_payload;
  assign act_valid = fire_valid;
  assign {pin_dec_we, pin_dec_mask, pin_dec_val, pin_oe_we, pin_oe_mask, pin_oe_val} = '0;   // TODO
  assign pin_tx_en  = 1'b0;                                                                // TODO
  assign pin_tx_sel = shf_tx_pin;
  assign pin_tx_bit = shf_tx_bit;
  assign imem_ren = 1'b0;
  assign imem_raddr = '0;
  assign dmem_host_rdata = '0;
  assign {evt_post, evt_take} = '0;
  assign {mark_valid, mark_tag} = '0;
  assign state = pemu_pkg::ST_STOPPED;
  assign {fault_code, fault_pc, fault_word, fault_time, fault_mask, more_errors} = '0;
  assign dbg_commit = 1'b0;
  assign dbg_pc = '0;
  assign dbg_ir = imem_rdata;
  assign dbg_regs = {regs[3], regs[2], regs[1], regs[0]};
  assign {dbg_z, dbg_lt} = {flag_z, flag_lt};
  assign dbg_anchor = anchor;
  assign dbg_queue_count = q_full ? 2'd2 : {1'b0, !q_empty};

  wire _unused = &{start, stop, clear_fault, entry_pc, prog_len, image_valid, dmem_host_we,
                   dmem_host_addr, dmem_host_wdata, evt_in, legal, alu_y, alu_z, alu_n, alu_v,
                   alu_next_lt, alu_writes_rd, osr_empty, osr_cnt, isr_full, isr_cnt, isr_word,
                   wt_busy, wt_done, wt_timeout, sch_lead_ok, sch_order_ok, sch_own_ok,
                   admit_ok, admit_err, txq_head, txq_full, txq_empty, rxq_full, rxq_empty,
                   ra, 1'b0};
endmodule
