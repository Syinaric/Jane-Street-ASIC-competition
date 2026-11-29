# Release and submission package

The release candidate needs a public repository that a reviewer can navigate and reproduce. [Official constraints](requirements.md) remain authoritative.

| Deliverable | Completion check |
|---|---|
| Source and license | All RTL/tool/firmware files available, dependencies pinned and attribution retained |
| Architecture | Instruction, host, memory, pin and timing documents match implementation |
| Examples | UART, SPI and I2C have exact profiles, commands and expected results |
| Extension | Hardware freeze and new firmware commits identify the generality test |
| Verification | Model, independent peers, formal scope, mutants and errors documented |
| Physical | Exact candidate GDS/precheck and timing reports linked |
| Gate level | Candidate netlist tested through normal entry points |
| Bench | Hardware claims identify board, voltage, clock, controller and trace |
| Calibration | Raw data, method, assumptions, uncertainty and version stored |
| Flagship replay | Original/reduced experiment and reproducibility record complete |
| Write-up | Clear product, reason for architecture, evidence, limits and debugging account |
| AI disclosure | Tools/tasks, human review and independent checks described |
| Submission | Final form checked, repository/release link entered and receipt retained |

Freeze source and flow identifiers before generating the final artifact bundle. Store SHA256 checksums for images, layout and evidence archives. A late source change invalidates affected evidence until rerun. Keep older results labeled by revision.

Test a fresh checkout using the documented commands on the supported development environment. Run the public simulated replay, then check that an independent teammate can follow the board instructions. A missing optional instrument must be shown as a pending measurement.

The write-up should begin with the user problem and the complete demonstration. Explain the engine architecture and why its generic operations support future protocols. Show one trace annotated with instruction, event timestamp and external observation. Include one important bug and the test that found it.

Publish a scope table with implemented, modeled, physically analyzed and measured capabilities. Avoid a broad protocol list whose individual modes/rates lack evidence. State custom device-model behavior so a reviewer knows what a register read should return.

Before entering the final form, review the current public rules and signup messages for changed submission mechanics or cutoff details. Aim for January 15 so there is time to correct a packaging issue before the January 18 public deadline.

The present documentation upload is a planning milestone. It is separate from the competition submission, final chip sign-off and future silicon measurements.
