# 2-minute demonstration script

Use actual terminal footage. Do not describe synthetic fixtures as a real boot, simulated elapsed times as measurements, or a draft as a winning entry.

**0:00–0:15**
“QNX BootCheck is a host-side preflight tool for QNX 8.0 buildfiles. It checks a bounded subset of the configuration before you build an image.”

**0:15–0:45**
Run `python3 bootcheck.py examples/broken.bld --lang en`.
“This original defective fixture uses an old kernel name, references a console driver it does not declare, and has not made the runtime linker available. It also creates a link cycle and uses a pipe in the boot script. Each diagnostic points to the relevant line.”

**0:45–1:05**
Show the execution-order section.
“Internal boot commands are different from external executables. The analyzer follows symlinks in order. Creating a linker alias after an executable starts does not fix that earlier dependency.”

**1:05–1:20**
Run `python3 bootcheck.py examples/working.bld --lang en`.
“The repaired synthetic configuration produces no findings from the supported checks. That does not prove that a target will boot.”

**1:20–1:40**
Run `python3 -m unittest discover -s tests -v`.
“25 tests cover path scoping, link order, malformed input, and exit status. One test checks 1,000 deterministic malformed inputs.”

**1:40–2:00**
“The checker does not execute inputs, need an SDK, or call a network service. It has not been verified with mkifs or real QNX hardware. It complements those checks. All source and limitations are documented, and development used Codex assistance.”
