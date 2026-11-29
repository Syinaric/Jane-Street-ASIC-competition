# Lessons from earlier Jane Street selections

The ASIC reverse-engineering puzzle and Advent of FPGA were different tasks with different outputs. Their organizers' comments help explain what they appreciate. They do not establish a fixed formula for selecting this competition's entries.

The ASIC puzzle supplied a chip layout and asked entrants to recover its purpose and solve the embedded puzzle. The recap highlighted favorite methods and write-ups. It praised deeper understanding after finding the accepted input, independent implementations and deliberately challenging tools with inputs beyond the sample waveform. [Organizer results](https://blog.janestreet.com/asic-puzzle-results/)

| Featured entrant | What the organizers described | Application to this project |
|---|---|---|
| Alejandro Soto Franco | A Python simulation matched the provided trace despite a tie-cell bug, exposed by comparison with another simulator | Independent protocol peers should judge wire behavior beyond internal model agreement |
| Aaron Shi | Stimulus experiments and visualizations revealed the function of groups of registers | Use targeted phase/fault sweeps and explain what the resulting traces establish |
| Sanjay Ravishankar | Circuit organization and annotated visualizations helped explain module behavior | Publish a readable block diagram linked to observable behavior |
| Joshua Stapleton | A viewer connected netlist/schematic and physical layout | Let a reviewer trace a firmware command to a pin event and recorded timestamp |
| Lokesh Aravapalli | Continued investigating the circuit after solving with SAT | Explain why the design works and what its limits are |

The original references are [Alejandro's write-up](https://www.sotofranco.dev/pdfs/asic-reverse-engineering.pdf), [Aaron's account](https://pakkachan.github.io/asic/), [Sanjay's analysis](https://hackmd.io/@sanrav2016/fh9_eHBIQ_upRtm6F9S4wA), and [Joshua's viewer](https://js-chip-solution.vercel.app/).

In Advent of FPGA, the hosts emphasized detailed educational accounts, hardware demonstrations and unusual implementation methods. Their favorites were listed in no particular order. Eric Pearson validated designs across platforms and documented hardware behavior. Josef Gajdusek built a discrete-logic PCB via a novel flow. Matthieu Michon documented real debugging and tool issues. Frans Skarman used formal tools inventively and ran hardware. [Organizer recap](https://blog.janestreet.com/advent-of-fpga-challenge-2025-results/)

For our submission, keep a short bug ledger, publish runnable examples, show external traces, state what is modeled versus measured and explain the architecture in ordinary language. A technical contribution should be tied to a visible benefit, such as an otherwise hidden timing boundary or a reliably reproduced recovery failure.

Using a language the hosts use is not a selection guarantee. Our SystemVerilog/Python choice is based on implementation and verification needs. A TDC, large core count or unusually broad protocol list also needs supporting results.

The current competition's stated judging criteria take precedence over these historical observations. [Requirements record](../plan/requirements.md)
