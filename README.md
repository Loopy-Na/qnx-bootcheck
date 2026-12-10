# QNX BootCheck

A small host-side preflight checker for QNX 8.0 bootable-image buildfiles.

It finds several configuration mistakes before an engineer builds and boots an image: an old kernel name, unsupported shell operators, unresolved executable declarations, cyclic links, and a runtime linker that becomes available too late. Each finding points to a source line. An execution timeline explains which commands are built into the boot interpreter and which resolve to declared image files.

**Validated with actual QNX 8.0 guests in QEMU.** The normal integration image runs an independently compiled C probe and reports QNX 8.0.0. A second image reproduces the predicted runtime-linker failure (error 83), then runs the same probe successfully after creating the missing link. See the [captured evidence](evidence/README.md) and [reproduction tutorial](TUTORIAL.md).

[Watch the one-minute demonstration](https://youtu.be/XjCKR7nLMBs): actual checker output, QNX guest runs, and 28 passing checks.

This is a static preflight tool, not a replacement for `mkifs`, binary dependency inspection, or a target boot test. A clean report does **not** establish that an image will boot.

## Run

Python 3.10+ is required. No packages, QNX SDK, API keys, or network access are needed to run the checker.

```sh
python3 bootcheck.py examples/broken.bld --lang en
python3 bootcheck.py examples/working.bld --lang en
python3 bootcheck.py examples/working.bld --json
python3 -m unittest discover -s tests -v
```

The default report is Korean. `--lang en` provides an English report. JSON includes both Korean diagnostic details and English explanations.

Exit codes: `0` means no error from the implemented checks; `1` means a detected error (or any warning with `--strict`); `2` means an unreadable input or a construct the parser could not evaluate. Warnings remain visible even when the default exit status is zero.

## What is QNX-specific?

The checker understands inline bootstrap and `[+script]` sections, standalone versus per-entry attributes, the `procnto-smp-instr` kernel name, image destination declarations, `procmgr_symlink`, and the distinct internal versus `[+external]` forms of `waitfor` and `reopen`. Link resolution is evaluated in boot-command order. `PATH` overrides are scoped per command rather than allowed to leak to subsequent commands.

For example, declaring `ldqnx-64.so.2` somewhere in an image is different from making it reachable at `/usr/lib/ldqnx-64.so.2` before a dynamic executable starts. A late `procmgr_symlink` does not retroactively satisfy that earlier command.

The report sums configured foreground `waitfor`/`reopen` limits. This is **not** observed boot latency or a bound on total boot time: external processes can run indefinitely, devices can appear early, and successful waits can complete immediately.

## Scope and limitations

- The original `examples/` fixtures remain synthetic. The separate `integration/` fixtures were built with QNX SDP 8.0 and booted in QEMU.
- The checker was tested on macOS with Python 3.14.7 and Ubuntu 24.04 with Python 3.12.3. Windows is not yet verified.
- No QNX SDK, licensed runtime binaries, license keys, or boot images are bundled. Physical hardware was not tested.
- The parser supports a documented subset, not the entire `mkifs` grammar. It uses shell-style tokenization for basic quoting without executing any input.
- Includes, external script bodies, variable destinations, and single-line inline blocks are not expanded. Recognized unsupported constructs produce an incomplete-analysis status.
- Host directories and wildcard contents are not enumerated. File declarations are not proof that binaries exist, have the right architecture or permissions, or contain the necessary shared-library dependencies.
- A command missing from the image declaration may legitimately come from a mounted filesystem; it is a warning.
- The default `PATH` fallback is an assumption when not explicitly present. Supply explicit boot/script paths for stronger results.
- Attribute values outside the subset do not receive complete semantic validation. Filesystem mount behavior and all possible custom image layouts are not modeled.
- Symbolic links are limited to 64 rewrites. Over-limit resolution and a true cycle share a diagnostic.
- The CLI rejects inputs larger than 2 MB. Timeout integers over nine digits are reported as unverified.

## Validation

28 tests cover the original fixtures, temporal linker availability, directory links, attribute scopes, process-local environment settings, multiple script blocks, external commands, invalid timeouts, malformed input, CLI exit codes, and verification of the captured guest output. One test exercises 1,000 deterministic malformed inputs. Replaying these tests checks the stored evidence; it does not launch a new QNX guest.

For a fresh QNX integration run on a Linux host with a licensed QNX SDP 8.0 installation, QEMU, GNU `timeout`, and Python 3:

```sh
source /path/to/qnx800/qnxsdp-env.sh
bash integration/verify.sh
```

This compiles the probe, builds both images with `mkifs`, boots both using QEMU software emulation, and verifies the observed order of success, failure, and recovery. Generated images stay under ignored `build/`. See [TUTORIAL.md](TUTORIAL.md) for the expected output and why the defect matters.

## References

- [QNX 8.0 mkifs reference](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html)
- [QNX bootstrap file](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_bootstrap.html)
- [QNX script file](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/buildfiles/nto_script.html)
- [QNX shared libraries](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/config/shared_libraries.html)
- [Python shlex](https://docs.python.org/3/library/shlex.html)

## Development disclosure

This project was generated and tested with OpenAI Codex assistance. It does not claim affiliation with QNX or BlackBerry. Hackathon registration, submission eligibility, acceptance, and any award are separate from the existence of this repository.

MIT licensed; see [LICENSE](LICENSE).
