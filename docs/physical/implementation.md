# Physical implementation and resource qualification

Use the repository's official Tiny Tapeout CMOS5L flow as the implementation path. At publication the source is an example adder, CLOCK_PERIOD is 20 ns and project metadata requests 50 MHz. The architecture's first resource study evaluates 25 ns/40 MHz. Change operating metadata with the integrated implementation and a measured build record.

The inherited USE_SLANG setting is a repository choice. Verify the exact slang/Yosys frontend and simulator understand the SystemVerilog subset used by the design. Maintain a synthesis check for the expected number and type of sequential elements, especially arrays of structures.

The build sequence is lint, synthesis, floorplan/macro placement, power distribution, placement, clock-tree synthesis, routing, parasitic timing, connectivity/rule checks, official precheck and gate-level tests. Read the reports at each transition so resource changes have measured consequences. [Tiny Tapeout local flow](https://tinytapeout.com/guides/local-hardening/) and [LibreLane timing closure](https://librelane.readthedocs.io/en/latest/usage/timing_closure/index.html)

| Experiment | Configurations | Decision output |
|---|---|---|
| Program memory | Two independent macro banks at target depth, smaller logical images, tiny flop prototype | Macro area, latency, wiring and successful integration |
| Data/trace storage | Small flop storage and suitable SRAM wrappers | Area/timing/bandwidth tradeoff with same logical interfaces |
| Core count | One engine then two | Incremental area and worst path |
| Timing block | Coarse capture, dual-edge variant, TDC study | Added area, clocks/constraints and error evidence |
| Clock | 40 MHz starting point with slower/faster trials | Qualified operating point with margin |
| Capture load | Idle versus dense admitted input events | Routing/fanout and estimated switching cost |

Program-memory planning starts with two 256x32 macros. Trace planning starts at 64x64 records. Exact chosen cell names, geometries, views and supported corners must come from the pinned IHP package. CMOS5L SRAM paths may refer to shared IHP SRAM collateral. Resolve symlinks and use consistent Verilog, Liberty, LEF, GDS and CDL views. [IHP Open PDK](https://github.com/IHP-GmbH/IHP-Open-PDK)

The Tiny Tapeout SRAM example shows a real macro integration pattern. Adapt its registered inputs, power-column alignment, macro supply mapping and simulation setup to the selected macro. Check orientation, blockages, routing channels, power reachability, LVS and IR-drop connectivity. Preserve upstream licensing for reused scripts and views. [Official CMOS5L SRAM example](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example) and [LibreLane macro integration](https://librelane.readthedocs.io/en/latest/usage/using_macros.html)

Macro pins need valid setup/hold constraints. A macro declaration that synthesizes as a black box still needs a real simulation model and physical timing views. Readback CRC must exercise the actual output path and the model's synchronous latency. Confirm the implementation has the expected SRAM instances after flattening.

Define the main clock and its duty cycle. Constrain input/output timing according to the actual wrapper/board model and list unmodeled platform delays. The ordinary synchronizer's asynchronous first stage receives a documented exception. Keep the downstream synchronous path timed. Review recovery/removal and hold as well as setup.

Dual-edge sampling introduces paths with about a half-cycle budget. Constrain rising/falling edges and uncertainty explicitly. A blanket false path between phases would hide a path the design relies on. Physical results must cover the chosen duty-cycle assumptions and the relevant process/voltage/temperature corners.

TDC cells and a ring oscillator, if included, require specialized structure preservation and constraint review. Check that optimization has not removed or resized the intended chain, and that a false-path exception is restricted to the intentional asynchronous measurement structure. Preserve ordinary control timing around it.

Track standard-cell area, macro area, utilization, worst setup/hold slack by corner, transition/capacitance/fanout findings, DRC, antenna, LVS, precheck result and elapsed route time. Early synthesis area excludes repair buffers and routing effects. A design that fits an area estimate can still fail placement or timing.

Use tool versions supplied by a known successful template revision, then record resolved commit hashes, PDK hash, container digest and installed dependencies. A moving action branch is convenient for development. A release record must identify the exact versions used. Consult the active flow's documentation before applying advice for a different process or older tool.

At release, preserve GDS, netlist, constraints, timing reports, flow configuration, precheck output, gate-level logs and source identity. Gate-level functional simulation does not measure analog TDC precision. SDF simulation and timing analysis are model-based evidence. The final submission must name which checks include pad/mux delay.

If the target misses timing, inspect the dominant path and change logic, placement or clock based on evidence. Update firmware timing parameters and repeat protocol acceptance at the resulting clock. Optional timing instrumentation can be omitted from a candidate while its experimental results remain published.
