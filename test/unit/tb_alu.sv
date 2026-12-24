// Self-checking ALU testbench. Reads "op a b result z lt" lines from
// vectors.txt (lt = 2 when the operation does not define LT) and compares
// src/fu/alu.sv against them, using the engine's view of the flags:
// Z = flag_z, and after CMP, LT = !flag_c.
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module tb_alu;
  logic [3:0]  op, op_f;
  logic [15:0] a, b, a_f, b_f, y, want_y;
  logic        z, c, n, v;
  integer      fd, want_z, want_lt, count, bad;

  alu dut (.alu_op(op), .op_a(a), .op_b(b), .result(y), .flag_z(z), .flag_c(c), .flag_n(n), .flag_v(v));

  initial begin
    fd = $fopen("vectors.txt", "r");
    count = 0; bad = 0;
    // Read into temporaries, then assign, so every simulator sees the inputs change.
    while ($fscanf(fd, "%h %h %h %h %d %d\n", op_f, a_f, b_f, want_y, want_z, want_lt) == 6) begin
      op = op_f; a = a_f; b = b_f;
      #1;
      count = count + 1;
      if (y !== want_y || z !== want_z[0] || (want_lt != 2 && !c !== want_lt[0])) begin
        bad = bad + 1;
        if (bad <= 10)
          $display("MISMATCH op=%h a=%h b=%h: rtl %h z=%b c=%b, model %h z=%0d lt=%0d",
                   op, a, b, y, z, c, want_y, want_z, want_lt);
      end
    end
    $display("CHECKED %0d vectors, %0d mismatches", count, bad);
    $finish;
  end
endmodule
