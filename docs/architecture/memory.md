# Memory organization and image loading

Instruction storage must support post-fabrication writes. Version 0.1 targets two independent 256x32 single-port SRAMs. Each engine has its own physical read port, eliminating inter-engine fetch arbitration. A 128-word logical image remains a valid smaller program. The physical macro choice is qualified by experiment.

The public IHP CMOS5L example integrates a 256x16 macro and explains registered macro inputs, power-column alignment and simulation views. Its result establishes a useful integration recipe with stated silicon limits. Check the actual selected macro's geometry and timing in the pinned PDK. [Official SRAM example](https://github.com/TinyTapeout/ttihp-cmos5l-sram-example) and [current IHP PDK](https://github.com/IHP-GmbH/IHP-Open-PDK)

| Storage | Initial target | Access rule |
|---|---|---|
| Engine A program | 256 x 32 bits | Engine fetches during RUN, host writes while A stopped |
| Engine B program | 256 x 32 bits | Engine fetches during RUN, host writes while B stopped |
| Device state A/B | 64 x 8 bits each | Engine load/store during RUN, host initialization while stopped |
| TX/RX A/B | 16 x 8 bits for each queue | Host and engine atomic enqueue/dequeue |
| Trace | 64 x 64-bit records | Capture writes, host reads a stable completed snapshot |
| Queue staging | Four 64-bit records | Capture ingress, up to two accepted records in one cycle |
| Scheduled actions | Two per engine | Dedicated registers with immutable admitted payload |

The trace implementation experiment compares flop storage with a suitable SRAM and wrapper. Logical trace record count is reported through capabilities so a smaller qualified build can use the same host semantics. No shared execution/data/trace memory bus is introduced into the critical engine path.

LOAD_BEGIN requires the selected engine stopped and cancels its old image validity. It sets length 1..256 and expected image CRC32. WRITE_IMEM accepts words in increasing index order and checks against length. A repeated host frame is handled by the transaction cache before it reaches memory.

LOAD_END requires every declared word, reads them back through the real memory path, computes CRC32 and compares the declared value. Only then is image_valid asserted. An interrupted load remains invalid. RUN checks image_valid, initialization complete and legal entry PC. A host can separately read back each word.

Image CRC32 uses the reflected polynomial 0xEDB88320, initial value 0xFFFFFFFF and final XOR 0xFFFFFFFF. Bytes are processed low byte first within each 32-bit instruction word, in increasing instruction address. The check value for ASCII 123456789 is 0xCBF43926. Record this convention in the tool manifest and test it with an independent implementation.

Device addresses are byte indices 0..63. LD8/ST8 check the full unsigned register-plus-immediate sum before truncation. They cannot access host registers, another engine's storage or instruction memory. The initial implementation uses resettable storage or an explicit scrub. READY is delayed until all bytes are initialized.

Queue operations are atomic at byte granularity. An accepted host TX_WRITE batch of 1..4 bytes commits all bytes or none. RX_READ similarly consumes all requested bytes or none and caches the returned data for retry. There is no partially accepted transfer. Full/empty tests include concurrent engine activity under the specified order.

On an edge with both engine and host queue operations, compute capacity and availability from pre-edge occupancy. A pop and push may both proceed when neither relies on the other to make its request legal. Thus a full queue cannot accept a push solely because a concurrent pop occurs, and an empty queue cannot satisfy a pop solely because a push arrives. This conservative rule avoids bypass ambiguity.

A debug read of running device state is rejected in version 0.1. Status snapshots capture a coherent engine state into management registers in one edge. FIFO occupancy snapshots identify their capture tick. These rules keep a slow serial reader from observing a mixture of unrelated cycles.

Physical selection needs routed macro area, access time, power connectivity, hold/setup corners and tool compatibility. Record those results before changing resource targets. Template SRAM power and macro-specific timing are substantive design work.
