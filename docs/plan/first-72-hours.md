# First 72 hours

Start from the current repository and the architecture contract. This first block of work should produce executable evidence that exposes mistaken assumptions before the chip grows.

1. Record the baseline commit, tools and platform. Run the existing example test using the repository's test instructions. Save its output and note that it covers an adder. Confirm the official CMOS5L workflow recognizes the current source name, top module and 8x4 allocation.

2. Review the instruction contract with three hand traces. Use a pin pulse, an eight-iteration output loop and an edge-triggered scheduled response. Write the PC, instruction phase, counter, anchor, queue occupancy and pad intent on each cycle. Resolve ambiguous behavior in the spec before implementing different interpretations.

3. Implement a minimal assembler and independent executable model for LDI, GPIO, WAIT, BRANCH, LOOP, HALT, ANCHOR and SCHED. Run the traces and reject invalid encodings. Keep the model useful for the rest of the instruction set. This is model work followed by implementation, with no current claim that those tools already exist.

4. In a small hardware branch, implement and test one engine's fetch/execute shell with actual synchronous instruction-memory latency. Exercise two-cycle ordinary commits, branches and zero/maximum WAIT. Use a tiny memory for the first functional test, then connect the selected IHP macro wrapper in the physical experiment.

5. Assemble the first UART transmitter in the model. Account for two-cycle instructions and scheduled-action lead. Prove by trace that each bit interval has the intended duration. Run an independent decoder over every byte and record image size.

6. Build the smallest selected SRAM integration using official views and power connections. Read/write through registered pins, preserve its instance through synthesis, and run the flow. Compare target memory dimensions and a smaller candidate. Record actual area and timing rather than extrapolating from logic count alone.

7. Write a small dual-edge behavioral experiment. Sweep phase across both sample edges with 50/50 and 55/45 duty. Inject an explicit ambiguity window and compare proposed reconstruction pipelines. Identify missed/duplicated/coarse-period errors before choosing RTL.

8. Prepare one reduced-failure software experiment with a deliberately faulty controller model. Initialize a register device, reject a chosen acknowledgement and define the expected recovery. Save a failing conversation with a stable signature. The reducer can follow after basic replay works.

The first review should have a working model/trace, a first hardware pulse path or clearly diagnosed tool failure, a macro build result, a proposed bench fixture and one concrete correction to any assumption the experiments refuted.

Required team facts to record are board model, FPGA tool availability, independent controller choice, logic voltage, available scope/analyzer/generator, member availability and hosting/compute limits. Those inputs determine bench and TDC feasibility. They do not prevent the contract/model tasks from starting.

The first implementation changes should also reconcile info.yaml's earlier RV32E description and the planned pin labels with the integrated design. Keep the existing team authorship and top-level identity.
