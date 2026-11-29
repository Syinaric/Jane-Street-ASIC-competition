# Programming tools and experimental workflow

For the proposed SPI debugging workflow, the [detailed experiment contract](protocol-debugging.md) adds target roles, independent oracles, timing/state-preserving reduction, bounded search, capture limits and reporting. It extends this software plan without changing the current ISA or host protocol.

The first software stack is Python. It includes an assembler, independent machine model, transport-neutral host driver, firmware library, experiment runner, trace decoder and failure reducer. Version every image and experiment against the architecture contract.

The assembler accepts mnemonic instructions, symbolic labels, explicit register operands and named configuration. It rejects duplicate labels, invalid operands, unsupported options, out-of-image branches, missing protocol parameters and image overflow. Output includes a binary image, image CRC, source map and listing with instruction-cycle costs.

One encoding manifest can generate constants and documentation. Execution semantics are implemented separately in the model and RTL. Protocol peers are written from protocol specifications and observe pins. The same model-to-RTL agreement cannot establish that a protocol itself is correct.

The host library has model, simulator and board backends. Public operations are sync_link, load_image, verify_image, initialize_device, configure, start, stop, enqueue, dequeue, arm_capture, stop_capture and read_trace. Backend transport methods expose framing and timeout failures. Tests check behavior through the public methods, with a separate low-level suite for malformed frames.

An experiment document declares schema version, engine images and hashes, clock profile, pin ownership, device-state initialization, external controller identity and firmware, transactions, fault selection, trigger, capture depth, oracle, reset procedure, seed and repetition policy.

~~~json
{
  "schema": 1,
  "name": "i2c_address_nack_recovery",
  "clock_hz": 40000000,
  "protocol": {"kind": "i2c", "rate_hz": 100000, "address": 80},
  "initial_registers": {"0": 83, "1": 0},
  "fault": {"kind": "nack_address", "occurrence": 3},
  "oracle": {
    "kind": "controller_contract",
    "contract": "driver returns error then completes a later healthy read",
    "timeout_ms": 100
  },
  "seed": 20261128,
  "repetitions": 20
}
~~~

Image paths, controller revision, fixture identity and captured artifacts accompany this illustrative document. The schema validator rejects experiments missing those inputs for a hardware run. The timeout is a chosen test contract, with the controller's documented behavior cited in the run record.

Normal and fault trials share all settings except the declared intervention. Record actual wire timing, not just the requested delay. Timestamp resolution, capture gaps and calibration version travel with the trace. Trace export uses integer ticks plus optional calibrated estimates and uncertainty. VCD supports waveform inspection, JSON retains richer metadata, and CSV supports plotting.

The outcome API returns PASS, FAIL or UNRESOLVED with a stable signature. FAIL means the declared property was violated. A framing error in the host transport, lost trace, unstable initial state or unsupported protocol setting is UNRESOLVED. Distinct legitimate controller behaviors are reported as observations rather than combined into an invented compliance rule.

Begin reduction with deterministic injected controller defects. Remove transaction chunks, simplify byte values and reduce fault duration or position. Preserve request dependencies, resets, device state and timing relationships. An invalid candidate is unresolved. Return the smallest reproducing case found under the selected reduction steps, and distinguish a 1-minimal result from a globally smallest result. [Delta Debugging paper](https://www.st.cs.uni-saarland.de/publications/files/zeller-tse-2002.pdf)

Reset both the emulator's trial state and the controller's documented state before every candidate. A flaky failure requires repeated trials and a declared reproduction threshold. Record individual outcomes and confidence rather than reducing based on one lucky failure. Bound the run count and elapsed time.

A replay bundle contains the original experiment, reduced experiment, firmware binary/source/hash, toolchain commit, chip/FPGA build identity, external-controller build, pin wiring, clock and voltage settings, seed, calibration, raw trace, decoded trace, oracle verdict and the exact reproduction command. Store a failed reduction attempt's reason if it changes the claimed minimality.

Proposed command names are pemu assemble, pemu simulate, pemu load, pemu run, pemu capture, pemu sweep, pemu reduce and pemu replay. They are planned interfaces, with no executable implementation yet. A first release can provide Python module entry points before installing a console command.

The benchmark compares the same workload on coarse and finer capture modes, and where practical against an RP2040 PIO implementation. Match pin paths, input distributions, clock settings and supported roles. Report words used, response latency, uncertainty, resource cost and host service load. A result in one scenario does not establish universal superiority.

The verification owner reviews the experiment oracle before a sweep. The bench owner checks physical setup. The software owner makes the bundle reproducible. The core owner diagnoses any machine-contract mismatch before attributing a failure to the independent device.
