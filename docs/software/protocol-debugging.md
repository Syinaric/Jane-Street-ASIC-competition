# Automated debugging: architecture and experiment contract

This is a proposed implementation design supporting the [team proposal](../proposals/automated-protocol-debugging.md). Components and command names below are planned, not runnable in the current repository.

## Responsibilities and data flow

~~~mermaid
flowchart TD
    Cases[Host: structured experiment and search] --> Compile[Assembler and timing checks]
    Compile --> Manage[Board host: load and launch]
    Manage --> Chip[Emulator: autonomous timed execution]
    Chip <--> Target[Independent SPI target]
    Chip --> Result[Capture and outcome collection]
    Target --> Result
    Target --> Observe[Independent waveform instrument]
    Chip --> Observe
    Result --> Judge[Host: independent contract oracle]
    Observe --> Judge
    Judge --> Reduce[Host: simplify and retest]
    Reduce --> Cases
    Judge --> Bundle[Report and replay bundle]
~~~

The board host transports code/data and coordinates trials. The emulator executes the wire interaction without a laptop round trip at every bit. The oracle evaluates the target's published behavior using returned data and qualified observations. The reducer invokes exactly the same replay path as the original trial.

Keep management SPI and experimental SPI separate. For the controller profile, assign four protocol pads to CS, SCK, MOSI and MISO using the existing ownership fabric. Observe MISO without enabling its output. An optional target reset line needs an explicit pad assignment or documented external host GPIO; it is not implicit in the ISA.

## Structured experiment model

Represent an experiment as a reset/setup prelude, a list of transactions, bounded delays, named interventions and assertions. Each operation has a stable ID so simplification cannot silently retarget “the third transaction” to a different operation.

Record the following inputs before a run:

| Input | Required meaning |
|---|---|
| Identity | Schema, emulator hardware/firmware/tool commits and image hashes |
| Fixture | Target revision, wiring, voltage, clock and instrument settings |
| Start state | Target reset method, recovery delay, register initialization and initial readback |
| Wire profile | SPI role/mode/order, legal rate range and CS timing constraints |
| Operations | Requests, intended response rules, delays and intervention location |
| Timing | Integer clock-cycle values, measured clock and assumptions |
| Oracle | Property, expected result, timeout and evidence needed to judge |
| Search | Allowed mutations, seeds, parameter bounds and trial/time budget |
| Repetition | Screening policy, confirmation policy and handling of mixed outcomes |
| Artifacts | Trace window, external acquisition, logs and replay destination |

Keep setup steps separate from reducible operations. Fixed setup can still be wrong or unnecessary; changing it is a separate, explicitly versioned reduction pass. Capture absolute target state when the fixture supports it; otherwise state the limits of reset-based reconstruction.

## Search strategy

First implement a known-good seed corpus: register reads, write/readback, bursts and healthy recovery sequences. Check ordinary communication before intervention.

Start with bounded deterministic sweeps of one parameter: CS high gap, inter-byte pause, initial CS setup, or the number of clocks before an intentional abort. Use integer values representable by the current hardware. Add structured mutations of request order and data next.

Feedback may distinguish response bytes, completion/error status, healthy-probe result and latency buckets. These are observable behavior features, not automatic evidence of a bug. Select useful new cases for the corpus, while reserving a stated budget for exploration outside the current corpus.

For nonmonotonic timing failures, use a coarse scan followed by local refinement on the available grid. Binary search alone can skip isolated failure regions. Repeat promising settings and nearby passing controls with randomized trial order to expose temperature, drift and state-order effects.

Search and reduction have separate budgets. Log all attempted cases, including invalid and unresolved ones. An optional 10,000-trial campaign is a workload size, not a measure of quality.

## Independent oracle and failure classification

PASS means the declared property held. FAIL means the declared property was violated with adequate evidence. UNRESOLVED means the experiment cannot make that judgment, for example because initialization failed, transport broke, capture was insufficient or the setting exceeded the qualified generator envelope.

A timeout is FAIL only when the target contract promises completion in that interval and the fixture can establish it. Otherwise it is an observation or unresolved result.

