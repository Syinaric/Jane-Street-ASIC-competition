// Instruction decoder: splits a 32-bit word into fields and decides whether
// the engine may execute it (docs/architecture/isa.md). Purely combinational.
// Reserved opcodes, nonzero unused fields and unsupported option
// combinations are illegal, so the engine faults ILLEGAL before any side
// effect. Checked against the independent reference model by
// test/unit/test_decode.py on every opcode/register/option combination.
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module pemu_decode (
    input  wire [31:0] instr,
    output wire [4:0]  opcode,
    output wire [1:0]  rd,
    output wire [1:0]  ra,
    output wire [6:0]  opt,
    output wire [15:0] imm,
    output reg         legal
);
  assign opcode = instr[31:27];
  assign rd     = instr[26:25];
  assign ra     = instr[24:23];
  assign opt    = instr[22:16];
  assign imm    = instr[15:0];

  wire no_rd  = (rd == 2'd0);
  wire no_ra  = (ra == 2'd0);
  wire no_opt = (opt == 7'd0);
  wire no_imm = (imm == 16'd0);
  wire [1:0] mode = opt[1:0];

  always @* begin
    case (opcode)
      pemu_pkg::OP_HALT,
      pemu_pkg::OP_BARRIER: legal = no_rd && no_ra && no_opt && no_imm;
      pemu_pkg::OP_LDI:     legal = no_ra && no_opt;
      pemu_pkg::OP_MOV:     legal = (opt[6:2] == 5'd0) && no_imm &&
                                    (mode == 2'd1 ? no_rd : (mode[1] ? no_ra : 1'b1));
      pemu_pkg::OP_ALU:     legal = (opt[5:4] == 2'd0) &&
                                    (opt[3:2] == 2'b11 ? (no_ra && no_imm && !opt[6])   // BREV BSWAP POPC CLZ
                                                       : (opt[6] ? no_ra : no_imm));
      pemu_pkg::OP_LD8,
      pemu_pkg::OP_ST8:     legal = no_opt;
      pemu_pkg::OP_GPIO:    legal = no_rd && no_ra && (opt[6:1] == 6'd0);
      pemu_pkg::OP_SAMPLE:  legal = no_ra && (opt[6:1] == 6'd0) &&
                                    (opt[0] ? no_imm : (imm[15:8] == 8'd0));
      pemu_pkg::OP_SHIFT:   legal = no_rd && no_ra &&
                                    (opt[6] ? (opt == 7'h40 && no_imm)
                                            : (opt[5:3] == 3'd0 && mode != 2'd0 && imm[15:6] == 10'd0));
      pemu_pkg::OP_BRANCH:  legal = no_rd && no_ra && (opt[6:3] == 4'd0) &&
                                    ((opt[2:0] == pemu_pkg::BR_PIN1 || opt[2:0] == pemu_pkg::BR_PIN0) ? imm[15:11] == 5'd0 :
                                     (opt[2:0] == pemu_pkg::BR_EVENT) ? imm[15:9] == 7'd0 : imm[15:8] == 8'd0);
      pemu_pkg::OP_LOOP:    legal = no_ra && no_opt && (imm[15:8] == 8'd0);
      pemu_pkg::OP_PULL:    legal = no_ra && no_imm && (opt & ~7'b0000101) == 7'd0 &&
                                    (opt[0] ? no_rd : !opt[2]);
      pemu_pkg::OP_PUSH:    legal = no_ra && no_imm && (opt[6:1] == 6'd0) && (opt[0] ? no_rd : 1'b1);
      pemu_pkg::OP_WAIT:    legal = no_rd && no_ra && no_opt;
      pemu_pkg::OP_WAITPIN: legal = no_rd && no_ra && (opt[6:3] == 4'd0) && (imm[15:3] == 13'd0);
      pemu_pkg::OP_TIME:    legal = !rd[0] && no_ra && no_opt && no_imm;
      pemu_pkg::OP_ANCHOR:  legal = (opt[6:2] == 5'd0) && mode != 2'd3 && no_ra &&
                                    (mode == pemu_pkg::ANC_NOW     ? (no_rd && no_imm) :
                                     mode == pemu_pkg::ANC_ADD_IMM ? no_rd : (!rd[0] && no_imm));
      pemu_pkg::OP_SCHED:   legal = (opt[6:2] == 5'd0) && mode != 2'd3 && no_ra;
      pemu_pkg::OP_EVENT:   legal = (opt[6:2] == 5'd0) && mode != 2'd3 && no_ra && (imm[15:1] == 15'd0) &&
                                    (mode == pemu_pkg::EVT_OBSERVE ? 1'b1 : no_rd);
      pemu_pkg::OP_MARK:    legal = no_rd && no_ra && no_opt && (imm[15:8] == 8'd0);
      default:              legal = 1'b0;           // 21..31 reserved
    endcase
  end
endmodule
