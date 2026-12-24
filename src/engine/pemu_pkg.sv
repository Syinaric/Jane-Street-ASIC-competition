// Shared constants for the protocol emulator, execution contract version 0.1.
// Names follow docs/architecture/isa.md and pins-and-reset.md exactly.
// SPDX-License-Identifier: Apache-2.0

`default_nettype none

package pemu_pkg;

  // ---- widths ------------------------------------------------------------
  localparam int REG_W      = 16;   // R0..R3
  localparam int TIME_W     = 32;   // engine view of the timebase
  localparam int PC_W       = 8;    // 256-word program
  localparam int PROG_WORDS = 256;
  localparam int DMEM_BYTES = 64;
  localparam int FIFO_DEPTH = 16;
  localparam int NUM_PINS   = 8;    // uio[7:0]
  localparam int PIN_SEL_W  = 3;
  localparam int MIN_LEAD   = 4;    // scheduled-action minimum lead, cycles

  // ---- instruction fields: opcode[31:27] rd[26:25] ra[24:23] opt[22:16] imm[15:0]
  localparam int F_OP_HI  = 31, F_OP_LO  = 27;
  localparam int F_RD_HI  = 26, F_RD_LO  = 25;
  localparam int F_RA_HI  = 24, F_RA_LO  = 23;
  localparam int F_OPT_HI = 22, F_OPT_LO = 16;

  // ---- opcodes ------------------------------------------------------------
  localparam logic [4:0] OP_HALT    = 5'd0,  OP_LDI    = 5'd1,  OP_MOV     = 5'd2,
                         OP_ALU     = 5'd3,  OP_LD8    = 5'd4,  OP_ST8     = 5'd5,
                         OP_GPIO    = 5'd6,  OP_SAMPLE = 5'd7,  OP_SHIFT   = 5'd8,
                         OP_BRANCH  = 5'd9,  OP_LOOP   = 5'd10, OP_PULL    = 5'd11,
                         OP_PUSH    = 5'd12, OP_WAIT   = 5'd13, OP_WAITPIN = 5'd14,
                         OP_TIME    = 5'd15, OP_ANCHOR = 5'd16, OP_SCHED   = 5'd17,
                         OP_EVENT   = 5'd18, OP_BARRIER= 5'd19, OP_MARK    = 5'd20;
  // 21..31 reserved: ILLEGAL

  // ---- ALU operations (opt[3:0]), the src/fu/alu.sv opcode map -------------
  localparam logic [3:0] ALU_ADD  = 4'h0, ALU_SUB  = 4'h1, ALU_CMP   = 4'h2, ALU_AND  = 4'h3,
                         ALU_OR   = 4'h4, ALU_XOR  = 4'h5, ALU_ANDN  = 4'h6, ALU_SHL  = 4'h7,
                         ALU_SHR  = 4'h8, ALU_ASR  = 4'h9, ALU_ROL   = 4'hA, ALU_ROR  = 4'hB,
                         ALU_BREV = 4'hC, ALU_BSWAP= 4'hD, ALU_POPC  = 4'hE, ALU_CLZ  = 4'hF;
  // BREV, BSWAP, POPC and CLZ (opt[3:2] == 2'b11) read R[rd] only.

  // ---- wait_unit modes (src/fu/wait_unit.sv) --------------------------------
  localparam logic [2:0] WU_DELAY = 3'd0, WU_LEVEL = 3'd1, WU_RISE = 3'd2, WU_FALL = 3'd3;

  // ---- BRANCH conditions (opt[2:0]) ---------------------------------------
  localparam logic [2:0] BR_ALWAYS = 3'd0, BR_Z = 3'd1, BR_NZ = 3'd2, BR_LT = 3'd3,
                         BR_GE = 3'd4, BR_PIN1 = 3'd5, BR_PIN0 = 3'd6, BR_EVENT = 3'd7;

  // ---- WAITPIN conditions (opt[1:0]) --------------------------------------
  localparam logic [1:0] WP_LOW = 2'd0, WP_HIGH = 2'd1, WP_RISE = 2'd2, WP_FALL = 2'd3;

  // ---- ANCHOR modes, SCHED kinds, EVENT operations (opt[1:0]) -------------
  localparam logic [1:0] ANC_NOW = 2'd0, ANC_ADD_IMM = 2'd1, ANC_FROM_PAIR = 2'd2;
  localparam logic [1:0] ACT_DRIVE = 2'd0, ACT_RELEASE = 2'd1, ACT_SAMPLE = 2'd2;
  localparam logic [1:0] EVT_POST = 2'd0, EVT_OBSERVE = 2'd1, EVT_TAKE = 2'd2;

  // ---- engine states --------------------------------------------------------
  localparam logic [1:0] ST_STOPPED = 2'd0, ST_FETCH = 2'd1, ST_EXEC = 2'd2, ST_FAULT = 2'd3;

  // ---- fault codes (pins-and-reset.md) -------------------------------------
  localparam logic [3:0] FAULT_NONE             = 4'd0,
                         FAULT_ILLEGAL          = 4'd1,
                         FAULT_PC_RANGE         = 4'd2,
                         FAULT_DATA_RANGE       = 4'd3,
                         FAULT_PIN_OWNERSHIP    = 4'd4,
                         FAULT_ACTION_LATE      = 4'd5,
                         FAULT_ACTION_ORDER     = 4'd6,
                         FAULT_ACTION_COLLISION = 4'd7,
                         FAULT_SAMPLE_BUSY      = 4'd8,
                         FAULT_WAIT_TIMEOUT     = 4'd9,
                         FAULT_EMERGENCY_STOP   = 4'd10,
                         FAULT_EXECUTION_GUARD  = 4'd11,
                         FAULT_INTERNAL_QUEUE   = 4'd12;

endpackage
