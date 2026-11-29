# Public entries and implications for our design

The November 28 survey screened 121 public repository candidates and retrieved 110 README files. Selected architecture, verification, status, test and source files received deeper inspection. Competitor test suites and physical flows were not rerun. The count includes early projects, related tools and potentially related implementations, and does not establish the number of registered teams.

[The full inventory](repository-inventory.md) records every candidate and access result. [Machine-readable inventory](repository-inventory.json) supports a later refresh. Repository files and branches change, so treat the dated survey as historical research.

| Entry | Observed direction and author-reported scope | Design consequence |
|---|---|---|
| Escapement | Four contexts, absolute scheduled events, timing certificates, capture and extensive reported FPGA/physical evidence | Precise timing, many protocols and held-out examples already have strong competition |
| Loom by thomasgilbert481 | Four threads, deadline writes, bit engines, independent models and firmware extensions. Reports no physical board run | A later protocol alone is a supporting demonstration |
| mrnathanhumphrey-droid | Five scheduled lanes, V2 protocol inference, CRC recovery and a two-chip round trip. Separates qualified V1 and developing V2 | Automatic learning is an explored direction and physical status matters |
| Linecraft | Programmable line-code tables, receiver derivation and clock-error analysis | A narrow, explained architectural contribution can be substantial |
| RelWire | One role-labelled program supports controller, target and observer | A shared language/toolchain can be the main research idea |
| Proteus | SRAM state tables, active learning/cloning and timing-oriented demonstrations | Device impersonation and fine sampling overlap existing entries |
| Tyler913 Polyglot | RISC-V/C plus timed wire engines and a broad reported protocol list | A general-purpose CPU architecture can be viable when I/O timing is delegated |
| dishishshawn | Controlled malformed UART, timestamped capture and modeled receiver fingerprinting | Fault injection and identification already have concrete examples |
| SETL | Four state-table lanes and host-derived I2C impersonation in simulation | Stateful target behavior should exceed fixed waveform replay |
| Wirelingo | Three-core SRAM architecture, line unit and detailed revision/evidence distinctions | Publish exact revision and evidence level for every claim |
| Tempo by satyaammu93 | Two engines, event capture, independent-model checks and physical artifacts | Compact architecture plus strong verification is a meaningful baseline |
| Rishadd | Two engines, shared SRAM, CRC/line coding and logic analyser | These feature names alone have limited distinguishing power |
| WilliamZhang20 | CPU orchestration plus two asynchronous programmable action lanes | Separating decisions and exact pin actions is established prior work |
| TRIPWIRE | Two reflex lanes, timed pin units and author-reported qualified flow | Timed action hardware needs an application and evidence |
| Parthiv191 | Role descriptions plus a feedback-guided bus fuzzer, with staged implementation | Automated exploration overlaps our experiment runner |
| itsmeleow | Peripheral impersonation with normal and deliberately corrupt replies | Our product direction has close conceptual prior work |
| jeddfadhley PEMU | Two engines, packet RAM/DMA, half-clock outputs and reported FPGA operation | Host throughput and real peer evidence can be important differentiators |
| PRISM | Programmable state machine managed by TinyQV, detailed memory integration | A useful macro/power reference with a different execution model |
| Sheffield PIO-Scope | Pre-RTL architecture/model/debugger toolkit | Test instruction suitability before committing large RTL |
| 2AMLogic | Compact SRAM core, boot/load integrity and protocol benches | Resource efficiency and robust loading are already pursued |
| independent verifier by antojoseph | Tempo-based evaluation and physical checks with its own numerical score | Its benchmark choices are separate from official competition judging |

The selected source links are attached to the corresponding inventory entries. Deeper inspected references include [Escapement architecture](https://github.com/parthDOOM/escapement/blob/master/docs/01-ARCHITECTURE.md), [Loom verification](https://github.com/thomasgilbert481/tt_um_loom/blob/main/docs/VERIFICATION_REPORT.md), [V2 status](https://github.com/mrnathanhumphrey-droid/protocol-emulator-asic/blob/work/v2-final/docs/V2_STATUS.md), [SETL demo](https://github.com/dhruvauppaluri/Dhruva-Uppaluri-JaneStreetASIC/blob/main/docs/DEMO.md), [Linecraft receiver synthesis](https://github.com/pragyaangaur/Linecraft/blob/main/linecraft/synth.py), and [RelWire semantics implementation](https://github.com/lblommesteyn/relwire/blob/master/src/relwire.ml).

Source inspection also sampled Tempo's tempo_core.v, Rishadd's engine_top.v, instruction/memory directories and verification records. The finding is existence and design structure. It is not an independent certification of the authors' performance numbers.

Some readmes are inherited templates. This establishes limited README evidence, with implementation possibly elsewhere. Some records contain old tile sizes, source revisions, status dates or future-dated entries relative to the survey. Use the current official rules for constraints and the named implementation revision for results.

Our competitive argument is a useful complete workflow across multiple protocols, with an independent hardware controller, controlled interventions, measurement uncertainty and a reduced replay of a declared failure. Its value must be demonstrated. We make no universal uniqueness claim.

An update should repeat repository search, inspect default and active integration branches, retrieve exact commit identities, refresh evidence scope and add newly discovered candidates. Search terms used include Jane Street protocol ASIC, protocol emulator Jane Street, janestreet protocol, and targeted timing/TDC/capture/fault terms. Private entries and unindexed work remain outside that process.
