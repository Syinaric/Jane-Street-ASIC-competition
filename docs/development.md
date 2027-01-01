# Working with the current repository

The checked-in hardware is currently the Tiny Tapeout adder example, renamed tt_um_syinaric_timing_emu. The team architecture, assembler, host protocol, firmware, experiment runner and verification gates in this documentation are specifications for future implementation. There is no working protocol-emulator CLI in this revision.

The existing test drives ui_in=20 and uio_in=30 and expects uo_out=50. From the test directory, `make -B` runs its cocotb/Icarus simulation in a configured environment. Install the dependencies specified by the repository's workflows and test Makefile. On Windows use the same supported Linux/container environment as the workflow rather than assuming native PowerShell can execute its make recipes. This documentation publication does not establish a new passing RTL or physical result.

The current source list is src/project.sv. test/tb.v instantiates the renamed top. info.yaml names that top and selects 8x4 tiles. src/config.json requests a 25 ns (40 MHz) period with the slang frontend, matching info.yaml, the timing contract, the firmware and every measurement. It was changed from 20 ns in January 2027 after review; the first hardened build will record whether 25 ns closes timing.

The existing GitHub Actions define simulation, datasheet and physical-flow entry points. Pin their exact action/tool/PDK identities in release evidence. A historical green template build certifies the template revision, not the future emulator.

Before implementing, read [first 72 hours](plan/first-72-hours.md), [architecture](architecture/overview.md) and [claims](verification/claims.md). Create source/tool/program directories only with usable implementations. Update source lists, pin labels, info.yaml's earlier RV32E description, testbench and generated datasheet together when the first real engine lands.

For gate-level testing, follow [the existing test guide](../test/README.md) and the [physical implementation plan](physical/implementation.md), using the actual selected PDK and hardened netlist. Use the SRAM simulation models belonging to the same pinned macro views.

The original template README follows for provenance. Relative project links have been adjusted to this file's location; template workflow badges are omitted. It describes setup guidance, not implemented product features.

---

# Tiny Tapeout Verilog Project Template

- [Read the documentation for project](info.md)

## What is Tiny Tapeout?

Tiny Tapeout is an educational project that aims to make it easier and cheaper than ever to get your digital and analog designs manufactured on a real chip.

To learn more and get started, visit https://tinytapeout.com.

## Set up your Verilog project

1. Add your Verilog files to the `src` folder.
2. Edit the [info.yaml](../info.yaml) and update information about your project, paying special attention to the `source_files` and `top_module` properties. If you are upgrading an existing Tiny Tapeout project, check out our [online info.yaml migration tool](https://tinytapeout.github.io/tt-yaml-upgrade-tool/).
3. Edit [docs/info.md](info.md) and add a description of your project.
4. Adapt the testbench to your design. See [test/README.md](../test/README.md) for more information.

The GitHub action will automatically build the ASIC files using [LibreLane](https://www.zerotoasiccourse.com/terminology/librelane/).

## Enable GitHub actions to build the results page

- [Enabling GitHub Pages](https://tinytapeout.com/faq/#my-github-action-is-failing-on-the-pages-part)

## Resources

- [FAQ](https://tinytapeout.com/faq/)
- [Digital design lessons](https://tinytapeout.com/digital_design/)
- [Learn how semiconductors work](https://tinytapeout.com/siliwiz/)
- [Join the community](https://tinytapeout.com/discord)
- [Build your design locally](https://www.tinytapeout.com/guides/local-hardening/)

## What next?

- [Submit your design to the next shuttle](https://app.tinytapeout.com/).
- Edit [this README](../README.md) and explain your design, how it works, and how to test it.
- Share your project on your social network of choice:
  - LinkedIn [#tinytapeout](https://www.linkedin.com/search/results/content/?keywords=%23tinytapeout) [@TinyTapeout](https://www.linkedin.com/company/100708654/)
  - Mastodon [#tinytapeout](https://chaos.social/tags/tinytapeout) [@matthewvenn](https://chaos.social/@matthewvenn)
  - X (formerly Twitter) [#tinytapeout](https://twitter.com/hashtag/tinytapeout) [@tinytapeout](https://twitter.com/tinytapeout)
  - Bluesky [@tinytapeout.com](https://bsky.app/profile/tinytapeout.com)
