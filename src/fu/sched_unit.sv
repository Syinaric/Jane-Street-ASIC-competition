/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module sched_unit #(
    parameter int TIMER_W   = 32,             // 32-bit timer
    parameter int NUM_PINS  = 8,              // Adjust when pin architecture is finalized
    parameter int PAYLOAD_W = 2 * NUM_PINS,   // Automatically {mask[NUM_PINS-1:0], val[NUM_PINS-1:0]}
    parameter int DEPTH     = 4               // Event queue depth
) (
    input  logic                 clk,
    input  logic                 rst_n,

    // Time counter
    output logic [TIMER_W-1:0]   now_time,

    // Queue Control
    input  logic                 flush,        // Clear all pending scheduled events

    // Admission Request Interface (from Decoder / FSM on Tick 2)
    input  logic                 req_valid,    // Pulse on Tick 2 to schedule a new event
    input  logic [TIMER_W-1:0]   offset_ticks, // Relative ticks from Tick 2 until event fires
    input  logic [PAYLOAD_W-1:0] req_payload,  // {mask, val} delivered to pin_ctrl
    output logic                 admit_ok,     // 1 on req_valid cycle if event accepted
    output logic                 admit_err,    // 1 on req_valid cycle if queue full or offset == 0
    output logic                 queue_full,
    output logic                 queue_empty,

    // Firing Output Interface (connects directly to pin_ctrl)
    output logic                 fire_valid,   // 1-cycle strobe on exact target_time tick
    output logic [PAYLOAD_W-1:0] fire_payload  // {sched_mask, sched_val}
);

    localparam int ADDR_W = $clog2(DEPTH);

    logic [TIMER_W-1:0]   q_time    [0:DEPTH-1];
    logic [PAYLOAD_W-1:0] q_payload [0:DEPTH-1];
    logic [ADDR_W-1:0]    wr_ptr;
    logic [ADDR_W-1:0]    rd_ptr;
    logic [ADDR_W:0]      count;

    logic [TIMER_W-1:0]   cand_target;
    logic                 deadline_in_future;
    logic                 do_fire;
    logic                 do_push;

    assign cand_target        = now_time + offset_ticks;
    assign deadline_in_future = ($signed(cand_target - now_time) > 0);
    assign queue_full         = (count == (ADDR_W+1)'(DEPTH));
    assign queue_empty        = (count == '0);

    assign do_fire            = (!queue_empty) && (now_time == q_time[rd_ptr]);
    assign fire_valid         = do_fire;
    assign fire_payload       = q_payload[rd_ptr];

    assign admit_ok           = req_valid && deadline_in_future && (!queue_full || do_fire);
    assign admit_err          = req_valid && !admit_ok;
    assign do_push            = admit_ok;

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            now_time <= '0;
            wr_ptr   <= '0;
            rd_ptr   <= '0;
            count    <= '0;
        end else begin
            now_time <= now_time + TIMER_W'(1);

            if (flush) begin
                wr_ptr <= '0;
                rd_ptr <= '0;
                count  <= '0;
            end else begin
                if (do_push) begin
                    q_time[wr_ptr]    <= cand_target;
                    q_payload[wr_ptr] <= req_payload;
                    wr_ptr            <= wr_ptr + 1'b1;
                end

                if (do_fire) begin
                    rd_ptr <= rd_ptr + 1'b1;
                end

                case ({do_push, do_fire})
                    2'b10:   count <= count + 1'b1;
                    2'b01:   count <= count - 1'b1;
                    default: count <= count;
                endcase
            end
        end
    end

endmodule

`default_nettype wire
