# Time and scheduled actions

Version 0.1 uses a 32-bit free-running counter in main-clock cycles. For reasoning, T(k) denotes the counter value immediately before active edge k. That value labels every effect committed on edge k. The counter increments once on that edge. Reset establishes zero. Engine start does not reset the shared clock.

At 40 MHz one cycle is 25 ns. At 50 MHz it is 20 ns. Nanosecond values in a listing are computed from the configured and measured clock. They are different from a guaranteed external-pad switching time.

Each engine has a 32-bit anchor. ANCHOR NOW saves T(k) on its commit edge. WAITPIN with capture enabled saves the tick on which its synchronized condition matched. ANCHOR ADD_IMM advances the existing anchor, allowing periodic schedules that do not accumulate branch overhead.

SCHED computes due = anchor + imm modulo 2^32 and snapshots its payload register into a pending action. Subsequent changes to the register or anchor cannot change the queued action.

| Queue rule | Version 0.1 behavior |
|---|---|
| Depth | Two entries per engine |
| Ordering | New due time must be strictly after the tail under modular ordering |
| Lead | Due minus current tick must be at least four cycles when admission succeeds |
| Horizon | Every admitted deadline is less than 2^31 cycles into the future |
| Full queue | SCHED waits in EXEC and rechecks lead on every potential admission |
| Too late | Fault before accepting or applying the requested action |
| Equal deadlines in one engine | Fault, even if masks differ |
| Different engines, same tick | Allowed on disjoint owned pin sets |
| Cancellation | STOP, reset, deselection and engine fault remove all that engine's queued actions |
| BARRIER | Commit when this engine's queue is empty |
| Scheduled SAMPLE | Only one pending or unread sample result per engine |

The four-cycle admission margin is a design choice that gives the registered enqueue path time to settle. It must appear in the model, tests and toolchain. A later implementation that needs a different margin changes the architecture version.

The firing hardware checks the head every cycle. If its deadline equals T(k), the action's registered effect commits on edge k. A head found already late is a hardware invariant failure and faults the engine. Test and prove this separately from the admission logic.

Modular comparisons use signed 32-bit differences with the half-range restriction. The exact difference 0x80000000 is invalid. At 40 MHz the counter wraps in about 107.37 seconds and the comparison horizon is about 53.69 seconds. Test deadlines before and after rollover. A 16-bit SCHED offset reaches 65,535 cycles, so longer waits use anchor advances and branches.

The final pin resolution order is reset/deselection, emergency stop, engine fault or STOP, admitted scheduled action, then immediate GPIO/SHIFT intent. If immediate and scheduled operations from the same engine target an overlapping pin on one edge, the engine faults and releases its pins. Actions on disjoint masks may commit together. Pin ownership prevents cross-engine overlap.

A scheduled sample reads the pre-edge synchronized input, masks it and saves it with its firing tick. An action and sample on different engines see the same pre-edge input view. They do not instantly observe the output launched on that same edge.

A program can enqueue two waveform transitions, perform arithmetic, and wait for completion. Its arithmetic must finish before a later SCHED admission deadline. Predictable ordinary instruction timing helps calculate that budget, while hardware admission catches runtime violations.

Version 0.1's static checker handles fixed paths and bounded loops first. Input-dependent waits produce conditional timing assumptions in the listing. An unresolved path is reported as unproven. A listing must never silently replace an unknown duration with zero.

For external timing, budget input pad/mux delay, synchronization and phase uncertainty, internal instruction latency, output register timing and output pad/load delay separately. A fixed pipeline portion can cancel in some interval measurements. Quantization and metastability-related variation still need analysis.

The timebase provides relative timing. Clock calibration and its uncertainty determine conversion to seconds. A later GPS-disciplined logical clock would be a separate feature with servo stability and holdover tests.

References include [RP2040 PIO](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf), [LibreLane timing closure](https://librelane.readthedocs.io/en/latest/usage/timing_closure/index.html), and the [capture contract](../timing/capture.md).
