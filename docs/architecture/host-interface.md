# Host control protocol version 0.1

The board microcontroller is the management host. It loads programs, configures pins, transfers data, starts trials and retrieves results. Immediate protocol response remains on the chip.

Use SPI mode 0, MSB first within each byte, with fixed 16-byte frames. Multibyte numeric fields are little endian. Bring up the host at 1 MHz; qualify 2 MHz before claiming sustained duplex UART at 115200 baud. SCK high and low phases each last at least eight main-clock cycles, CS high lasts at least eight cycles, and CS assertion precedes the first rising SCK by at least eight cycles. These are design timing assumptions to verify at the operating clock.

| Bytes | Request field |
|---|---|
| 0 | Magic 0xA5 |
| 1 | Protocol version 1 |
| 2 | Command |
| 3 | Engine 0, 1 or 0xFF for global command |
| 4..5 | Sequence number |
| 6..7 | Address or command subselector |
| 8..11 | 32-bit data or four data bytes |
| 12 | Count for batched FIFO commands, otherwise zero |
| 13 | Reserved zero |
| 14..15 | CRC16 over bytes 0..13, little endian |

CRC16 uses polynomial 0x1021, initial 0xFFFF, no input/output reflection and no final XOR. ASCII 123456789 checks to 0x29B1.

A response uses magic 0x5A, version, command, status, sequence, address, data, count, detail and CRC in the corresponding fields. Byte 3 is response status. Count describes bytes returned or accepted. Byte 13 is command-specific detail. The response shifted during a frame is the last completed response latched at CS assertion. Commands execute at synchronized CS deassertion only when exactly 128 SCK rising edges were observed and the completed frame is valid. This prevents a long frame from executing prematurely. Keep exactly one ordinary request outstanding. Send unsequenced POLL frames to retrieve its response, validate command, sequence and CRC, and only then send the next ordinary request. Do not pipeline side-effecting requests: the single-entry retry cache cannot recover an older response after another request has executed.

Initial response is BOOT. LOAD_END may take multiple cycles to scan memory. During that interval, a legal poll returns BUSY without mutating the session or command. The completed response remains latched until replaced by the next valid in-sequence command. POLL does not replace it.

| Command | Code | Behavior |
|---|---|---|
| READ_ID | 0x00 | Architecture, host protocol and capability revision |
| READ_STATUS | 0x01 | Address selects a word from the most recent explicit snapshot |
| SNAPSHOT | 0x02 | Atomically latch time, global status and both engines' diagnostic fields; response data is snapshot time |
| LOAD_BEGIN | 0x10 | Address is image length, data is expected CRC32 |
| WRITE_IMEM | 0x11 | Address word index, data instruction |
| LOAD_END | 0x12 | Start readback CRC validation |
| READ_IMEM | 0x13 | Read stopped engine's instruction word |
| WRITE_DATA | 0x14 | Initialize one stopped engine byte |
| READ_DATA | 0x15 | Read one stopped engine byte |
| CONFIG | 0x20 | Write one stopped-state configuration word |
| START | 0x21 | Start engine from configured entry PC |
| START_BOTH | 0x22 | Global atomic start after validating both engines |
| STOP | 0x23 | Release outputs and cancel actions for selected engine |
| CLEAR_FAULT | 0x24 | Clear stopped engine diagnostic and queues |
| TX_WRITE | 0x30 | Atomically append count=1..4 low data bytes |
| RX_READ | 0x31 | Atomically return and consume exactly count=1..4 bytes; if fewer are available return NO_DATA and consume none |
| CAPTURE_ARM | 0x40 | Clear/arm trace with configured masks and trigger |
| CAPTURE_STOP | 0x41 | Stop capture, drain accepted ingress records |
| TRACE_READ | 0x42 | Read addressed 32-bit half of a completed record |
| LINK_SYNC | 0x7E | Establish a new command sequence while both engines stopped |
| POLL | 0x7F | Unsequenced read of the last completed or BUSY response; no session/state changes |

