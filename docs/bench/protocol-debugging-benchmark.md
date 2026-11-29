# SPI debugging benchmark and implementation gates

This plan validates the proposed [automated debugging demonstration](../proposals/automated-protocol-debugging.md). It defines prospective tests, not completed results.

## Fixture and target selection

Use an FPGA prototype of our emulator and a physically separate SPI target, plus an external waveform instrument. A separate microcontroller or second FPGA can supply a programmable benchmark target. Record resource/memory adaptations from the ASIC candidate.

Select equipment already available before making a purchasing decision. Bench selection needs four-wire SPI, reset control, correct voltage levels, target source/build identity, and a way to confirm wire behavior independently.

| Target route | Why consider it | What it can establish |
|---|---|---|
| Independently implemented benchmark target | Explicit state/recovery contract; faulty and fixed variants | End-to-end detection, reduction and fix validation |
| Existing open-source SPI target/driver | Separate authorship and inspectable behavior | Real implementation findings if a supported property fails |
| Commercial register peripheral | Manufacturer timing and stable identification registers | Communication correctness and bounded robustness characterization |
| Historical erratum reproduction | Known documented trigger and affected revision | Ability to reproduce a real defect class, with suitable hardware |

Do not assume a readily available board contains a historical affected silicon revision. Do not select a target merely because it can be made to fail outside its specification.

ADXL345 is one candidate for a commercial communication baseline: its datasheet specifies four-wire SPI, CPOL=1/CPHA=1 and a fixed DEVID value of 0xE5 at register 0x00. Choose actual voltage/loading/timing conditions from the relevant tables and board design. This is a candidate, not an equipment commitment or a claim that this part has a bug. Avoid treating changing sensor measurements as deterministic expected bytes. [Manufacturer datasheet, serial communications and register definitions](https://www.analog.com/media/en/technical-documentation/data-sheets/adxl345.pdf)

## Benchmark contract to implement independently

Begin with a small custom mode-0, MSB-first register peripheral. Its written contract must define command encoding, read-response latency, writable/read-only locations, reset values and burst behavior before either implementation is tested.

Specify that an incomplete command is discarded on CS deassertion and that a subsequent properly timed healthy command starts a fresh transaction. Define supported minimum CS high gap and SCK phases. Do not apply this custom guarantee to unrelated commercial parts.

The target owner implements the correct target separately from our engine/model. The verification owner reviews its contract and writes an oracle from that contract. Keep the faulty variants and their trigger conditions out of the searcher's seed-selection logic.

Proposed disclosed fault variants:

| Variant | Deliberate defect | Required confirming evidence |
|---|---|---|
| B1 | Partial transfer leaves a stale bit counter after CS rises | Next valid command is misdecoded; fixed target resets the counter |
| B2 | Previously selected register pointer leaks into a later command | Returned byte disagrees with declared fresh-command addressing |
| B3 | Recovery timer uses the wrong boundary comparison | Failure at a contract-valid boundary setting; adjacent settings and fixed revision checked |
| B0 | Correct implementation | No confirmed failure in the declared benchmark corpus; this is bounded evidence |

Ensure B3's boundary is within the valid envelope by construction. A fault that only responds incorrectly to prohibited timing is not a contract-violation benchmark. Publish the variants and explain their synthetic nature in the final report.

Begin with deterministic variants. Add a stochastic variant only after the repetition policy and reduction behavior are tested.

## Experiment sequence

1. Reset the fixture, load firmware through management pins and establish healthy reads.
2. Execute an exploratory sequence with bounded data, timing and abort mutations.
3. Apply a healthy probe and evaluate the named recovery property.
4. Confirm a candidate signature across repeated clean-start trials.
5. Reduce the original sequence under declared state/timing preservation rules.
6. Replay on faulty and fixed target revisions with the same settings.
7. Repeat on a separate existing implementation when available.

Wire-level aborts and recovery are separate from management-link errors. Record which interface failed. External capture should establish actual CS/SCK/data order for the reduced case.

## Comparisons that support a contribution

| Comparison | Hold constant | Report |
|---|---|---|
| Structured search versus uniform random choices over the same declared domain | Initial corpus, seeds, fixture, reset and trial budgets | Confirmed defects found, executions/time to finding, unresolved cases |
| Feedback-guided search versus fixed sweeps | Allowed stimulus and target variants | Coverage of observable outcomes and confirmed findings; no universal coverage claim |
| Reduction versus original sequence | Failure signature and target start state | Transactions, bytes, duration, compiled words and replay success |
| Faulty versus fixed target | Exact reduced stimulus and instrumentation | Repeated expected/actual outcomes |
| Emulator prototype versus RP2040 PIO, if available | Legal stimulus domain, target and observation method | Achievable timing, resource/host burden and reproducibility |
| SPI versus an I2C or UART workflow | Emulator hardware revision | New firmware and protocol-specific oracle on unchanged hardware |

Use multiple declared seeds. Report every selected benchmark variant, including failures to discover. Search time and reduction time are separate metrics. A slower method can still produce a useful clearer reproducer; show the tradeoff.

A fair RP2040 baseline must be implemented and measured. Its absence is an unperformed comparison, not evidence that our chip can do something it cannot.

## Milestones and acceptance

| Gate | Owner role | Deliverable and acceptance |
|---|---|---|
| G0: contract | Verification + target | Written byte/timing/recovery contract and independent expected outcomes |
| G1: replay | Firmware + tools | One fixed healthy and failing sequence; repeatable reset and bounded finish |
| G2: trust | Bench + verification | External waveform matches emitted sequence; correct target passes seed corpus |
| G3: discovery | Tools | Bounded search finds a disclosed benchmark defect without hardcoded trigger guidance |
| G4: reduction | Tools + verification | Smaller sequence preserves the signature and all required timing/state constraints |
| G5: fix check | Target + bench | Same reduced case fails faulty target and passes corrected target |
| G6: independent replay | Uninvolved teammate | Fresh setup from bundle reproduces published outcomes |
| G7: generality/release | Integration | Another protocol on same hardware; candidate physical and protocol gates remain satisfied |

Internal schedule: G0/G1 during core/host bring-up; G2/G3 once SPI and capture work; G4/G5 in the existing December 21–28 experiment-tool window; G6/G7 during candidate freeze and release preparation. These are goals conditional on implementation progress.

If the physical target is delayed, retain model/RTL evidence with explicit labels. If fine-output timing is unqualified, keep cycle-scale experiments. If no existing-device defect appears, publish the benchmark and bounded real-device study. None of those outcomes justifies invented findings.

## Reviewer walkthrough

Show healthy communication; run a controlled campaign; inspect one confirmed finding; compare original/reduced wire sequences; replay on faulty and corrected targets; reload another protocol on the unchanged hardware; show the physical/verification evidence.

A report should say “not measured” or “pending” where appropriate. Do not copy illustrative figures into a results table. The value is a trustworthy, useful debugging workflow.
