# Research: automated protocol debugging and reduced replay

Reviewed November 29, 2026. This is an addition to the earlier public-repository survey. Primary documents were read; competitor tests, supplied hardware and research artifacts were not executed. Links to moving branches are historical observations, not immutable evidence.

## Assessment

The proposed workflow is technically credible and aligns with the challenge. Its broad ingredients are established. Our best competitive argument is a small reprogrammable ASIC enabling independently checked stateful experiments, useful reduction and reproducible hardware replay. Whether the final implementation is distinctive depends on measured results and comparison.

Jane Street's published criteria prioritize reprogrammability and also consider capabilities, design/verification and the write-up. They explicitly allow a competitive design with fewer protocols. This supports choosing a strong demonstration while retaining general-purpose firmware and physical-flow qualification. [Official FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/#faq)

## Relevant primary work

| Source | Observed contribution | Consequence for our proposal |
|---|---|---|
| [EcuFuzz, ISSTA 2025](https://chenbihuan.github.io/paper/issta25-chen-ecufuzz.pdf) | Structured CAN/SPI mutations, diagnostic feedback and a real-time peripheral emulator for ECU firmware testing | SPI emulation for guided fault discovery is established; autonomous response and useful feedback matter |
| [Zeller and Hildebrandt, 2002](https://www.st.cs.uni-saarland.de/publications/files/zeller-tse-2002.pdf) | Automated simplification of failure-inducing input and explicit minimality conditions | Reuse the principle; contribute state/timing constraints and reliable physical replay |
| [LLP Fuzzer](https://github.com/parallelbeings/LLP_Fuzzer) | Public low-level USB/SPI/I2C fuzzing tools; README describes byte iteration and monitoring ideas | Malformed byte generation alone is limited novelty; distinguish implemented versus planned instrumentation |
| [NXP mask-set errata](https://www.nxp.com/docs/en/errata/MSE9S12H256_2K78X.htm) | MUCts00487 documents incorrect SPI slave reception after SCK edges while disabled, followed by re-enable | Real SPI failures can depend on state history; this does not imply any selected modern target shares the defect |
| [ADXL345 Rev. G datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/adxl345.pdf) | Device-specific SPI mode, timing, loading and register definitions | Define a target-specific valid envelope and stable read oracle before judging failures |

The research papers support the feasibility of components, not a prediction that our architecture will meet their performance. We are not reproducing EcuFuzz's application, feedback interfaces or claimed results.

Delta debugging does not promise a globally shortest reproducer. Physical experiments add reset reliability, dependencies, timing preservation and nondeterminism. Our [algorithm contract](../software/protocol-debugging.md) bounds those claims.

The NXP example concerns its identified mask set and software-controlled enable sequence. A generic external SPI trace cannot reproduce it without the corresponding target configuration. Treat it as evidence for a test class, not a ready-made demonstration.

## Competition overlap refreshed

| Repository | README observation | Evidence limit |
|---|---|---|
| [dishishshawn](https://github.com/dishishshawn/protocol-emulator-asic/blob/main/README.md) | Reports UART stop-bit fault sweeps, timestamp capture and receiver fingerprinting | Stated fingerprinting is against modeled receiver algorithms; no bench certification here |
| [Parthiv191](https://github.com/Parthiv191/JS-ASIC/blob/main/README.md) | Describes role-labelled protocols and a learning fuzzer retaining new response behaviors | README places reported planted-behavior search results in the model |
| [itsmeleow](https://github.com/itsmeleow/jane-street-protocol-emulator/blob/main/README.md) | Reactive SPI peripheral and command-selected corrupt replies | README distinguishes model/RTL tests from outstanding physical work |

These sources rule out a blanket claim that fault injection, feedback or SPI impersonation is unique. This review does not establish that no entrant has implemented timing-aware reduction or independent physical replay. Private, unindexed and changing work prevents an exhaustive novelty claim.

## What we should claim and measure

Claim an implementation only after its corresponding artifact runs. Demonstrate one concrete benefit: a smaller trustworthy reproducer, a measured recovery boundary, or an independently confirmed contract violation.

Use disclosed benchmark defects for controlled evaluation and an existing implementation for application evidence. Keep genuine bugs, known errata, out-of-spec behavior and synthetic faults separate in reports.

Do not identify raw trial count, a narrow numeric timing region or a long protocol list as proof of superiority. Compare search methods under matched budgets and show what reduction preserved. [Benchmark and comparison plan](../bench/protocol-debugging-benchmark.md)

The 9–13 ns example is unsupported by the current output architecture. Fine capture is a separate study. [Capture review](../timing/capture.md) and [TDC review](../timing/tdc-review.md) explain why measurement granularity cannot substitute for output timing control.

## Refresh procedure

Before release, record exact commits for any competitor/source claim central to the write-up, check current official criteria, select actual hardware revisions and document the relevant manufacturer timing tables. Run our own comparisons and publish their conditions. Preserve unsuccessful experiments and remove unsupported novelty/performance statements.
