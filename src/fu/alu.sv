/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module alu #(
    parameter int WIDTH = 16
) (
    input  logic [3:0]         alu_op, // 4-bit opcode from Decoder
    input  logic [WIDTH-1:0]   op_a,   // 16-bit primary operand
    input  logic [WIDTH-1:0]   op_b,   // 16-bit secondary operand / mask / shift amount
    output logic [WIDTH-1:0]   result, // 16-bit ALU output to Register File
    output logic               flag_z, // Zero: 1 when result (or CMP diff) == 0
    output logic               flag_c, // Carry / Borrow / Shifted-out bit / Odd Parity
    output logic               flag_n, // Negative: MSB (sign bit) of result (or CMP diff)
    output logic               flag_v  // Overflow: signed two's-complement overflow
);

    // 4-Bit Opcode Map (16 Full-Width Operations)
    localparam logic [3:0]
        // Arithmetic & Comparison
        OP_ADD   = 4'h0, // result = op_a + op_b (updates Z, C, N, V)
        OP_SUB   = 4'h1, // result = op_a - op_b (updates Z, C, N, V; C=1 means no borrow)
        OP_CMP   = 4'h2, // Computes op_a - op_b to set flags; passes op_a through

        // Full-Word Bitwise Mask Logic
        OP_AND   = 4'h3, // Mask Keep / Test:  result = op_a & op_b
        OP_OR    = 4'h4, // Mask Set:          result = op_a | op_b
        OP_XOR   = 4'h5, // Mask Flip / Diff:  result = op_a ^ op_b
        OP_ANDN  = 4'h6, // Mask Clear:        result = op_a & ~op_b

        // Barrel Shifter & Circular Rotates (amount = op_b[3:0], 0..15)
        OP_SHL   = 4'h7, // Logical Shift Left:  shifts 0s into LSB; C = last bit shifted out
        OP_SHR   = 4'h8, // Logical Shift Right: shifts 0s into MSB; C = last bit shifted out
        OP_ASR   = 4'h9, // Arithmetic Shift Right: copies sign bit (op_a[15]) into MSB
        OP_ROL   = 4'hA, // Rotate Left:  circular 16-bit shift left
        OP_ROR   = 4'hB, // Rotate Right: circular 16-bit shift right

        // Bit-Order & Parity Operations
        OP_BREV  = 4'hC, // Bit-Reverse: mirrors all 16 bits (MSB <-> LSB) for bit-order conversion
        OP_BSWAP = 4'hD, // Byte-Swap:   swaps upper & lower bytes ({op_a[7:0], op_a[15:8]})
        OP_POPC  = 4'hE, // Popcount:    counts number of '1's in op_a; C = odd parity bit
        OP_CLZ   = 4'hF; // Count Leading Zeros: finds highest set bit (0..16)

    // Internal helper signals
    logic [WIDTH:0]   arith_ext; // 17-bit math result so bit [16] captures carry/borrow
    logic [3:0]       shamt;     // Lower 4 bits of op_b select shift/rotate amount (0..15)
    logic [WIDTH-1:0] bit_rev;   // Bit-reversed version of op_a
    logic [4:0]       ones_cnt;  // 5-bit count (0..16) of '1' bits in op_a
    logic [4:0]       clz_cnt;   // 5-bit count (0..16) of leading '0' bits in op_a

    assign shamt = op_b[3:0];

    // Helper to keep bit index in bounds when shamt == 0
    function automatic logic [3:0] bit_idx_safe(input logic [3:0] s);
        return (s == 4'd0) ? 4'd0 : (s - 4'd1);
    endfunction

    // Pre-compute bit-reversal, population count, and leading-zero count combinationally
    always_comb begin
        ones_cnt = '0;
        clz_cnt  = 5'(WIDTH);
        for (int i = 0; i < WIDTH; i++) begin
            bit_rev[i] = op_a[WIDTH - 1 - i];
            ones_cnt   = ones_cnt + 5'(op_a[i]);
            if (op_a[i]) begin
                clz_cnt = 5'(WIDTH - 1 - i);
            end
        end
    end

    // Main combinational ALU datapath
    always_comb begin
        result    = '0;
        arith_ext = '0;
        flag_c    = 1'b0;
        flag_v    = 1'b0;

        unique case (alu_op)
            OP_ADD: begin
                arith_ext = {1'b0, op_a} + {1'b0, op_b};
                result    = arith_ext[WIDTH-1:0];
                flag_c    = arith_ext[WIDTH]; // 1 if unsigned addition overflowed > 65535
                flag_v    = (op_a[WIDTH-1] == op_b[WIDTH-1]) && 
                            (result[WIDTH-1] != op_a[WIDTH-1]);
            end

            OP_SUB,
            OP_CMP: begin
                arith_ext = {1'b0, op_a} - {1'b0, op_b};
                // CMP preserves op_a on result bus; SUB outputs the difference
                result    = (alu_op == OP_CMP) ? op_a : arith_ext[WIDTH-1:0];
                flag_c    = ~arith_ext[WIDTH]; // 1 = no borrow (unsigned op_a >= op_b)
                flag_v    = (op_a[WIDTH-1] != op_b[WIDTH-1]) && 
                            (arith_ext[WIDTH-1] != op_a[WIDTH-1]);
            end

            OP_AND:   result = op_a & op_b;
            OP_OR:    result = op_a | op_b;
            OP_XOR:   result = op_a ^ op_b;
            OP_ANDN:  result = op_a & ~op_b;

            OP_SHL: begin
                result = op_a << shamt;
                flag_c = (shamt != 0) ? op_a[WIDTH - shamt] : 1'b0;
            end

            OP_SHR: begin
                result = op_a >> shamt;
                flag_c = (shamt != 0) ? op_a[bit_idx_safe(shamt)] : 1'b0;
            end

            OP_ASR: begin
                result = $signed(op_a) >>> shamt;
                flag_c = (shamt != 0) ? op_a[bit_idx_safe(shamt)] : 1'b0;
            end

            OP_ROL:   result = (shamt == 0) ? op_a : ((op_a << shamt) | (op_a >> (5'(WIDTH) - {1'b0, shamt})));
            OP_ROR:   result = (shamt == 0) ? op_a : ((op_a >> shamt) | (op_a << (5'(WIDTH) - {1'b0, shamt})));

            OP_BREV:  result = bit_rev;
            OP_BSWAP: result = {op_a[7:0], op_a[15:8]};

            OP_POPC: begin
                result = {{(WIDTH-5){1'b0}}, ones_cnt}; // Total count of 1s (0..16)
                flag_c = ones_cnt[0];                   // LSB of count = 1 if odd number of 1s
            end

            OP_CLZ:   result = {{(WIDTH-5){1'b0}}, clz_cnt};
        endcase

        // Zero and Negative flags
        // For CMP, evaluate the subtraction difference rather than the passed-through op_a
        if (alu_op == OP_CMP) begin
            flag_z = (arith_ext[WIDTH-1:0] == '0);
            flag_n = arith_ext[WIDTH-1];
        end else begin
            flag_z = (result == '0);
            flag_n = result[WIDTH-1];
        end
    end

endmodule

`default_nettype wire