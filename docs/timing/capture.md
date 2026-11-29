# Capture dual-edge sampling and calibration

The baseline capture records synchronized digital pin changes and experiment markers against the shared counter. It supports debugging and interval measurement within a stated uncertainty. Fine capture adds a separate view of selected raw inputs without changing the ordinary engine sample path.

A coarse event timestamp identifies the observation cycle. Subtracting a fixed pipeline offset cannot determine where an asynchronous edge occurred inside the cycle. Calibration must distinguish fixed delay, phase-dependent quantization, metastability-related variation and external-pad delay.

| Record bits | Version 0.1 field |
|---|---|
| 31..0 | Coarse counter tick associated with the sampled interval |
| 39..32 | Observed eight-pin state |
| 47..40 | Changed-pin mask relative to previous accepted observation |
| 51..48 | Kind, 0 input change, 1 marker, 2 action, 3 engine fault, 4 stop |
| 52 | Half-period classification, meaningful when dual-edge mode is valid |
| 53 | Fine phase valid |
| 54 | Quality warning from a detectable reconstruction inconsistency |
| 55 | Reserved zero |
| 63..56 | Auxiliary tag, engine identifier or stop reason according to kind |

A quality-warning flag identifies detectable conditions. It cannot identify every metastable misclassification. The uncertainty statement must account for unresolved boundary events even when a record appears valid.

Capture uses an explicit arm operation, pin-change mask, optional masked-level trigger and stop operation. Establish the initial pin snapshot before arming. The baseline trigger starts recording on a matched level transition. Trigger latency and trigger timestamp are tested. A software-configured pretrigger ring is a later extension.

Target storage is 64 records. A four-record ingress queue accepts at most two source records per main cycle while one record drains to memory. If events exceed that average rate, capture can fill. Stop atomically on the first unaccepted record, preserve the accepted prefix, latch first-lost tick and mark truncation. A simultaneous group is admitted only if it fits as a whole. Fault information remains in sticky management state even when the marker cannot be stored.

Order records by reconstructed coarse time and phase. For simultaneous source events, use input change, scheduled-action marker, firmware marker A, firmware marker B, fault, then stop as stable tie order. Record timestamps represent source-event time, not the later memory write time. Each source has a small holding interface and may be included in a grouped ingress batch. Capture never stalls a protocol engine to wait for trace space.

Version 0.1 supports stop-and-drain. TRACE_READ accesses low/high 32-bit halves by record address after ingress has drained and DONE is set. Repeated reads do not pop records. Read-count and snapshot epoch are stable until the next arm. A full dump is incomplete unless count, stop reason and epoch agree.

Dual-edge capture samples the selected signal at rising and falling edges. With period T and high phase H, ideal bins are H and T-H. At 50 MHz with H=11 ns, the bins are 11 ns and 9 ns. The worst bin is 11 ns. Nominal phase metadata alone is insufficient for an exact 10 ns claim.

Derive an explicit pipeline with the first-stage rising/falling samples, settling registers, main-domain handoff and coarse-counter tags. Keep the two observation streams' logical periods aligned. Sweep events around every sampling boundary, including a configurable ambiguous aperture. The raw input must not be used in ordinary branch/edge decision logic.

For uniform independent arrivals and centered reconstruction, an ideal uniform bin width w contributes standard deviation w/sqrt(12). For unequal bins, use sqrt(sum(w_i^3)/(12*T)). Those equations describe quantization under their assumptions. They do not include pad jitter, reference noise, drift or rare reconstruction errors. Uncorrected timestamps at the end of bins also have bias.

A two-bin code-density experiment estimates H/T from relative occupancy only when arrival phases adequately cover the reference period. Start with an external asynchronous pulse source or controlled phase sweep. An internal ring oscillator is an optional calibration source after checking phase coverage, coupling and event spacing. Internal and external calibration paths have different systematic delays.

The host stores raw counts, source frequency/configuration, measured clock, calibration sample size, temperature/supply observations and calibration version. A calibrated timestamp uses the measured midpoint of its bin and reports its uncertainty. Preserve raw tick/phase in the exported trace.

Acceptance compares coarse and dual-edge estimates against independent controlled delays over the entire clock period. Include rising/falling input polarity, non-50% duty, low/high clock rates, repeated events, reset and rollover. Record bias, standard deviation, worst observed error, duplicate/missed event counts and maximum supported rate.

References include [AMD oversampling design](https://docs.amd.com/api/khub/documents/N7PXMqRZZssDYXsqbEpVkg/content), [Intel synchronizer guidance](https://www.intel.com/programmable/technical-pdfs/683323.pdf), and [bin-width calibration research](https://strathprints.strath.ac.uk/60425/16/Chen_etal_TIM_2016_A_low_nonlinearity_missing_code_free_time_to_digital.pdf). [Escapement's implementation notes](https://github.com/parthDOOM/escapement/blob/master/docs/01-ARCHITECTURE.md) establish relevant public prior work.
