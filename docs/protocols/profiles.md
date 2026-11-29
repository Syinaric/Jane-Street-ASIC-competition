# Protocol firmware and acceptance profiles

Programs express the wire protocol using generic pin, shift, branch, memory and timing instructions. The software model must run each starter program before the ISA is frozen. Rate figures below are team acceptance targets that become supported rates only with recorded tests and physical timing.

| Profile | Initial acceptance | Expansion after baseline |
|---|---|---|
| UART | 8N1, LSB first, TX and RX at 9600 and 115200 baud | Concurrent TX/RX using both engines, additional rates |
| SPI controller | Eight-bit full-duplex, all four CPOL/CPHA modes, MSB first, 100 kHz to 1 MHz | LSB first and longer bursts |
| SPI target | Mode 0, eight-bit command/register response, 100 kHz initially | Modes 1..3 and 1 MHz after turnaround analysis |
| I2C controller | Seven-bit addressing, 100 kHz reads/writes and repeated START | Fast-mode up to 400 kHz after measured timing |
| I2C target | Seven-bit register device, 16 mapped registers, 100 kHz | 400 kHz after worst-case response budget |
| Extension | Standard-speed 1-Wire single-device Read ROM subset | Choose a different held-out protocol if already used during core design |

UART sends start=0, eight data bits and stop=1, with high idle. The receiver detects a start edge, confirms start near its center and samples data near bit centers. State explicit baud error allowance and supported input pulse conditions. Test every byte, back-to-back frames, long idle, false starts, framing errors, asynchronous phase and positive/negative peer clock mismatch. Begin with a selected +/-2% peer-rate sweep and report the actual passing envelope. [Microchip UART framing](https://onlinedocs.microchip.com/oxy/GUID-2BBF0A73-A043-4A40-A6CA-0FF154E4BFFE-en-US-11/GUID-7BA3A2AA-EFBF-4C3A-BB96-17B8A413DE69.html)

SPI mode selection determines idle clock level and which edge samples data. Controller firmware sets data before the sampling edge, samples receive on that edge and meets peer setup/hold requirements. Target firmware observes externally generated SCK. It must prepare its first MISO bit after CS with a documented minimum CS-to-clock delay. A target that uses synchronization cannot promise arbitrary SCK rates.

Use independent SPI peers that vary CS setup, high/low phases and phase relative to the system clock. Check all-zero, all-one, alternating and randomized data, request-selected responses, pauses between bits and release of MISO after CS deassertion. A partial transfer has a stated discard/recovery behavior. [Microchip SPI transfer modes](https://onlinedocs.microchip.com/oxy/GUID-22527069-B4D6-49B9-BACC-3AF1C52EB48C-en-US-21/GUID-0E901CC4-8D8D-458D-8FF5-8898F0C41259.html)

I2C controller firmware releases the bus to produce high, observes SCL when another device stretches it, and checks address/data acknowledgements. Include START, STOP, repeated START and a last-byte NACK on reads. A missing acknowledgement follows an explicit STOP/recovery path. Keep multi-controller arbitration outside the first supported profile and state that limit.

The target's 16-register model uses register 0 as ID, registers 1..3 as writable configuration, 4..7 as host-preloaded sample values, 8 as transaction count, 9 as sticky fault status and 10..15 reserved read-as-zero. A write's first byte sets the register pointer. Subsequent bytes write and increment within 0..15. Reads return then increment. Reserved register writes are ignored. The pointer survives STOP during a trial and resets to zero on trial initialization. This is a custom demonstrator device, with its behavior published alongside the driver.

Fault firmware can NACK a selected address occurrence, NACK a selected write byte, or stretch a selected low interval for a programmed duration. Those outcomes are tagged with transaction, byte and bit position. Electrically illegal push-pull-high behavior is excluded by hardware. A protocol violation experiment states its intended deviation and the controller recovery requirement.

The peer model resolves SDA/SCL as shared open-drain lines with external pull-ups. Add a parameterized finite rise delay for functional testing and separate electrical/load measurement on the bench. Measure all applicable timing quantities from the specification for the selected role and mode. This includes total SCL period as well as individual minimum high/low times. [NXP UM10204](https://www.nxp.com/docs/en/user-guide/UM10204.pdf)

Before supporting 400 kHz I2C target operation, calculate the complete synchronized edge-to-output path with memory fetch, branch and pin update costs. Test worst-case asynchronous phase and host-independent response. If the requirement fails, optimize the generic instruction path or report a lower supported target speed.

For the extension test, freeze the hardware commit before selecting the final protocol. Give a teammate the ISA manual and toolchain. Keep their firmware and the independent peer implementations separate during development. Demonstrate new behavior on the same RTL and candidate netlist. The proposed 1-Wire subset includes reset/presence and Read ROM for exactly one device, with a documented 64-bit ID and CRC byte. [DS18B20 specification](https://www.analog.com/media/en/technical-documentation/data-sheets/DS18B20.pdf)

Record program word count, maximum queue occupancy, measured edge timing, tested peer limits and external components for every example. A protocol name in a directory becomes a support claim only when its profile passes the named acceptance tests.
