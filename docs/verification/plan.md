# Verification and acceptance plan

The verification target is that the submitted implementation follows the machine contract, its firmware follows the declared protocol profile, and its experiment results remain valid under the documented physical and sampling assumptions. Each layer answers a different question.

| Layer | Method | Required evidence |
|---|---|---|
| Contract | Trace examples and state-transition review | Unambiguous timing, ownership, reset and error behavior |
| Software | Unit and property tests | Assembler encoding, host frame codec, reducer and calibration checks |
| Core | Independent model versus RTL | Per-cycle state and pin comparison with random programs |
| Protocol | Independent external peers | Wire data, framing, timing and recovery |
| Formal | Safety assertions and reachability covers | Passing task logs, assumptions and scope |
| Test effectiveness | Deliberate RTL/firmware defects | Named assertion failures for relevant mutants |
| Gate level | Exact final netlist with PDK models | Functional and timing-annotated results where supported |
| Physical | Timing, connectivity and official precheck | Versioned flow logs and layout artifacts |
| Bench | Independent devices and external capture | Measured behavior with wiring and build identifiers |

Ordinary core tests cover all opcodes/options, register values, branch boundaries, zero loops, image lengths 1 and 256, illegal encodings, uninitialized programs, data bounds, queue boundaries and concurrent host/engine transfers. Add counterexamples to the permanent regression as bugs are fixed.

Random programs must terminate or have a bounded observation interval. Seeds and generated binaries are preserved. Check state on settled simulator phases. After a rising-edge trigger, use the simulator's end-of-step observation phase before asserting registered outputs. Drive asynchronous peers away from testbench races and also sweep their relative phase. [cocotb timing model](https://docs.cocotb.org/en/v2.0.0/timing_model.html)

Scheduled-action tests cover minimum lead minus one, exact minimum, full queue, out-of-order deadlines, simultaneous operations, cancellation on every queue position and rollover. The formal model treats program words and host requests as unconstrained within the declared interface assumptions.

Pin properties include ownership exclusivity, open-drain never driving one, release under reset/deselection/fault, and no side effects from invalid operations. Queue properties include occupancy bounds, byte ordering, atomic batched host access and retry idempotence. Image-valid cannot assert before length and CRC validation complete.

The event-timing property must connect admission, storage and actual output update. A proof that a comparator equals a counter is insufficient. Also prove that reset/STOP cancels future actions, that sample results do not silently overwrite, and that an engine's execution cannot modify the other engine's state except through documented flags.

Formal proof outcomes are PASS, FAIL, UNKNOWN, TIMEOUT or ERROR. A bounded pass records depth. An unbounded claim needs a completed induction/PDR-style proof with assumptions listed. Use covers for meaningful accepted schedules and faults so an impossible environment does not make the proof vacuous. [SBY modes](https://yosyshq.readthedocs.io/projects/sby/en/latest/reference.html)

For CDC, inspect structural synchronizer paths and bundled-data assumptions. Ordinary digital simulation does not recreate analog metastability. The dual-edge/TDC verification includes a boundary-ambiguity model and separate physical characterization. State the error patterns assumed by any encoder proof.

Mutation targets include one-cycle-late actions, ignored ownership, push-pull-high open drain, inverted shift order, skipped repeated START, missing timeout, duplicate RX pop on retry, incorrect queue full detection and coarse/fine period misalignment. A killed mutant requires the expected functional assertion, rather than a compile error or test timeout with no diagnosis. Equivalent or surviving mutants are documented.

Regression has fast unit/core/protocol subsets for every change and a longer randomized/formal suite for interface milestones. A physical build is run after resource changes and before freeze. Full gate-level and final protocol checks run against the release candidate. Verification scripts are implemented as the corresponding functionality arrives.

All evidence directories name source commit, dirty-tree status, tool and PDK revisions, parameters, exact command, seed and outcome. Required checks cannot silently skip an unavailable dependency. A missing instrument produces a pending bench claim. A failing optional TDC experiment leaves its own result visible without declaring core verification complete.

Acceptance review asks whether the normal end-to-end entry point was used. At least one test per protocol loads firmware and payload through real top-level host pins. A hierarchical memory write is useful for core debug but cannot replace that integration test.

The [claims ledger](claims.md) is the current status record. A clean template test covers only the example circuit until project logic replaces it.

The proposed automated-debugging addition has separate [benchmark gates](../bench/protocol-debugging-benchmark.md). Verify the oracle against a correct target and disclosed faulty variants, preserve the failure signature through reduction, confirm reset/state reconstruction, compare actual wire timing independently and replay on the corrected target. Search/reducer correctness does not establish emulator RTL correctness; both suites are required. Out-of-spec target responses are classified separately from documented-contract violations.
