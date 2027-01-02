/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module pin_ctrl #(
    parameter int NUM_PINS = 8,                  // Adjust when pin architecture is finalized
    parameter int SEL_W    = $clog2(NUM_PINS)    // Automatically 3 bits for 8 pins, 4 bits for 16
) (
    input  logic                clk,
    input  logic                rst_n,

    // Physical Pad Interface (connects to Tiny Tapeout uio_in/out/oe)
    input  logic [NUM_PINS-1:0] pins_in,
    output logic [NUM_PINS-1:0] pins_out,
    output logic [NUM_PINS-1:0] pins_oe,

    // Synchronized Input Outputs (to wait_unit, Decoder SAMPLE, and io_shift)
    output logic [NUM_PINS-1:0] pins_sync,     // 2-flop synchronized pins_in
    
    // Pin Ownership & Electrical Mode Configuration
    input  logic [2*NUM_PINS-1:0] pin_owner,       // 2 bits/pin: 00=none, 01=Eng A, 10=Eng B
    input  logic [NUM_PINS-1:0]   od_mask,         // 1 = open-drain mode (I2C), 0 = push-pull
    input  logic                  eng_a_active,    // 1 = Eng A running; 0 = stopped/halted/fault (release)
    input  logic                  eng_b_active,    // 1 = Eng B running; 0 = stopped/halted/fault (release)
    output logic [NUM_PINS-1:0]   own_mask_a,      // 1-hot ownership mask exported to Engine A
    output logic [NUM_PINS-1:0]   own_mask_b,      // 1-hot ownership mask exported to Engine B

    /*
     * Inside pemu_engine (Engine A / Engine B)            Top-Level
     * ────────────────────────────────────────            ─────────
     *   sched_unit.fire_valid / fire_payload  ──► act_valid / kind / mask / value ──► pin_ctrl (Priority 1)
     *   io_shift.serial_out                   ──► pin_tx_en / sel / bit           ──► pin_ctrl (Priority 2)
     *   Decoder / FSM (GPIO instruction)      ──► pin_dec_* & pin_oe_*            ──► pin_ctrl (Priority 3)
     */

    // Priority 1 (Highest): Scheduled Event Driver (from sched_unit.fire_payload)
    input  logic                  a_act_valid,     b_act_valid,     // Wired from sched_unit.fire_valid
    input  logic [1:0]            a_act_kind,      b_act_kind,      // Wired from sched_unit.fire_payload[2*NUM_PINS+1:2*NUM_PINS] (0=DRIVE, 1=RELEASE, 2=SAMPLE)
    input  logic [NUM_PINS-1:0]   a_act_mask,      b_act_mask,      // Wired from sched_unit.fire_payload[2*NUM_PINS-1:NUM_PINS]
    input  logic [NUM_PINS-1:0]   a_act_value,     b_act_value,     // Wired from sched_unit.fire_payload[NUM_PINS-1:0]

    // Priority 2 (Middle): Serial Shifter Driver (from io_shift)
    input  logic                  a_pin_tx_en,     b_pin_tx_en,     // 1 = route io_shift.serial_out to pin_tx_sel
    input  logic [SEL_W-1:0]      a_pin_tx_sel,    b_pin_tx_sel,    // Target pin for serial_out
    input  logic                  a_pin_tx_bit,    b_pin_tx_bit,    // Wired from io_shift.serial_out

    // Priority 3 (Base): Direct Decoder / FSM Pin Write
    input  logic                  a_pin_dec_we,    b_pin_dec_we,    // Pulse on Tick 2 for direct pin write
    input  logic [NUM_PINS-1:0]   a_pin_dec_mask,  b_pin_dec_mask,  // Which pins to update
    input  logic [NUM_PINS-1:0]   a_pin_dec_val,   b_pin_dec_val,   // Target values from Decoder
    input  logic                  a_pin_oe_we,     b_pin_oe_we,     // Pulse on Tick 2 for output-enable write
    input  logic [NUM_PINS-1:0]   a_pin_oe_mask,   b_pin_oe_mask,   // Which pin directions to update
    input  logic [NUM_PINS-1:0]   a_pin_oe_val,    b_pin_oe_val     // Target output enables from Decoder (1=out, 0=in)
);

    localparam logic [1:0] OWN_NONE    = 2'd0;
    localparam logic [1:0] OWN_A       = 2'd1;
    localparam logic [1:0] OWN_B       = 2'd2;

    localparam logic [1:0] ACT_DRIVE   = 2'd0;
    localparam logic [1:0] ACT_RELEASE = 2'd1;

    // 1. 2-Flop Metastability Synchronizers
    logic [NUM_PINS-1:0] sync_stage1_q;
    logic [NUM_PINS-1:0] sync_stage2_q;

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sync_stage1_q <= '0;
            sync_stage2_q <= '0;
        end else begin
            sync_stage1_q <= pins_in;
            sync_stage2_q <= sync_stage1_q;
        end
    end

    assign pins_sync = sync_stage2_q;

    // Export 1-bit-per-pin ownership masks to Engine A and Engine B
    always_comb begin
        for (int i = 0; i < NUM_PINS; i++) begin
            own_mask_a[i] = (pin_owner[2*i +: 2] == OWN_A);
            own_mask_b[i] = (pin_owner[2*i +: 2] == OWN_B);
        end
    end

    // Helper function: applies 3-tier priority rules for whichever engine owns pin i
    function automatic logic [1:0] eval_pin (
        input logic       cur_out, cur_oe, active,
        input logic       dec_we,  dec_m,  dec_v,
        input logic       oe_we,   oe_m,   oe_v,
        input logic       tx_hit,  tx_bit,
        input logic       act_vld, act_m,  act_v,
        input logic [1:0] act_k
    );
        logic nxt_out, nxt_oe;
        nxt_out = cur_out;
        nxt_oe  = cur_oe;

        if (!active) return 2'b00; // Release immediately if stopped/halted/fault

        // Priority 3 (Base): Direct GPIO value & output enable
        if (dec_we && dec_m) nxt_out = dec_v;
        if (oe_we  && oe_m)  nxt_oe  = oe_v;

        // Priority 2 (Middle): Serial Shifter TX bit
        if (tx_hit) begin
            nxt_out = tx_bit;
            nxt_oe  = 1'b1;
        end

        // Priority 1 (Highest): Scheduled DRIVE or RELEASE
        if (act_vld && act_m) begin
            if (act_k == ACT_DRIVE) begin
                nxt_out = act_v;
                nxt_oe  = 1'b1;
            end else if (act_k == ACT_RELEASE) begin
                nxt_oe  = 1'b0;
            end
        end

        return {nxt_oe, nxt_out};
    endfunction

    // 2. Output Data & Enable Registers with Owner Mux + 3-Tier Priority Arbiter
    logic [NUM_PINS-1:0] out_reg_q, out_next;
    logic [NUM_PINS-1:0] oe_reg_q,  oe_next;

    always_comb begin
        for (int i = 0; i < NUM_PINS; i++) begin
            case (pin_owner[2*i +: 2])
                OWN_A: {oe_next[i], out_next[i]} = eval_pin(
                    out_reg_q[i], oe_reg_q[i], eng_a_active,
                    a_pin_dec_we, a_pin_dec_mask[i], a_pin_dec_val[i],
                    a_pin_oe_we,  a_pin_oe_mask[i],  a_pin_oe_val[i],
                    a_pin_tx_en && (a_pin_tx_sel == SEL_W'(i)), a_pin_tx_bit,
                    a_act_valid, a_act_mask[i], a_act_value[i], a_act_kind
                );

                OWN_B: {oe_next[i], out_next[i]} = eval_pin(
                    out_reg_q[i], oe_reg_q[i], eng_b_active,
                    b_pin_dec_we, b_pin_dec_mask[i], b_pin_dec_val[i],
                    b_pin_oe_we,  b_pin_oe_mask[i],  b_pin_oe_val[i],
                    b_pin_tx_en && (b_pin_tx_sel == SEL_W'(i)), b_pin_tx_bit,
                    b_act_valid, b_act_mask[i], b_act_value[i], b_act_kind
                );

                default: {oe_next[i], out_next[i]} = 2'b00;
            endcase
        end
    end

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            out_reg_q <= '0;
            oe_reg_q  <= '0;
        end else begin
            out_reg_q <= out_next;
            oe_reg_q  <= oe_next;
        end
    end

    // 3. Ownership & Open-Drain Pad Control (immediate release when owner stops/faults)
    always_comb begin
        for (int i = 0; i < NUM_PINS; i++) begin
            logic owner_active;
            owner_active = (pin_owner[2*i +: 2] == OWN_A) ? eng_a_active :
                           (pin_owner[2*i +: 2] == OWN_B) ? eng_b_active : 1'b0;

            if (!owner_active || !oe_reg_q[i]) begin
                pins_out[i] = 1'b0;
                pins_oe[i]  = 1'b0;
            end else if (od_mask[i]) begin
                pins_out[i] = 1'b0;
                pins_oe[i]  = ~out_reg_q[i];
            end else begin
                pins_out[i] = out_reg_q[i];
                pins_oe[i]  = 1'b1;
            end
        end
    end

endmodule

`default_nettype wire
