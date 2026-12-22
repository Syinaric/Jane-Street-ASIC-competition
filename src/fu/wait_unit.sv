/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module wait_unit #(
    parameter int NUM_PINS = 8,
    parameter int CNT_W    = 32  // Matches 32-bit timer/counter width
) (
    input  logic                clk,
    input  logic                rst_n,

    // Control from Decoder / FSM
    input  logic                start_wait,   // Pulse on Tick 2 to start waiting
    input  logic                abort_wait,   // Pulse to cancel active wait early
    input  logic [2:0]          wait_mode,    // Mode select

    // Counter & Timeout Inputs
    input  logic [CNT_W-1:0]    wait_ticks,   // 'n' for WAIT n (total instruction = 2 + n cycles)
    input  logic [CNT_W-1:0]    timeout_val,  // Max cycles before timeout (0 = disabled)

    // Read-Only Synchronized Pin Bus from pin_ctrl
    input  logic [NUM_PINS-1:0] pins_sync,    // Synchronized io-pin from pin_ctrl
    input  logic [NUM_PINS-1:0] wait_mask,    // Bitmask of pins to watch (1 = watch, 0 = ignore)
    input  logic [NUM_PINS-1:0] wait_val,     // Expected pin levels for MODE_WAITMASK

    // Status Outputs to Decoder / FSM
    output logic                wait_busy,    // 1 while stalling FSM
    output logic                wait_done,    // 1 on exact cycle wait completes
    output logic                wait_timeout  // 1 if timeout_val expired before condition met
);

    localparam logic [2:0] MODE_DELAY     = 3'd0, // Deterministic WAIT n (2 + n cycles)
                           MODE_WAITMASK  = 3'd1, // (pins_sync & wait_mask) == (wait_val & wait_mask)
                           MODE_EDGE_RISE = 3'd2, // Any masked pin rises (0 -> 1)
                           MODE_EDGE_FALL = 3'd3, // Any masked pin falls (1 -> 0)
                           MODE_EDGE_BOTH = 3'd4; // Any masked pin toggles (0 <-> 1)

    logic                active_q;
    logic [2:0]          mode_q;
    logic [CNT_W-1:0]    rem_cnt_q;
    logic [CNT_W-1:0]    to_cnt_q;
    logic                to_en_q;
    logic [NUM_PINS-1:0] mask_q;
    logic [NUM_PINS-1:0] val_q;
    logic [NUM_PINS-1:0] pins_prev_q;

    logic [2:0]          eff_mode;
    logic [NUM_PINS-1:0] eff_mask;
    logic [NUM_PINS-1:0] eff_val;

    logic [NUM_PINS-1:0] rise_vec;
    logic [NUM_PINS-1:0] fall_vec;
    logic                mask_match;
    logic                cond_met;
    logic                to_expired;

    assign eff_mode   = start_wait ? wait_mode : mode_q;
    assign eff_mask   = start_wait ? wait_mask : mask_q;
    assign eff_val    = start_wait ? wait_val  : val_q;

    assign rise_vec   = (~pins_prev_q) &   pins_sync;
    assign fall_vec   =   pins_prev_q  & (~pins_sync);
    assign mask_match = ((pins_sync & eff_mask) == (eff_val & eff_mask));

    always_comb begin
        unique case (eff_mode)
            MODE_DELAY:     cond_met = start_wait ? (wait_ticks == '0) : (rem_cnt_q == CNT_W'(1));
            MODE_WAITMASK:  cond_met = mask_match;
            MODE_EDGE_RISE: cond_met = |(rise_vec & eff_mask);
            MODE_EDGE_FALL: cond_met = |(fall_vec & eff_mask);
            MODE_EDGE_BOTH: cond_met = |((rise_vec | fall_vec) & eff_mask);
            default:        cond_met = 1'b1;
        endcase
    end

    assign to_expired   = active_q && to_en_q && (eff_mode != MODE_DELAY) && (to_cnt_q == CNT_W'(1));
    assign wait_done    = (start_wait || active_q) && (cond_met || to_expired);
    assign wait_timeout = (start_wait || active_q) && (!cond_met && to_expired);
    assign wait_busy    = (start_wait || active_q) && !wait_done;

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            active_q    <= 1'b0;
            mode_q      <= MODE_DELAY;
            rem_cnt_q   <= '0;
            to_cnt_q    <= '0;
            to_en_q     <= 1'b0;
            mask_q      <= '0;
            val_q       <= '0;
            pins_prev_q <= '0;
        end else begin
            pins_prev_q <= pins_sync;

            if (abort_wait) begin
                active_q <= 1'b0;
            end else if (start_wait) begin
                if (cond_met) begin
                    active_q <= 1'b0;
                end else begin
                    active_q  <= 1'b1;
                    mode_q    <= wait_mode;
                    rem_cnt_q <= wait_ticks;
                    to_cnt_q  <= timeout_val;
                    to_en_q   <= (timeout_val != '0);
                    mask_q    <= wait_mask;
                    val_q     <= wait_val;
                end
            end else if (active_q) begin
                if (cond_met || to_expired) begin
                    active_q <= 1'b0;
                end else begin
                    if (mode_q == MODE_DELAY) rem_cnt_q <= rem_cnt_q - CNT_W'(1);
                    if (to_en_q)                to_cnt_q  <= to_cnt_q  - CNT_W'(1);
                end
            end
        end
    end

endmodule

`default_nettype wire
