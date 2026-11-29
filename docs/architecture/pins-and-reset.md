# Pins synchronization and lifecycle

The baseline uses one main system clock. Dedicated host pins keep management available during engine stalls. Fine capture is a separate sampling path with its own crossing analysis.

| Port | Planned assignment |
|---|---|
| ui[0] | Host SPI CS_N |
| ui[1] | Host SPI SCK |
| ui[2] | Host SPI MOSI |
| ui[3] | EMERGENCY_STOP, active high |
| ui[4..7] | Reserved auxiliary inputs, unused by baseline firmware |
| uo[0] | Host SPI MISO |
| uo[1] | IRQ_N, active low for latched fault or configured queue/trace condition |
| uo[2] | Engine A running |
| uo[3] | Engine B running |
| uo[4] | Any engine fault |
| uo[5] | Capture stopped with unread records |
| uo[6] | Capture truncated |
| uo[7] | Reserved, driven zero |
| uio[0..7] | Shared protocol pins numbered 0 through 7 |

These are planned bindings to implement and then copy into info.yaml with the first integrated top-level. The repository's present pin labels are empty. Board wiring should be checked against the actual demo-board revision. [Tiny Tapeout GPIO](https://tinytapeout.com/specs/gpio/) and [recommended pinouts](https://tinytapeout.com/specs/pinouts/) supply the platform context.

Each protocol pin has owner NONE, A or B and an open-drain mode. Ownership changes require both engines stopped and their pending queues empty. Reset grants no pins. Initial examples may assign A mask 0x0F and B mask 0xF0, with firmware using physical indices directly. A remapping crossbar can be considered after an actual application requires it.

GPIO mask bits outside the engine's ownership fault before changing any pin. Ownership is checked again for scheduled actions at admission and firing. Host configuration cannot revoke a running engine's pins piecemeal.

For push-pull mode, value and output-enable registers select drive zero, drive one or release. For open drain, the final hardware maps requested one to release and requested zero to drive low. An output-enable request of zero always releases. This conversion is centralized after every instruction/action source. A reset or fault forces enable zero.

Two-flop synchronizers in the main clock domain supply ordinary pin samples. The first stage feeds only the next synchronizer stage. Edge detection operates on the settled output and a registered history bit. Add an arming/settling interval after reset and ownership/configuration changes so a power-up level is not misreported as an edge.

Synchronizers reduce failure probability. Phase-dependent detection delay remains, and unrelated multibit data needs a transfer protocol. The host's SCK, CS and MOSI crossings are validated under the minimum stable-time rules in the [host interface](host-interface.md). A synchronized byte strobe by itself does not establish that eight asynchronous data bits were captured coherently. [Intel synchronization guidance](https://www.intel.com/programmable/technical-pdfs/683323.pdf)

Reset assertion releases protocol pins and clears run state, PC, flags, queues, actions, validity and host-session state. Synchronize deassertion for clocked consumers. Program SRAM contents are treated as invalid after reset. Device memory is initialized by a 64-cycle scrub per engine before READY, keeping SRAM contents and initialization behavior explicit.

Deasserted ena stops the engines, cancels actions, releases outputs and invalidates loaded programs. The management protocol reports READY only after initialization is complete. On real Tiny Tapeout selection changes, the host performs select, reset, wait READY, reload, configure, preload data, arm capture, then start.

EMERGENCY_STOP is synchronized and stops both engines with a sticky reason. Its external-input latency is therefore bounded by the defined crossing pipeline and detection phase. It does not claim an asynchronous zero-delay kill. Core logic reset remains the immediate reset path.

Engine faults preserve first-fault PC, instruction word, time, fault code and relevant pin mask. Later faults set an additional-error indicator without overwriting the original diagnostic. A fault clears only through stopped-state management. Ownership remains assigned but outputs are released.

The fault code map reserves 0 NONE, 1 ILLEGAL, 2 PC_RANGE, 3 DATA_RANGE, 4 PIN_OWNERSHIP, 5 ACTION_LATE, 6 ACTION_ORDER, 7 ACTION_COLLISION, 8 SAMPLE_BUSY, 9 WAIT_TIMEOUT, 10 EMERGENCY_STOP, 11 EXECUTION_GUARD and 12 INTERNAL_QUEUE. Codes 13..255 are reserved. Host framing errors have a separate status space.

For a single-engine halt, the other engine may continue on its own pins. Reset, ena loss and emergency stop affect both. Capture attempts to record a stop/fault marker, while sticky status remains available if trace storage is already full.
