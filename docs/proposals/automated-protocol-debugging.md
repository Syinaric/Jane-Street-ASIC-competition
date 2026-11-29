# Proposal: automated protocol debugging and reduced replay

**Authoring context:** the team's new demonstration idea, researched November 29, 2026. **Status:** proposed addition to the version 0.1 product plan; no implementation or measured results are claimed. This proposal develops the existing experiment/reduction direction into a concrete SPI demonstration. It does not replace the I2C baseline or modify the ISA.

## The idea in plain language

Build a tool that talks to another device, deliberately varies the conversation, notices a precisely defined failure, and simplifies the failing conversation until another engineer can reproduce it easily.

The chip handles time-sensitive pin behavior. Laptop software chooses experiments, evaluates results and searches for a simpler reproducer. An independent instrument checks what appeared on the wires.

For example, we might discover that a target fails to process a healthy request after an interrupted transfer. The tool would preserve the interruption, remove unrelated requests, find the timing conditions that matter, and export a small replay. Whether this is a defect depends on that target's documented recovery behavior.

## Why pursue it

This demonstrates a practical use for programmable protocols, conditional responses, scheduled actions and capture. The intended contribution is a reliable workflow for stateful, timing-dependent failures, backed by independent hardware evidence and replayable artifacts.

It is a plausible competitive direction, not a prediction of selection. Jane Street emphasizes flexibility, architecture, verification and explanation. We still need programmable UART/SPI/I2C examples, the programming tools and passing physical-flow evidence. [Official criteria](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq)

Protocol fuzzing, peripheral emulation and automatic reduction already exist. Several competition entries overlap. [Research and prior art](../research/automated-debugging.md) explains what they establish and the limits of our novelty argument.

## What we propose to demonstrate

| Stage | Visible result | Evidence needed |
|---|---|---|
| Healthy communication | An independent target answers declared valid requests | Target contract and external waveform |
| Controlled exploration | The tool varies one timing/sequence dimension, then combinations | Seed, actual parameter values and complete outcome log |
| Detection | A named property fails | Expected/actual result and stable failure signature |
| Characterization | A repeated sweep shows where failure occurs | Trials per setting, failures, unresolved runs and uncertainty |
| Reduction | Unrelated operations disappear while the same failure persists | Original/reduced descriptions and candidate history |
| Replay | Another teammate reproduces the result | Pinned bundle and clean-start instructions |
| Fix comparison | A corrected benchmark target passes the reduced case | Faulty/fixed target revisions and identical experiment |
| Generality | The same emulator hardware runs another protocol | Fixed hardware commit and independently checked firmware |

The first six steps are the product story. The last two strengthen trust and establish why this is a general-purpose emulator.

## Two complementary tracks

**Track A: disclosed benchmark.** Use an independently implemented SPI target on a second microcontroller or FPGA. Publish its correct contract and deliberately faulty variants. The runner must find and reduce defects without receiving their trigger conditions as search hints. This is a controlled validation benchmark, not discovery of a new commercial bug.

**Track B: existing implementation.** Explore a separately maintained driver, peripheral or open-source hardware target. We may find a genuine defect, a known erratum, a robustness boundary or no failure at all. Record those outcomes accurately. The release must remain useful if no previously unknown defect is found.

Start with Track A so that search, detection and reduction can be tested without depending on research luck. Choose Track B after equipment and the actual target contract are known.

## Where SPI fits

Initially our chip is the **SPI controller** and the independent target is the **peripheral**. This lets our firmware control SCK, CS and MOSI while observing MISO. A later configuration reverses those roles to test an independent controller/driver using our chip as the peripheral.

These are different experiments with different properties. A target sending an unusual response does not prove a controller defect unless its application contract requires specific handling.

The existing I2C register-device demonstration remains the first integrated peripheral-emulation milestone. SPI exploration is a subsequent flagship workflow using the same core and host stack. [Experiment design](../software/protocol-debugging.md)

## Timing claims we must get right

At 40 MHz, ordinary rising-edge scheduled pin actions have a 25 ns grid. Dual-edge **capture** does not add dual-edge **output** hardware. Even an added ideal dual-edge output path would offer nominal 12.5 ns steps, not a freely adjustable 9–13 ns sweep.

A TDC measures event timing; it does not create fine output delays. Fine stimulus would require a separately qualified output mechanism or external source, plus independent measurement. The baseline demonstration therefore uses achievable cycle-scale delays and transaction structure.

Output-grid spacing, measured edge separation, jitter, timestamp resolution and absolute accuracy are different quantities. Report each relevant quantity. [Timing feasibility](../software/protocol-debugging.md#timing-and-capture-budget)

## What is and is not decided

Adopt this as the proposed product demonstration and investigate it using the current architecture. Keep search, calibration, reduction and reporting on the host. No new opcode, analog macro, streaming trace mode or external equipment purchase is approved by this document.

Target board, final search strategy and external instrument remain selection tasks with criteria in the [benchmark plan](../bench/protocol-debugging-benchmark.md). Hardware changes require an observed capability gap and updated architecture/verification contracts.

The earlier figures of 10,000 transactions, a 9–13 ns region, and reduction from 64 to five instructions were illustrative. They are not targets to fabricate or measured evidence. Report reduced transactions, bytes and timing parameters separately from compiled instruction count.

## Team reading order and immediate outputs

1. Read this proposal and the short [prior-art review](../research/automated-debugging.md).
2. Verification and bench owners write the target contract and independent oracle.
3. Software owner implements one deterministic replay before automated search.
4. Core/firmware owners prove the required SPI waveform fits the ISA and timing budget.
5. Integrate search and reduction only after replay and target reset are reliable.

The [benchmark gates](../bench/protocol-debugging-benchmark.md#milestones-and-acceptance) define completion. Evidence status stays pending until those gates run.
