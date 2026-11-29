# Review of the supplied sub-cycle timing research

The original teammate document is preserved [verbatim](../research/sub-cycle-timestamps-team-notes.txt). This review supplies corrections, applicability and the experiment needed to decide inclusion. It adopts the research direction while treating numerical performance as a hypothesis.

| Original point | Assessment and implementation consequence |
|---|---|
| 50 MHz gives a 20 ns coarse grid | Correct for a 50 MHz clock. Current project evaluation starts at 40 MHz, giving 25 ns |
| Dual-edge gives 10 ns | Nominal at 50% duty and 50 MHz. Characterize unequal phases, alignment and boundary uncertainty |
| Two synchronizers add constant delay without changing bins | Incomplete. Independent paths can resolve boundary events differently. Define coherent period tags and ambiguity behavior |
| Delay line gives roughly 100 ps bins | An initial target. Extract chosen cells, loads, routing and corners before assigning a bin width |
| About 30 ps RMS with 100 ps bins | Ideal uniform-bin quantization contribution. Total precision and accuracy require additional terms and measurement |
| Popcount fixes bubbles | It tolerates a specified error pattern with bounded count error. It cannot recover arbitrary corrupted code |
| Random oscillator edges calibrate bins | Valid only after phase coverage and independence are checked |
| Chain must cover one period | Correct concept. Insufficient span saturates events that propagated through the full chain before capture |
| 1.5 to 2x stage margin | A heuristic to replace with worst-case fast-delay coverage plus routed variation |
| Half-period capture halves the chain | Only if capture and reconstruction cover both unequal phases. Use the largest required sampling interval |
| keep attributes preserve the chain | Inspect the synthesized and routed structure. Attributes alone do not establish the result |
| Timing analysis predicts DNL | Useful nominal prediction. Analog aperture, noise and metastability need additional modeling and eventual measurement |
| FPGA prototype validates ASIC performance | It validates algorithms/readout and FPGA behavior. The ASIC chain requires its own qualification |
| RV32E handles calibration | Current baseline is two PIO engines with calibration on the host |
| TDC is an unclaimed competitor gap | JoshuaShunk explicitly proposes one. Private and unindexed work remain unknown |
| On-chip clock discipline and HFT story stand out | A possible application, with separate servo/reference requirements. Demonstrate value to protocol experiments first |

A tapped delay line feeds one incoming transition through physically delayed stages and samples their taps on a reference edge. The resulting pattern estimates time before that edge. Combine its fine estimate with the coarse timestamp for the correct period. A simple constant per-stage delay is replaced by a calibrated code-to-time table.

Start with one selected input and rising-edge capture, one conversion at a time. Specify a minimum input high/low duration, rearm time, maximum event rate, chain saturation code and missed-event flag. Keep measurement capture separate from the control input synchronizers and transfer the captured vector through a designed settling/handshake path.

Stage count is chosen from the smallest total delay at the fast process/voltage/temperature corner. Include sampling-clock distribution and nonuniform tap loading. Gate and routing delays define effective bins together. Cells in the chain need deliberate placement and restrictions on optimization. Verify the exact cells and connections in the final netlist and layout.

A code-density study records raw codes over sufficiently uniform phases. Missing codes, nonmonotonic patterns and poorly sampled bins must be visible. Calibrate effective bins under a defined encoder. Store lookup tables on the host first, with separate calibration for relevant input polarities and paths. The external pad/mux path may add a delay that internal injection does not measure.

A two-stage register pipeline reduces propagation of metastability into the readout. It does not turn the physical sample into ground truth. Model the allowable corruption patterns explicitly and prove only the encoder properties supported by that model. Counting ones on a vector with one flipped bit gives at most a one-count difference from that vector's ideal count. The premise still needs physical justification.

Formal verification can check code stability, handshake safety, range, saturation flags, control isolation and encoder arithmetic. Behavioral delay simulations exercise calibration against injected ground truth. Routed SDF tests check modeled timing. Selected transistor-level simulations examine aperture and timing near boundaries. Silicon measurements ultimately establish chip-specific accuracy.

For the TDC experiment, preserve raw-vector readout and a disable mode. The rest of the emulator must retain its validated timing and pin behavior when fine capture is disabled. Verify control isolation, reset and worst-case switching, including calibration source effects on neighboring logic and power.

Review inclusion by December 6. Required evidence is a preserved placed/routed candidate, corner coverage, readable raw codes, a calibration experiment with an independent reference, an area/power estimate, passing flow/precheck where applicable, and no regression in the core. If an FPGA experiment passes but the ASIC candidate remains uncharacterized, report the two evidence levels explicitly and continue the baseline.

A sub-nanosecond claim needs a defined quantity. Average bin width, single-shot repeatability, interval error and absolute accuracy are distinct measurements. Clock jitter, input threshold/slew, supply noise and path mismatch set practical limits. A smaller bin can improve statistics without delivering the same absolute accuracy.

GPS PPS, IRIG and a disciplined clock are later application choices. Correcting a logical timestamp counter does not improve the physical oscillator's edge jitter. Coarse/fine measurements may help estimate drift, but a servo adds stability, holdover and reference-loss requirements.

The actual competition permits internal mixed-signal circuitry if the official flow/precheck is satisfied. A custom timing macro still has to meet integration and submission requirements. [Official FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq)

Primary references are [Chen et al.](https://strathprints.strath.ac.uk/60425/16/Chen_etal_TIM_2016_A_low_nonlinearity_missing_code_free_time_to_digital.pdf), [Zhang et al.](https://www.mdpi.com/1424-8220/22/15/5852), [AMD oversampling](https://docs.amd.com/api/khub/documents/N7PXMqRZZssDYXsqbEpVkg/content), and [Intel metastability](https://www.intel.com/programmable/technical-pdfs/683323.pdf). The specific competitor reference is [JoshuaShunk's architecture](https://github.com/JoshuaShunk/protocol-emulator-asic/blob/main/docs/spec/architecture.md).
