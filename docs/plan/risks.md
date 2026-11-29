# Risks and recovery routes

Risk tracking supports execution. Each risk has a check that can reveal it and a concrete way to proceed.

| Risk | Early detection | Recovery route |
|---|---|---|
| Scope exceeds remaining time | Working end-to-end milestone misses its window | Release the qualified baseline and rank optional work by observed value |
| SRAM power or timing integration fails | Minimal macro flow/readback | Adapt official recipe, try a supported smaller macro or smaller flop prototype |
| Instruction set cannot meet target response | Model cycle budget and independent peer | Optimize generic operations or narrow the published profile |
| Host link starves FIFOs | Measured service-gap stress | Batch data, qualify faster host SCK or reduce concurrent rate |
| Queue accepts a late action | Lead-boundary test/formal assertion | Correct admission before performance expansion |
| Capture loses events silently | Dense two-source burst and full trace test | Atomic admission, truncation status and conservative result oracle |
| Dual-edge path misaligns periods | Full-phase sweep and near-boundary ambiguity tests | Correct tagged pipeline or retain coarse mode |
| TDC candidate has no trustworthy calibration | External delay sweep, raw-code histogram and corner review | Preserve research results and ship the qualified capture path |
| Ring source biases calibration | Phase-coverage comparison against external source | Use external calibration and report path differences |
| FPGA board too small | Synthesis estimate before board commitment | Use an available fitting board or label a reduced prototype clearly |
| Protocol model shares firmware error | Independent spec-derived peer | Add another oracle and a targeted mutant |
| Reduction changes the failure | Stable signature and repeated trials | Treat invalid/flaky outcomes as unresolved and preserve state initialization |
| Driver behavior is legal but unexpected | Contract review | Report variation and identify the relevant recovery requirement |
| Current physical evidence becomes stale | Commit/configuration matching | Rebuild candidate and relabel historical results |
| Tool or schema version drifts | Dependency hashes and repeatable checkout | Pin a working revision and document migration |
| Final form/timezone remains unclear | Official page and signup email review | Submit early and resolve specific official questions through the team |
| Metadata contradicts implementation | Source/README/info.yaml review | Reconcile labels with the implemented candidate at milestone integration |

Use a fallback candidate with its own source and evidence identity. A later experiment does not inherit a previous candidate's passing layout or protocol result. Hardware and software reports should state precisely which revision they cover.

Competitor claims can evolve, and README summaries can lag source. The survey guides priorities. It cannot certify novelty or the number of entrants. A useful measured contribution remains the criterion for choosing more work.

The team should reserve time for integration, build iteration and writing. Verification begins with the first behavioral decision, and physical feasibility begins with the first resource-heavy block.