Classify a finding as benchmark defect, documented-contract violation, known erratum reproduction, out-of-spec robustness behavior or unexplained observation. Comparison between two implementations can reveal a difference but does not establish which one is correct.

Use a failure signature based on property ID, failure category, operation identity and relevant expected/actual values. A reducer must preserve the original signature rather than accept any later failure.

Distinguish two boundaries: a target's allowed stimulus envelope and our generator's qualified envelope. Deliberately leaving the target envelope can be a valid robustness experiment if the generator still emits the intended waveform. It does not establish target noncompliance.

## Stateful and timing-aware reduction

Reduce high-level wire operations before considering assembly instructions:

1. Remove chunks of transactions while preserving declared dependencies.
2. Attempt individual removals and simplify request payloads.
3. Reduce intervention count and simplify intervention placement.
4. Reduce delays or scan nearby representable values while retaining the same signature.
5. Revalidate the result, then attempt one final single-operation removal pass.

Deletion can change later timing or device state. Support two declared modes: preserve relative gaps between retained operations, or preserve absolute event times by replacing removed regions with waits. Recompile and check queue lead, ownership and legal image size for every candidate. Measure the actual selected timing conditions again.

Each candidate begins with the same fixture reset and setup. Cache results by complete experiment, target/image identity, reset policy and relevant measurement conditions. A stale result from another target revision is not reusable.

A reproducible deterministic benchmark may use short screening followed by 20 confirmation trials. Twenty is a project policy, not proof of certainty. For mixed outcomes, report counts at every setting and use a separately declared stochastic criterion. Do not assert deterministic minimality from flaky observations.

A 1-minimal result means no single allowed removable element can be deleted while retaining the failure under the declared test procedure. It is conditional on the operation granularity, constraints and completed checks. A budget-limited run reports “best reproducer found”; it must not claim global minimality. Automatic reduction draws on [delta debugging](https://www.st.cs.uni-saarland.de/publications/files/zeller-tse-2002.pdf).

## Timing and capture budget

The current plan evaluates 40 MHz, giving a 25 ns main-cycle grid. Ordinary instruction commits are two cycles apart; scheduled actions can land on main-clock boundaries when admitted with the specified lead and ordering. Two queue entries per engine limit lookahead. Prove the actual firmware schedule, not only the desired edge list.

At 1 MHz experimental SCK, a half-period is 500 ns or 20 main cycles. This is a starting budget calculation, not a guaranteed rate. Include instruction fetch, branches, samples, loop work, admission and synchronization in the trace.

Use cycle-scale CS gaps and pauses first. Independent clocks can help explore relative phase, but an uncontrolled phase spread is not equivalent to a calibrated sub-cycle output-delay setting.

Trace depth is initially 64 records with stop-and-drain. Capturing both SCK edges alone consumes 16 change records per eight-bit byte, before data/CS/marker events. A long sequence will exceed that capacity. Save the full generated sequence and use short acquisition windows, trial batches, selective masks and an external instrument where required. Initial capture has a level trigger, not an assumed programmable marker trigger or pretrigger ring.

Do not introduce continuous trace streaming implicitly. Check ingress limits and truncation. Missing trace is unresolved when that evidence is required by the oracle; a separate independently qualified response oracle may still judge its own narrower property.

Host throughput constrains campaign turnaround and payload service. It does not change the autonomous schedule of a correctly loaded trial. Use the host protocol's request/POLL and retry rules; batch trials only after their reset and result-identity semantics are specified.

## Report and replay outputs

A report records target contract, classification, search budget, unique cases, total executions, repetition counts, time to first confirmed failure, timing settings, uncertainty, original/reduced operation counts, bytes, duration and compiled words. Include unresolved counts, failed reduction attempts and known limitations.

Preserve firmware/source hashes, raw traces, instrument files, decoded data, trial ordering, reset logs, oracle version, faulty/fixed target identities and the exact reproduction entry point. Export a compact human-readable summary linked to machine-readable records.

A fresh teammate should reproduce healthy behavior, the failure, and the fixed-target outcome. Pin evidence to the exact emulator revision. FPGA measurements qualify the FPGA configuration; ASIC routed timing qualifies a different evidence level. Neither is fabricated-silicon measurement.