Response status codes are 0 OK, 1 BUSY, 2 BAD_FRAME, 3 BAD_CRC, 4 BAD_VERSION, 5 BAD_SEQUENCE, 6 BAD_ARGUMENT, 7 RUNNING, 8 NO_SPACE, 9 NO_DATA, 10 INVALID_IMAGE, 11 NOT_READY and 12 FAULT. Unknown commands return BAD_ARGUMENT without side effects.

LINK_SYNC requires engine=0xFF, sequence=0, address=0, data=0 and count=0. It is accepted only while both engines are stopped and no LOAD_END is active. It clears the retry cache and sets the next ordinary sequence to zero. It does not invalidate programs. On reconnect, assert EMERGENCY_STOP, establish stopped state, sync the link, read status and explicitly recover the trial.

POLL requires engine=0xFF and zero sequence, address, data, count and reserved fields, with a valid frame CRC. It never consumes a sequence or evicts a cached response. An exact retry of an executing LOAD_END returns BUSY and does not restart the scan.

Ordinary requests use consecutive 16-bit sequences modulo 65536. The most recent accepted request's full first 14 bytes and response are cached. An exact retry of that last request returns the cached response without executing again. Same sequence with different bytes is BAD_SEQUENCE. Older requests are BAD_SEQUENCE. After a wrap the host still retries only the immediately previous request. Reset clears the session.

A CRC error, short frame or long frame does not consume the sequence or change chip state. Error response validity is determined by its own CRC. Host timeouts and retries have a finite limit chosen by the experiment. A partial RX_READ response can be fetched again from the cache, preserving data.

CONFIG selectors are 0 OWN_MASK, 1 OPEN_DRAIN_MASK, 2 ENTRY_PC, 3 WAIT_LIMIT in cycles, 4 CAPTURE_MASK, 5 CAPTURE_TRIGGER_MASK and 6 CAPTURE_TRIGGER_VALUE. Selectors 4..6 are global. Ownership updates require both engines stopped, disjoint masks and no actions. Unknown selectors and nonzero unused bits are rejected.

READ_STATUS selectors include 0 capabilities, 1 engine run/fault/ready/image flags, 2 PC/flags, 3 TX/RX occupancy, 4 time low word, 5 first-fault time, 6 first-fault PC/code, 7 capture accepted count, 8 trace state and stop reason, and 9 first-lost tick. SNAPSHOT captures these fields on one main-clock edge; READ_STATUS reads that frozen copy without clear-on-read side effects. Before SNAPSHOT, READ_STATUS returns NOT_READY. SNAPSHOT time is a 32-bit counter value, not a low half requiring another read. Status bit assignments are an interface-freeze deliverable before host/RTL integration; the driver must not invent them independently.

At 1 MHz, one 16-byte frame takes 128 microseconds before CS gaps. A request followed by one POLL uses at least 32 wire bytes per four payload bytes, limiting ideal payload throughput to 15.625 kB/s at 1 MHz. Duplex UART at 115200 baud consumes about 23.04 kB/s combined payload. Qualify 2 MHz host operation for that demo: its ideal limit is 31.25 kB/s, and service gaps, extra polls, management and trace traffic still require measured margin. At a 40 MHz main clock the specified minimum SCK phase permits up to 2.5 MHz before other margins. Sixteen-byte FIFOs hold about 1.39 ms of one-direction 115200-baud data. Capture is stop-and-drain in the baseline, avoiding an unsupported continuous-streaming claim.

The host model must exercise CRC errors, truncation at every byte, CS glitches, duplicate requests, wraparound, partial responses and engine/host simultaneous FIFO operations. [SPI mode reference](https://onlinedocs.microchip.com/oxy/GUID-22527069-B4D6-49B9-BACC-3AF1C52EB48C-en-US-21/GUID-0E901CC4-8D8D-458D-8FF5-8898F0C41259.html)
