# Primary sources and how to use them

The November 29 [automated-debugging research supplement](automated-debugging.md) adds EcuFuzz, low-level bus fuzzing, manufacturer SPI timing/errata and refreshed competitor observations, with direct source links and applicability limits. See its linked proposal for the resulting implementation and benchmark plan.

Research began with the public competition announcement and was expanded through November 29, 2026. This catalog separates external references from the team's architecture decisions. Links to moving branches identify the reference location. A release implementation must pin the dependency revision it actually uses.

| Reference | Purpose and boundary |
|---|---|
| [Jane Street challenge and FAQ](https://blog.janestreet.com/protocol-emulator-asic-competition/) | Official eligibility, flow, resources, judging and submission. Compact summary is in requirements.md |
| [Tiny Tapeout competition page](https://www.tinytapeout.com/competitions/jane-street-tt-protocol-emulator/) | Platform competition reference |
| [Official IHP template](https://github.com/TinyTapeout/ttihp-verilog-template) | Source/wrapper/build starting point |
| [Template GDS workflow](https://github.com/TinyTapeout/ttihp-verilog-template/blob/main/.github/workflows/gds.yaml) | Actual action and PDK selection |
| [Tiny Tapeout local hardening](https://tinytapeout.com/guides/local-hardening/) | Local flow and gate-level setup |
| [Tiny Tapeout testing](https://tinytapeout.com/hdl/testing/) | Simulator/testbench workflow |
| [Tiny Tapeout FPGA to ASIC](https://tinytapeout.com/hdl/fpga_vs_asic/) | Reset and implementation differences |
| [Tiny Tapeout GPIO](https://tinytapeout.com/specs/gpio/) | Wrapper pin directions and limits |
| [Tiny Tapeout pinouts](https://tinytapeout.com/specs/pinouts/) | Board-compatible wiring conventions |
| [Tiny Tapeout FPGA guide](https://tinytapeout.com/guides/fpga-breakout/) | Prototype platform context |
| [IHP Open PDK](https://github.com/IHP-GmbH/IHP-Open-PDK) | Current process and memory collateral |
| [Archived CMOS5L repository](https://github.com/IHP-GmbH/ihp-sg13cmos5l) | Historical reference, content moved to IHP-Open-PDK |
| [Official CMOS5L SRAM example](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example) | Macro wrapper, registered input and power integration recipe |
| [Ken Pettit's SRAM walkthrough](https://kdp1965.github.io/ihp-um-janestreet-prism/ihp_sram_macro.html) | Detailed physical integration example and stated evidence |
| [LibreLane macro integration](https://librelane.readthedocs.io/en/latest/usage/using_macros.html) | Timing/physical view and configuration requirements |
| [LibreLane timing closure](https://librelane.readthedocs.io/en/latest/usage/timing_closure/index.html) | Setup/hold, analysis and implementation iterations |
| [RP2040 datasheet](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf) | PIO architecture and instruction semantics as prior art |
| [Raspberry Pi PIO examples](https://github.com/raspberrypi/pico-examples/tree/master/pio) | Example programmable protocols |
| [TI PRU introduction](https://software-dl.ti.com/mcu-plus-sdk/esd/AM243X/latest/exports/docs/api_guide_am243x/COMPONENT_PRU_GUIDE_INTRO.html) | Deterministic programmable I/O processor reference |
| [NXP UM10204](https://www.nxp.com/docs/en/user-guide/UM10204.pdf) | I2C roles, electrical behavior and timing |
| [Microchip SPI modes](https://onlinedocs.microchip.com/oxy/GUID-22527069-B4D6-49B9-BACC-3AF1C52EB48C-en-US-21/GUID-0E901CC4-8D8D-458D-8FF5-8898F0C41259.html) | CPOL/CPHA framing reference |
| [Microchip UART framing](https://onlinedocs.microchip.com/oxy/GUID-2BBF0A73-A043-4A40-A6CA-0FF154E4BFFE-en-US-11/GUID-7BA3A2AA-EFBF-4C3A-BB96-17B8A413DE69.html) | Start/data/parity/stop framing reference |
| [DS18B20 specification](https://www.analog.com/media/en/technical-documentation/data-sheets/DS18B20.pdf) | 1-Wire reset/presence, time slots and Read ROM subset |
| [NXP I2S specification](https://www.nxp.com/docs/en/user-manual/UM11732.pdf) | Earlier fourth-protocol candidate preserved as an alternative |
| [Intel synchronization guidance](https://www.intel.com/programmable/technical-pdfs/683323.pdf) | Metastability and synchronizer structure, with device-specific reliability data |
| [AMD oversampling application note](https://docs.amd.com/api/khub/documents/N7PXMqRZZssDYXsqbEpVkg/content) | Multiphase sampling and settling pipeline example |
| [Chen et al. TDC paper](https://strathprints.strath.ac.uk/60425/16/Chen_etal_TIM_2016_A_low_nonlinearity_missing_code_free_time_to_digital.pdf) | Measured FPGA TDC, bin calibration, nonlinearity and dead time |
| [Zhang et al. calibrated converter paper](https://www.mdpi.com/1424-8220/22/15/5852) | Code-density assumptions and process/voltage/temperature calibration |
| [cocotb timing model](https://docs.cocotb.org/en/v2.0.0/timing_model.html) | Observation phases and avoiding testbench races |
| [SBY task reference](https://yosyshq.readthedocs.io/projects/sby/en/latest/reference.html) | Bounded, unbounded and cover verification modes |
| [Zeller and Hildebrandt](https://www.st.cs.uni-saarland.de/publications/files/zeller-tse-2002.pdf) | Delta Debugging and precisely scoped minimality claims |
| [Facedancer](https://github.com/greatscottgadgets/facedancer) | Established device-emulation and fault/fuzzing workflow outside the contest |
| [ASIC puzzle results](https://blog.janestreet.com/asic-puzzle-results/) | Organizers' named favorite methods and takeaways |
| [Advent of FPGA results](https://blog.janestreet.com/advent-of-fpga-challenge-2025-results/) | Organizers' comments on write-ups, hardware and methods |

Version numbers and silicon claims in a reference apply to that reference. A design borrowed from an FPGA application note needs an ASIC-specific crossing and physical analysis. A statistical calibration formula needs its input-distribution assumptions.

Competitor repositories are primary accounts of their own work. They are attributed author reports, supplemented by selected code inspection. Their clocks, resource sizes, benchmark scores or additional rules do not become our requirements.

The team-supplied timestamp notes are preserved as a user-provided source. The accompanying review explains where its conclusions need a narrower claim or a different implementation.
