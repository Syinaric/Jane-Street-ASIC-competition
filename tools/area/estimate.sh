#!/usr/bin/env bash
# Early area estimate: synthesize one engine and a program memory to IHP
# SG13G2 standard cells with Yosys and print the cell area. Pre-placement
# numbers: hardening adds buffers and needs routing room.
#
# Usage: tools/area/estimate.sh [program_words]     (default 32)
# Needs yosys, curl and src/fu from #2.
set -euo pipefail
cd "$(dirname "$0")/../.."
WORDS=${1:-32}
WORK=$(mktemp -d)
LIB=${SG13G2_LIB:-$WORK/sg13g2_stdcell_typ_1p20V_25C.lib}
if [ ! -f "$LIB" ]; then
  curl -sSfL -o "$LIB" \
    https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/main/ihp-sg13g2/libs.ref/sg13g2_stdcell/lib/sg13g2_stdcell_typ_1p20V_25C.lib
fi

# The flow reads SystemVerilog with slang; Yosys's built-in reader does not
# accept 'return' in a function, so this script rewrites that one line.
sed 's/return (s == 4.d0) ? 4.d0 : (s - 4.d1);/bit_idx_safe = (s == 4'"'"'d0) ? 4'"'"'d0 : (s - 4'"'"'d1);/' \
  src/fu/alu.sv > "$WORK/alu.sv"

cat > "$WORK/imem.sv" <<EOF
module imem (input clk, input we, input [7:0] waddr, input [31:0] wdata,
             input ren, input [7:0] raddr, output reg [31:0] rdata);
  reg [31:0] m [$WORDS];
  always @(posedge clk) begin if (we) m[waddr] <= wdata; if (ren) rdata <= m[raddr]; end
endmodule
EOF

map="dfflibmap -liberty $LIB; abc -liberty $LIB; opt_clean"
yosys -q -p "read_verilog -sv src/engine/pemu_pkg.sv src/engine/pemu_decode.sv $WORK/alu.sv \
  src/fu/wait_unit.sv src/fu/sched_unit.sv src/fu/fifo.sv src/engine/pemu_engine.sv;
  hierarchy -check -top pemu_engine; synth -top pemu_engine -flatten; $map;
  tee -q -o $WORK/engine.txt stat -liberty $LIB"
yosys -q -p "read_verilog -sv $WORK/imem.sv; synth -top imem -flatten; memory_map; opt; $map;
  tee -q -o $WORK/imem.txt stat -liberty $LIB"

engine=$(awk '/Chip area/ {print $NF}' "$WORK/engine.txt")
imem=$(awk '/Chip area/ {print $NF}' "$WORK/imem.txt")
flops=$(awk '/sg13g2_dfrbpq_1/ {print $2}' "$WORK/engine.txt")
printf "one engine:              %10.0f um^2  (%s flip-flops)\n" "$engine" "$flops"
printf "program memory %3d words:%10.0f um^2\n" "$WORDS" "$imem"
printf "two engines + memories:  %10.0f um^2\n" "$(echo "2*($engine+$imem)" | bc)"
rm -rf "$WORK"
