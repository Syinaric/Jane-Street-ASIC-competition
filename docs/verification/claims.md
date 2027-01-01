# Implementation and evidence ledger

Snapshot at research-pack publication, November 29, 2026.

| Claim | Current state | Evidence required to promote |
|---|---|---|
| Repository and top-level identity exist | Observed | Source commit f16533d4b1004a404522c082aceeca90d1076a5f |
| Synthesizable behavior is a template adder | Observed in src/project.sv | Change only when new RTL and its tests are committed |
| Current test checks 20 + 30 = 50 | Observed in test/test.py | Published run record to claim it passed |
| Physical settings request 40 MHz (25 ns) | Observed configuration | Routed timing to claim an operating speed |
| Two PIO engines | Specified | Per-engine and integrated RTL tests |
| SRAM-backed programmable images | Specified | Macro integration, load/readback and valid-image tests |
| Stateful I2C target | Specified | Independent pin-level transactions and bench |
| Timed action correctness | Specified | Boundary regression and completed formal tasks |
| Coarse capture | Specified | Ordered records, overflow and phase tests |
| Dual-edge timestamps | Experiment planned | Correct pipeline, timing closure and independent error measurement |
| TDC | Feasibility study planned | Physical candidate, calibration and explicitly scoped performance evidence |
| UART/SPI/I2C firmware | Profiles specified | Image, source, independent peers and results |
| Failure reduction | Specified | Known injected failure reduced and replayed |
| SPI automated debugging workflow | Proposed addition, November 29 | Independent target, qualified oracle, bounded search and reduced replay |
| Faulty/fixed physical benchmark comparison | Proposed | Same reduced stimulus fails disclosed faulty target and passes corrected target |
| 9–13 ns output sweep | Unsupported by current architecture | Separately qualified fine stimulus generation and independent timing measurement |
| Existing-driver defect found | Unestablished | Reproduction, contract reference and independent confirmation |
| FPGA operation | Pending equipment and implementation | Exact bitstream, board, wiring and measured traces |
| Core physical layout | Pending implementation | Passing official flow and precheck |
| Gate-level behavior | Pending implementation | Exact candidate netlist and matching PDK models |
| Competition submission | Pending final package/form | Submission receipt or confirmation record |
| Fabricated-silicon performance | Future | Measurements on fabricated devices |

Evidence labels are specification, software model, RTL simulation, formal, synthesized estimate, routed estimate, FPGA measurement or silicon measurement. Each reported metric states its label and tested revision. Calibration on an FPGA is evidence for that FPGA implementation.

A claim record contains owner role, source revision, configuration, protocol profile, fixture/calibration identity, command, results path, outcome, limitations and next action. Proposed paths in this pack describe where future artifacts should be stored.

The competitor survey consists of README screening plus selected deeper source/document inspection. Competitor tests were not rerun. A repository's self-reported result is attributed as such. Search coverage excludes private entries and can miss public work.

The nominal hardware target is an engineering starting point. Successful routing, cell count, timing closure and actual measurement remain open work. The documentation establishes team interfaces and a verification plan.
