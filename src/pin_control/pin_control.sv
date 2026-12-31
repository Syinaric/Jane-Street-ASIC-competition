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

    // Physical Pad Interface (connects to Tiny Tapeout uio_in/out/oe or expanded pin bus)
    input  logic [NUM_PINS-1:0] pins_in,
    output logic [NUM_PINS-1:0] pins_out,
    output logic [NUM_PINS-1:0] pins_oe,

    // Synchronized Input Outputs (to wait_unit, Decoder SAMPLE, and io_shift)
    output logic [NUM_PINS-1:0] pins_sync,     // 2-flop synchronized pins_in
    input  logic [SEL_W-1:0]    rx_pin_sel,    // Selects which pin feeds io_shift.serial_in
    output logic                serial_in,     // Selected pin routed to io_shift.serial_in

    // Pin Ownership & Electrical Mode Configuration
    input  logic [NUM_PINS-1:0] out_en_mask,   // 1 = pin owned as output, 0 = input (Hi-Z)
    input  logic [NUM_PINS-1:0] od_mask,       // 1 = open-drain mode (I2C), 0 = push-pull

    // Priority 1 (Highest): Scheduled Event Driver (from sched_unit.fire_payload)
    input  logic                sched_we,      // Wired from sched_unit.fire_valid
    input  logic [NUM_PINS-1:0] sched_mask,    // Wired from sched_unit.fire_payload[2*NUM_PINS-1:NUM_PINS]
    input  logic [NUM_PINS-1:0] sched_val,     // Wired from sched_unit.fire_payload[NUM_PINS-1:0]

    // Priority 2 (Middle): Serial Shifter Driver (from io_shift)
    input  logic                tx_pin_en,     // 1 = route io_shift.serial_out to tx_pin_sel
    input  logic [SEL_W-1:0]    tx_pin_sel,    // Target pin for serial_out
    input  logic                serial_out,    // Wired from io_shift.serial_out

    // Priority 3 (Base): Direct Decoder / FSM Pin Write
    input  logic                dec_we,        // Pulse on Tick 2 for direct pin write
    input  logic [NUM_PINS-1:0] dec_mask,      // Which pins to update
    input  logic [NUM_PINS-1:0] dec_val        // Target values from Decoder
);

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
    assign serial_in = sync_stage2_q[rx_pin_sel];

    // 2. Output Data Register with Deterministic 3-Tier Priority Arbiter
    logic [NUM_PINS-1:0] out_reg_q;
    logic [NUM_PINS-1:0] out_next;

    always_comb begin
        out_next = out_reg_q;

        if (dec_we) begin
            out_next = (out_next & ~dec_mask) | (dec_val & dec_mask);
        end

        if (tx_pin_en) begin
            out_next[tx_pin_sel] = serial_out;
        end

        if (sched_we) begin
            out_next = (out_next & ~sched_mask) | (sched_val & sched_mask);
        end
    end

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            out_reg_q <= '0;
        end else begin
            out_reg_q <= out_next;
        end
    end

    // 3. Ownership & Open-Drain Pad Control
    always_comb begin
        for (int i = 0; i < NUM_PINS; i++) begin
            if (!out_en_mask[i]) begin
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
