/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module fifo #(
    parameter int WIDTH = 16,
    parameter int DEPTH = 8
) (
    input  logic                    clk,
    input  logic                    rst_n,
    input  logic                    flush,    // Synchronous clear
    input  logic                    push,     // Write enable (ignored if full && !pop)
    input  logic [WIDTH-1:0]        data_in,
    input  logic                    pop,      // Read acknowledge (advances read pointer)
    output logic [WIDTH-1:0]        data_out, // Head of queue (First-Word Fall-Through)
    output logic                    full,
    output logic                    empty,
    output logic [$clog2(DEPTH):0]  count     // Current occupancy (0..DEPTH)
);

    localparam int ADDR_W = $clog2(DEPTH);

    logic [WIDTH-1:0]  mem [0:DEPTH-1];
    logic [ADDR_W-1:0] wr_ptr;
    logic [ADDR_W-1:0] rd_ptr;
    logic              do_push;
    logic              do_pop;

    assign full     = (count == (ADDR_W+1)'(DEPTH));
    assign empty    = (count == '0);
    assign data_out = mem[rd_ptr]; // Zero-latency read output

    // Allow simultaneous push & pop even when full
    assign do_push  = push && (!full || pop);
    assign do_pop   = pop  && !empty;

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wr_ptr <= '0;
            rd_ptr <= '0;
            count  <= '0;
        end else if (flush) begin
            wr_ptr <= '0;
            rd_ptr <= '0;
            count  <= '0;
        end else begin
            if (do_push) begin
                mem[wr_ptr] <= data_in;
                wr_ptr      <= wr_ptr + 1'b1;
            end
            if (do_pop) begin
                rd_ptr      <= rd_ptr + 1'b1;
            end
            case ({do_push, do_pop})
                2'b10:   count <= count + 1'b1;
                2'b01:   count <= count - 1'b1;
                default: count <= count; // Both or neither: count unchanged
            endcase
        end
    end

endmodule

`default_nettype wire
