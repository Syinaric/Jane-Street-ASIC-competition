/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module io_shift #(
    parameter int WIDTH = 16
) (
    input  logic             clk,
    input  logic             rst_n,

    // Independent TX / RX Bit-Order Configuration
    input  logic             osr_shift_dir, // 0 = MSB-first, 1 = LSB-first
    input  logic             isr_shift_dir, // 0 = MSB-first, 1 = LSB-first

    // Output Shift Register (OSR: Parallel -> Serial)
    input  logic             osr_load,      // Pulse to load data_in into OSR
    input  logic [4:0]       osr_load_cnt,  // Bits to shift out (1..16; 0 defaults to 16)
    input  logic             osr_shift,     // Pulse to shift 1 bit out
    input  logic [WIDTH-1:0] data_in,       // Parallel word from Register File or TX FIFO
    output logic             serial_out,    // Current serial bit driven to pin_ctrl
    output logic             osr_empty,     // 1 when all loaded bits have been shifted out
    output logic [4:0]       osr_cnt,       // Remaining bits in OSR (0..16)

    // Input Shift Register (ISR: Serial -> Parallel)
    input  logic             isr_clear,     // Pulse to reset ISR and bit counter to 0
    input  logic             isr_shift,     // Pulse to sample serial_in into ISR
    input  logic [4:0]       isr_thresh,    // Target bit count for isr_full flag (1..16)
    input  logic             serial_in,     // Synchronized serial bit from pin_ctrl
    output logic [WIDTH-1:0] data_out,      // Right-aligned parallel word to Register/RX FIFO
    output logic             isr_full,      // 1 when isr_cnt >= isr_thresh
    output logic [4:0]       isr_cnt        // Number of bits captured so far (0..16)
);

    logic [WIDTH-1:0] osr_reg;
    logic [WIDTH-1:0] isr_reg;
    logic [4:0]       lsb_align_shift;

    // Combinational Outputs & Auto-Alignment
    assign serial_out = osr_shift_dir ? osr_reg[0] : osr_reg[WIDTH-1];
    assign osr_empty  = (osr_cnt == 5'd0);

    // In LSB-first mode, right-align partial words (<16 bits) down to bit [0]
    assign lsb_align_shift = (isr_cnt >= 5'(WIDTH)) ? 5'd0 : (5'(WIDTH) - isr_cnt);
    assign data_out        = isr_shift_dir ? (isr_reg >> lsb_align_shift) : isr_reg;

    assign isr_full        = (isr_thresh != 5'd0) && (isr_cnt >= isr_thresh);

    // Output Shift Register (OSR) Sequential Logic
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            osr_reg <= '0;
            osr_cnt <= 5'd0;
        end else if (osr_load) begin
            osr_reg <= data_in;
            osr_cnt <= (osr_load_cnt == 5'd0) ? 5'(WIDTH) : osr_load_cnt;
        end else if (osr_shift && !osr_empty) begin
            if (osr_shift_dir) begin
                osr_reg <= {1'b0, osr_reg[WIDTH-1:1]}; // LSB-first
            end else begin
                osr_reg <= {osr_reg[WIDTH-2:0], 1'b0}; // MSB-first
            end
            osr_cnt <= osr_cnt - 5'd1;
        end
    end

    // Input Shift Register (ISR) Sequential Logic
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            isr_reg <= '0;
            isr_cnt <= 5'd0;
        end else if (isr_clear) begin
            isr_reg <= '0;
            isr_cnt <= 5'd0;
        end else if (isr_shift && (isr_cnt < 5'(WIDTH))) begin
            if (isr_shift_dir) begin
                isr_reg <= {serial_in, isr_reg[WIDTH-1:1]}; // LSB-first
            end else begin
                isr_reg <= {isr_reg[WIDTH-2:0], serial_in}; // MSB-first
            end
            isr_cnt <= isr_cnt + 5'd1;
        end
    end

endmodule

`default_nettype wire
