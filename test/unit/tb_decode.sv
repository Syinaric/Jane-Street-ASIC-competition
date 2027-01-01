// Self-checking decoder testbench: reads "word expected_legal" vectors
// generated from the reference model and reports every mismatch.
`default_nettype none
`timescale 1ns / 1ps
module tb_decode;
  reg  [31:0] instr;
  wire [4:0]  opcode;
  wire [1:0]  rd, ra;
  wire [6:0]  opt;
  wire [15:0] imm;
  wire        legal;
  pemu_decode dut (.instr(instr), .opcode(opcode), .rd(rd), .ra(ra), .opt(opt), .imm(imm), .legal(legal));

  integer fd, n, errors, count;
  reg [31:0] word;
  reg expected;
  initial begin
    errors = 0; count = 0;
    fd = $fopen("vectors.txt", "r");
    if (fd == 0) begin $display("FAIL cannot open vectors.txt"); $finish; end
    while (!$feof(fd)) begin
      n = $fscanf(fd, "%h %b\n", word, expected);
      if (n == 2) begin
        instr = word; #1;
        count = count + 1;
        if (legal !== expected || {opcode, rd, ra, opt, imm} !== word) begin
          if (errors < 20) $display("MISMATCH word=%08h legal=%b expected=%b", word, legal, expected);
          errors = errors + 1;
        end
      end
    end
    $fclose(fd);
    $display("CHECKED %0d vectors, %0d mismatches", count, errors);
    $finish;
  end
endmodule
