// One protocol engine.
//
// Timing (docs/architecture/timing.md): START on edge k, fetch on k+1, first
// commit on k+2. Ordinary instructions commit every two edges. Blocking
// instructions stay in EXEC and re-evaluate every edge. Every decision uses
// pre-edge values; an instruction's effects happen only on the edge it
// commits, after every fault check has passed. The reference model in
// model/pemu_model/engine.py is the executable specification; the
// scoreboard in test/scoreboard compares the two every cycle.
//
// Functional units (src/fu/): alu, wait_unit, sched_unit and two fifos.
// The two shift registers are kept here until io_shift exposes raw values
// (docs/architecture/engine-interfaces.md).
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module pemu_engine (
    input  wire        clk,
    input  wire        rst_n,

    // ---- control from management (applied after this edge's instruction) ----
    input  wire        start,          // accepted only when stopped, image valid, entry < length
    input  wire        stop,           // release outputs, cancel actions
    input  wire        clear_fault,    // FAULT -> STOPPED
    input  wire [7:0]  entry_pc,
    input  wire [8:0]  prog_len,       // 1..256 words of the validated image
    input  wire        image_valid,    // set after the CRC32 check
    input  wire [7:0]  own_mask,       // pins this engine owns
    input  wire [15:0] wait_limit,     // WAITPIN timeout in evaluations, 0 = none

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

    // ---- data memory host port (engine stopped) ----
    input  wire        dmem_host_we,
    input  wire [5:0]  dmem_host_addr,
    input  wire [7:0]  dmem_host_wdata,
    output wire [7:0]  dmem_host_rdata,

    // ---- shared pins and events ----
    input  wire [7:0]  pins_sync,      // synchronized uio inputs
    input  wire [1:0]  evt_in,         // shared event flags, pre-edge
    output wire [1:0]  evt_post,       // set flags (system applies take, then post)
    output wire [1:0]  evt_take,       // clear flags

    // ---- pins: resolved intent, plus the individual requests ----
    output reg  [7:0]  out_val,        // value this engine wants on each pin
    output reg  [7:0]  out_oe,         // 1 = drive; pin_ctrl applies ownership and open drain
    output wire        pin_release,    // this engine released all its pins on this edge
    output wire        pin_dec_we,     // GPIO value write
    output wire [7:0]  pin_dec_mask,
    output wire [7:0]  pin_dec_val,
    output wire        pin_oe_we,      // GPIO output-enable write
    output wire [7:0]  pin_oe_mask,
    output wire [7:0]  pin_oe_val,
    output wire        pin_tx_en,      // SHIFT TX: one bit to one pin
    output wire [2:0]  pin_tx_sel,
    output wire        pin_tx_bit,
    output wire        act_valid,      // scheduled action firing on this edge
    output wire [1:0]  act_kind,       // DRIVE sets value and enable, RELEASE clears enable
    output wire [7:0]  act_mask,
    output wire [7:0]  act_value,

    // ---- capture marker ----
    output wire        mark_valid,
    output wire [7:0]  mark_tag,

    // ---- status and first fault ----
    output reg  [1:0]  state,          // pemu_pkg::ST_*
    output reg  [3:0]  fault_code,
    output reg  [7:0]  fault_pc,
    output reg  [31:0] fault_word,
    output reg  [31:0] fault_time,
    output reg  [7:0]  fault_mask,
    output reg         more_errors,

    // ---- debug for the model-vs-RTL scoreboard (pruned in synthesis) ----
    output wire        dbg_commit,
    output wire [7:0]  dbg_pc,
    output wire [31:0] dbg_ir,
    output wire [63:0] dbg_regs,       // {R3, R2, R1, R0}
    output wire        dbg_z,
    output wire        dbg_lt,
    output wire [15:0] dbg_isr,
    output wire [15:0] dbg_osr,
    output wire [31:0] dbg_anchor,
    output wire [1:0]  dbg_queue_count,
    output wire [31:0] dbg_time
);
  // ======================================================================
  // State
  // ======================================================================
  reg  [7:0]  pc;
  reg  [15:0] regs [4];
  reg         flag_z, flag_lt;
  reg  [15:0] osr, isr;
  reg  [31:0] anchor;
  reg  [31:0] last_due;               // deadline of the newest queued action
  reg         sample_pending, sample_valid;
  reg  [7:0]  sample_value;
  reg  [1:0]  exec_age;               // EXEC evaluations of this instruction: 0, 1, 2+
  reg  [7:0]  dmem [64];

  wire running   = (state == pemu_pkg::ST_FETCH) || (state == pemu_pkg::ST_EXEC);
  wire in_exec   = (state == pemu_pkg::ST_EXEC);
  wire first     = (exec_age == 2'd0);

  // ======================================================================
  // Units
  // ======================================================================
  wire [31:0] instr = imem_rdata;     // valid throughout EXEC
  wire [4:0]  opcode;
  wire [1:0]  rd, ra;
  wire [6:0]  opt;
  wire [15:0] imm;
  wire        legal;
  pemu_decode u_decode (.instr(instr), .opcode(opcode), .rd(rd), .ra(ra), .opt(opt),
                        .imm(imm), .legal(legal));

  wire [1:0]  rd_hi = {rd[1], 1'b1};  // second register of a pair
  wire [15:0] r_d = regs[rd];
  wire [15:0] r_a = regs[ra];

  // ALU: R[rd] = R[rd] op (imm or R[ra])
  wire [15:0] alu_y;
  wire        alu_z, alu_c, alu_n, alu_v;
  alu u_alu (.alu_op(opt[3:0]), .op_a(r_d), .op_b(opt[6] ? imm : r_a),
             .result(alu_y), .flag_z(alu_z), .flag_c(alu_c), .flag_n(alu_n), .flag_v(alu_v));

  // Timing unit. The engine keeps the anchor and passes due - now, so the
  // unit stores due = anchor + imm exactly.
  wire [31:0] now;
  wire        q_full, q_empty, admit_ok, admit_err, fire_valid;
  wire [17:0] fire_payload;            // {kind, mask, value}
  reg         sch_req, sch_flush;
  wire [31:0] due  = anchor + {16'd0, imm};
  wire [31:0] lead = due - now;
  sched_unit #(.TIMER_W(32), .NUM_PINS(8), .PAYLOAD_W(18), .DEPTH(2)) u_sched (
      .clk(clk), .rst_n(rst_n), .now_time(now), .flush(sch_flush),
      .req_valid(sch_req), .offset_ticks(lead), .req_payload({opt[1:0], r_d}),
      .admit_ok(admit_ok), .admit_err(admit_err), .queue_full(q_full), .queue_empty(q_empty),
      .fire_valid(fire_valid), .fire_payload(fire_payload));

  // Wait unit. WAIT n uses delay mode. WAITPIN uses level or edge mode on one
  // pin. The model never matches an edge on the first evaluation and faults
  // on the evaluation that reaches WAIT_LIMIT, so edge modes start one
  // evaluation later and the timeout is shortened to suit.
  reg         wt_start, wt_abort;
  reg  [2:0]  wt_mode;
  reg  [15:0] wt_timeout_val;
  wire [7:0]  wp_mask = 8'd1 << imm[2:0];
  wire        wp_edge = opt[1];        // RISE or FALL
  wire        wt_busy, wt_done, wt_timeout;
  wait_unit u_wait (.clk(clk), .rst_n(rst_n), .start_wait(wt_start), .abort_wait(wt_abort),
                    .wait_mode(wt_mode), .wait_ticks({16'd0, imm}),
                    .timeout_val({16'd0, wt_timeout_val}), .pins_sync(pins_sync),
                    .wait_mask(wp_mask),
                    .wait_val(opt[1:0] == pemu_pkg::WP_HIGH ? wp_mask : 8'd0),
                    .wait_busy(wt_busy), .wait_done(wt_done), .wait_timeout(wt_timeout));

  // Byte queues
  reg         txq_pop, rxq_push;
  reg  [7:0]  rxq_data;
  wire [7:0]  txq_head;
  wire        txq_full, txq_empty, rxq_full, rxq_empty;
  fifo #(.WIDTH(8), .DEPTH(pemu_pkg::FIFO_DEPTH)) u_txq (
      .clk(clk), .rst_n(rst_n), .flush(1'b0), .push(tx_push), .data_in(tx_data),
      .pop(txq_pop), .data_out(txq_head), .full(txq_full), .empty(txq_empty), .count(tx_count));
  fifo #(.WIDTH(8), .DEPTH(pemu_pkg::FIFO_DEPTH)) u_rxq (
      .clk(clk), .rst_n(rst_n), .flush(1'b0), .push(rxq_push), .data_in(rxq_data),
      .pop(rx_pop), .data_out(rx_head), .full(rxq_full), .empty(rxq_empty), .count(rx_count));

  // ======================================================================
  // Execute: decide done / fault / effects for the instruction in EXEC
  // ======================================================================
  reg        done;                     // instruction completes on this edge
  reg        is_halt;
  reg  [8:0] next_pc;
  reg  [7:0] imm_mask;                 // pins written immediately (collision check)
  reg        op_fault;
  reg  [3:0] op_fault_code;
  reg  [7:0] op_fault_mask;
  // effects, applied only on commit
  reg        rf_we, rf_we_hi, flags_we, osr_we, isr_we, anchor_we, dmem_we, take_sample;
  reg  [15:0] rf_wd, rf_wd_hi, osr_wd, isr_wd;
  reg  [31:0] anchor_wd;
  reg        z_wd, lt_wd;
  reg  [7:0] gpio_val_mask, gpio_val, gpio_oe_mask, gpio_oe;
  reg        tx_bit_en, sched_en, post_en, take_en, mark_en, pop_en, push_en;
  reg        tx_bit, br_take;
  reg  [1:0] evt_bit;

  wire [8:0]  pc_next1 = {1'b0, pc} + 9'd1;
  wire [16:0] mem_addr = {1'b0, r_a} + {1'b0, imm};
  wire [2:0]  tx_pin = imm[2:0];
  wire [2:0]  rx_pin = imm[5:3];
  wire        rx_bit = pins_sync[rx_pin];
  wire [7:0]  sch_mask = r_d[15:8];

  always_comb begin
    done = 1'b1; is_halt = 1'b0; next_pc = pc_next1; imm_mask = 8'd0;
    op_fault = 1'b0; op_fault_code = pemu_pkg::FAULT_NONE; op_fault_mask = 8'd0;
    rf_we = 1'b0; rf_wd = 16'd0; rf_we_hi = 1'b0; rf_wd_hi = 16'd0;
    flags_we = 1'b0; z_wd = 1'b0; lt_wd = 1'b0;
    osr_we = 1'b0; osr_wd = 16'd0; isr_we = 1'b0; isr_wd = 16'd0;
    anchor_we = 1'b0; anchor_wd = 32'd0; dmem_we = 1'b0; take_sample = 1'b0;
    pop_en = 1'b0; push_en = 1'b0; rxq_data = 8'd0;
    gpio_val_mask = 8'd0; gpio_val = 8'd0; gpio_oe_mask = 8'd0; gpio_oe = 8'd0;
    tx_bit_en = 1'b0; tx_bit = 1'b0; sched_en = 1'b0; br_take = 1'b0;
    post_en = 1'b0; take_en = 1'b0; evt_bit = 2'd1 << imm[0]; mark_en = 1'b0;
    wt_start = 1'b0; wt_mode = pemu_pkg::WU_DELAY; wt_timeout_val = 16'd0;

    case (opcode)
      pemu_pkg::OP_HALT: is_halt = 1'b1;

      pemu_pkg::OP_LDI: begin rf_we = 1'b1; rf_wd = imm; end

      pemu_pkg::OP_MOV: case (opt[1:0])
        2'd0:    begin rf_we  = 1'b1; rf_wd  = r_a; end
        2'd1:    begin osr_we = 1'b1; osr_wd = r_a; end
        2'd2:    begin rf_we  = 1'b1; rf_wd  = isr; end
        default: begin rf_we  = 1'b1; rf_wd  = osr; end
      endcase

      pemu_pkg::OP_ALU: begin
        flags_we = 1'b1; z_wd = alu_z;
        lt_wd    = (opt[3:0] == pemu_pkg::ALU_CMP) & ~alu_c;   // unsigned R[rd] < operand
        rf_we    = (opt[3:0] != pemu_pkg::ALU_CMP); rf_wd = alu_y;
      end

      pemu_pkg::OP_LD8, pemu_pkg::OP_ST8:
        if (mem_addr >= 17'd64) begin
          op_fault = 1'b1; op_fault_code = pemu_pkg::FAULT_DATA_RANGE;
        end else if (opcode == pemu_pkg::OP_LD8) begin
          rf_we = 1'b1; rf_wd = {8'd0, dmem[mem_addr[5:0]]};
        end else dmem_we = 1'b1;

      pemu_pkg::OP_GPIO: begin
        imm_mask = imm[15:8];
        if (|(imm[15:8] & ~own_mask)) begin
          op_fault = 1'b1; op_fault_code = pemu_pkg::FAULT_PIN_OWNERSHIP;
          op_fault_mask = imm[15:8] & ~own_mask;
        end else if (opt[0]) begin gpio_oe_mask  = imm[15:8]; gpio_oe  = imm[7:0]; end
        else                 begin gpio_val_mask = imm[15:8]; gpio_val = imm[7:0]; end
      end

      pemu_pkg::OP_SAMPLE:
        if (opt[0]) begin                                   // SAMPLE.TAKE waits for the latch
          done = sample_valid;
          rf_we = 1'b1; rf_wd = {8'd0, sample_value}; take_sample = 1'b1;
        end else begin rf_we = 1'b1; rf_wd = {8'd0, pins_sync} & imm; end

      pemu_pkg::OP_SHIFT:
        if (opt[6]) begin                                   // shift.clear
          osr_we = 1'b1; isr_we = 1'b1;
        end else begin
          imm_mask = opt[0] ? (8'd1 << tx_pin) : 8'd0;
          if (|(imm_mask & ~own_mask)) begin
            op_fault = 1'b1; op_fault_code = pemu_pkg::FAULT_PIN_OWNERSHIP; op_fault_mask = imm_mask;
          end
          if (opt[0]) begin                                 // TX: emit, then shift
            tx_bit_en = 1'b1; tx_bit = opt[2] ? osr[15] : osr[0];
            osr_we = 1'b1; osr_wd = opt[2] ? {osr[14:0], 1'b0} : {1'b0, osr[15:1]};
            gpio_val_mask = imm_mask; gpio_val = tx_bit ? imm_mask : 8'd0;
          end
          if (opt[1]) begin                                 // RX
            isr_we = 1'b1; isr_wd = opt[2] ? {isr[14:0], rx_bit} : {rx_bit, isr[15:1]};
          end
        end

      pemu_pkg::OP_BRANCH: begin
        case (opt[2:0])
          pemu_pkg::BR_ALWAYS: br_take = 1'b1;
          pemu_pkg::BR_Z:      br_take = flag_z;
          pemu_pkg::BR_NZ:     br_take = ~flag_z;
          pemu_pkg::BR_LT:     br_take = flag_lt;
          pemu_pkg::BR_GE:     br_take = ~flag_lt;
          pemu_pkg::BR_PIN1:   br_take = pins_sync[imm[10:8]];
          pemu_pkg::BR_PIN0:   br_take = ~pins_sync[imm[10:8]];
          default:             br_take = evt_in[imm[8]];   // BR_EVENT
        endcase
        if (br_take) next_pc = {1'b0, imm[7:0]};
      end

      pemu_pkg::OP_LOOP:
        if (r_d != 16'd0) begin
          rf_we = 1'b1; rf_wd = r_d - 16'd1;
          if (r_d != 16'd1) next_pc = {1'b0, imm[7:0]};
        end

      pemu_pkg::OP_PULL: begin
        done = ~txq_empty; pop_en = 1'b1;
        if (opt[0]) begin osr_we = 1'b1; osr_wd = opt[2] ? {txq_head, 8'd0} : {8'd0, txq_head}; end
        else        begin rf_we  = 1'b1; rf_wd  = {8'd0, txq_head}; end
      end

      pemu_pkg::OP_PUSH: begin
        done = ~rxq_full; push_en = 1'b1;
        rxq_data = opt[0] ? isr[7:0] : r_d[7:0];
      end

      pemu_pkg::OP_WAIT: begin
        wt_start = first; done = wt_done;
      end

      pemu_pkg::OP_WAITPIN: begin
        wt_mode = !wp_edge ? pemu_pkg::WU_LEVEL :
                  (opt[1:0] == pemu_pkg::WP_RISE ? pemu_pkg::WU_RISE : pemu_pkg::WU_FALL);
        if (!wp_edge) begin                                 // level: unit starts on evaluation 1
          wt_start = first;
          wt_timeout_val = (wait_limit >= 16'd2) ? wait_limit - 16'd1 : 16'd0;
          done = wt_done && !wt_timeout;                   // wait_done is also high on a timeout
          if (!done && (first ? (wait_limit == 16'd1) : wt_timeout)) begin
            op_fault = 1'b1; op_fault_code = pemu_pkg::FAULT_WAIT_TIMEOUT;
          end
        end else begin                                      // edge: unit starts on evaluation 2
          wt_start = (exec_age == 2'd1);
          wt_timeout_val = (wait_limit >= 16'd3) ? wait_limit - 16'd2 : 16'd0;
          done = first ? 1'b0 : (wt_done && !wt_timeout);
          if (!done && (first ? (wait_limit == 16'd1) :
                        (exec_age == 2'd1) ? (wait_limit == 16'd2) : wt_timeout)) begin
            op_fault = 1'b1; op_fault_code = pemu_pkg::FAULT_WAIT_TIMEOUT;
          end
        end
        if (opt[2]) begin anchor_we = 1'b1; anchor_wd = now; end   // latch the match time
      end

      pemu_pkg::OP_TIME: begin
        rf_we = 1'b1; rf_wd = now[15:0]; rf_we_hi = 1'b1; rf_wd_hi = now[31:16];
      end

      pemu_pkg::OP_ANCHOR: begin
        anchor_we = 1'b1;
        case (opt[1:0])
          pemu_pkg::ANC_NOW:     anchor_wd = now;
          pemu_pkg::ANC_ADD_IMM: anchor_wd = anchor + {16'd0, imm};
          default:               anchor_wd = {regs[rd_hi], r_d};
        endcase
      end

      pemu_pkg::OP_SCHED:
        // Checks in the model's order: ownership, sample busy, full (wait), lead, order.
        if (opt[1:0] != pemu_pkg::ACT_SAMPLE && |(sch_mask & ~own_mask)) begin
          op_fault = 1'b1; op_fault_code = pemu_pkg::FAULT_PIN_OWNERSHIP;
          op_fault_mask = sch_mask & ~own_mask;
        end else if (opt[1:0] == pemu_pkg::ACT_SAMPLE && (sample_pending || sample_valid)) begin
          op_fault = 1'b1; op_fault_code = pemu_pkg::FAULT_SAMPLE_BUSY;
        end else if (q_full) begin
          done = 1'b0;
        end else if ($signed(lead) < $signed(32'(pemu_pkg::MIN_LEAD))) begin
          op_fault = 1'b1; op_fault_code = pemu_pkg::FAULT_ACTION_LATE; op_fault_mask = sch_mask;
        end else if (!q_empty && $signed(due - last_due) <= 0) begin
          op_fault = 1'b1; op_fault_code = pemu_pkg::FAULT_ACTION_ORDER; op_fault_mask = sch_mask;
        end else sched_en = 1'b1;

      pemu_pkg::OP_EVENT: case (opt[1:0])
        pemu_pkg::EVT_POST:    post_en = 1'b1;
        pemu_pkg::EVT_OBSERVE: begin rf_we = 1'b1; rf_wd = {15'd0, evt_in[imm[0]]}; end
        default:               begin done = evt_in[imm[0]]; take_en = 1'b1; end
      endcase

      pemu_pkg::OP_BARRIER: done = q_empty;

      pemu_pkg::OP_MARK: mark_en = 1'b1;

      default: ;                                            // reserved: illegal, caught below
    endcase
    if (!in_exec) wt_start = 1'b0;                          // the word is only valid in EXEC
  end

  // ======================================================================
  // Commit, faults and scheduled-action firing on this edge
  // ======================================================================
  wire [1:0] fire_kind  = fire_payload[17:16];
  wire [7:0] fire_mask  = fire_payload[15:8];
  wire [7:0] fire_value = fire_payload[7:0];
  wire       head_fires = running && fire_valid;

  wire collide     = done && head_fires && (fire_kind != pemu_pkg::ACT_SAMPLE) && |(imm_mask & fire_mask);
  wire pc_bad      = done && !is_halt && (next_pc >= prog_len);
  wire fault_now   = in_exec && (!legal || op_fault || collide || pc_bad);
  wire commit      = in_exec && done && !fault_now;
  wire halt_now    = commit && is_halt;
  wire fire_now    = head_fires && !fault_now && !halt_now;
  wire release_now = fault_now || halt_now || stop;

  reg [3:0] fault_code_now;
  reg [7:0] fault_mask_now;
  always_comb
    if (!legal)        begin fault_code_now = pemu_pkg::FAULT_ILLEGAL;          fault_mask_now = 8'd0; end
    else if (op_fault) begin fault_code_now = op_fault_code;                    fault_mask_now = op_fault_mask; end
    else if (collide)  begin fault_code_now = pemu_pkg::FAULT_ACTION_COLLISION; fault_mask_now = imm_mask & fire_mask; end
    else               begin fault_code_now = pemu_pkg::FAULT_PC_RANGE;         fault_mask_now = 8'd0; end

  // Unit strobes happen only on commit, or to release.
  always_comb begin
    sch_req   = commit && sched_en;
    sch_flush = release_now || (clear_fault && state == pemu_pkg::ST_FAULT);
    wt_abort  = stop || fault_now;
    txq_pop   = commit && pop_en;
    rxq_push  = commit && push_en;
  end

  // ======================================================================
  // State update
  // ======================================================================
  // Next state from execution; host control applies after it, as in the model.
  reg [1:0] state_exec;
  always_comb begin
    state_exec = state;
    if (state == pemu_pkg::ST_FETCH) state_exec = pemu_pkg::ST_EXEC;
    else if (fault_now)              state_exec = pemu_pkg::ST_FAULT;
    else if (halt_now)               state_exec = pemu_pkg::ST_STOPPED;
    else if (commit)                 state_exec = pemu_pkg::ST_FETCH;
  end
  wire start_ok = start && state_exec == pemu_pkg::ST_STOPPED && image_valid
                  && ({1'b0, entry_pc} < prog_len);

  // Pin intent: immediate write, then the firing action, then release.
  wire [7:0] val_imm  = commit ? (out_val & ~gpio_val_mask) | (gpio_val & gpio_val_mask) : out_val;
  wire [7:0] oe_imm   = commit ? (out_oe  & ~gpio_oe_mask)  | (gpio_oe  & gpio_oe_mask)  : out_oe;
  wire       fire_drv = fire_now && fire_kind == pemu_pkg::ACT_DRIVE;
  wire       fire_rel = fire_now && fire_kind == pemu_pkg::ACT_RELEASE;
  wire       fire_smp = fire_now && fire_kind == pemu_pkg::ACT_SAMPLE;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= pemu_pkg::ST_STOPPED;
      pc <= 8'd0; exec_age <= 2'd0;
      regs[0] <= 16'd0; regs[1] <= 16'd0; regs[2] <= 16'd0; regs[3] <= 16'd0;
      flag_z <= 1'b0; flag_lt <= 1'b0; osr <= 16'd0; isr <= 16'd0;
      anchor <= 32'd0; last_due <= 32'd0;
      sample_pending <= 1'b0; sample_valid <= 1'b0; sample_value <= 8'd0;
      out_val <= 8'd0; out_oe <= 8'd0;
      fault_code <= pemu_pkg::FAULT_NONE; fault_pc <= 8'd0; fault_word <= 32'd0;
      fault_time <= 32'd0; fault_mask <= 8'd0; more_errors <= 1'b0;
      for (int i = 0; i < 64; i++) dmem[i] <= 8'd0;
    end else begin
      // ---- control ----
      state <= state_exec;
      if (state == pemu_pkg::ST_FETCH) exec_age <= 2'd0;
      else if (in_exec && exec_age != 2'd2) exec_age <= exec_age + 2'd1;
      if (commit && !is_halt) pc <= next_pc[7:0];

      // ---- architectural effects of the committing instruction ----
      if (commit) begin
        if (rf_we)     regs[rd]    <= rf_wd;
        if (rf_we_hi)  regs[rd_hi] <= rf_wd_hi;
        if (flags_we)  begin flag_z <= z_wd; flag_lt <= lt_wd; end
        if (osr_we)    osr <= osr_wd;
        if (isr_we)    isr <= isr_wd;
        if (anchor_we) anchor <= anchor_wd;
        if (dmem_we)   dmem[mem_addr[5:0]] <= r_d[7:0];
        if (sched_en) begin
          last_due <= due;
          if (opt[1:0] == pemu_pkg::ACT_SAMPLE) sample_pending <= 1'b1;
        end
        if (take_sample) sample_valid <= 1'b0;
      end
      if (dmem_host_we && state == pemu_pkg::ST_STOPPED) dmem[dmem_host_addr] <= dmem_host_wdata;

      // ---- pins: immediate write, then the firing action ----
      out_val <= fire_drv ? (val_imm & ~fire_mask) | (fire_value & fire_mask) : val_imm;
      out_oe  <= fire_drv ? (oe_imm | fire_mask) : fire_rel ? (oe_imm & ~fire_mask) : oe_imm;
      if (fire_smp) begin
        sample_pending <= 1'b0; sample_valid <= 1'b1; sample_value <= pins_sync & fire_mask;
      end

      // ---- first fault ----
      if (fault_now) begin
        if (fault_code == pemu_pkg::FAULT_NONE) begin
          fault_code <= fault_code_now; fault_pc <= pc; fault_word <= instr;
          fault_time <= now; fault_mask <= fault_mask_now;
        end else more_errors <= 1'b1;
      end

      // ---- release (fault, HALT or host stop): outputs off, actions cancelled ----
      if (release_now) begin
        out_oe <= 8'd0; sample_pending <= 1'b0; sample_valid <= 1'b0;
      end

      // ---- host control ----
      if (stop) state <= pemu_pkg::ST_STOPPED;
      else if (clear_fault && state_exec == pemu_pkg::ST_FAULT) begin
        state <= pemu_pkg::ST_STOPPED;
        fault_code <= pemu_pkg::FAULT_NONE; more_errors <= 1'b0;
      end else if (start_ok) begin
        state <= pemu_pkg::ST_FETCH; pc <= entry_pc;
      end
    end
  end

  // ======================================================================
  // Outputs
  // ======================================================================
  assign imem_ren        = (state == pemu_pkg::ST_FETCH);
  assign imem_raddr      = pc;
  assign dmem_host_rdata = dmem[dmem_host_addr];

  assign evt_post   = (commit && post_en) ? evt_bit : 2'd0;
  assign evt_take   = (commit && take_en) ? evt_bit : 2'd0;
  assign mark_valid = commit && mark_en;
  assign mark_tag   = imm[7:0];

  assign pin_release  = release_now;
  assign pin_dec_we   = commit && opcode == pemu_pkg::OP_GPIO && !opt[0];
  assign pin_dec_mask = gpio_val_mask;
  assign pin_dec_val  = gpio_val;
  assign pin_oe_we    = commit && opcode == pemu_pkg::OP_GPIO && opt[0];
  assign pin_oe_mask  = gpio_oe_mask;
  assign pin_oe_val   = gpio_oe;
  assign pin_tx_en    = commit && tx_bit_en;
  assign pin_tx_sel   = tx_pin;
  assign pin_tx_bit   = tx_bit;
  assign act_valid    = fire_now;
  assign {act_kind, act_mask, act_value} = fire_payload;

  assign dbg_commit      = commit;
  assign dbg_pc          = pc;
  assign dbg_ir          = instr;
  assign dbg_regs        = {regs[3], regs[2], regs[1], regs[0]};
  assign dbg_z           = flag_z;
  assign dbg_lt          = flag_lt;
  assign dbg_isr         = isr;
  assign dbg_osr         = osr;
  assign dbg_anchor      = anchor;
  assign dbg_queue_count = q_full ? 2'd2 : {1'b0, ~q_empty};
  assign dbg_time        = now;

  wire _unused = &{alu_n, alu_v, admit_ok, admit_err, wt_busy, txq_full, rxq_empty, opt[5:4], 1'b0};
endmodule
`default_nettype wire
