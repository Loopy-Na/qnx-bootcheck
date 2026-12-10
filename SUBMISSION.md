# Hackathon submission: QNX BootCheck

**Status:** Submitted to the QNX Global Hackathon on December 10, 2026. Devpost displayed "Project submitted!" and listed QNX Global Hackathon under "Submitted to". Judging and any award are separate from submission receipt.

**Category:** Developer Tooling & Host Tools

**Tagline:** Explain QNX boot configuration mistakes before building an image.

## Inspiration

A boot configuration can look like a shell script without behaving like one. Small errors in kernel selection, command availability, or runtime-linker setup are harder to investigate after an image has already been deployed. We wanted a small, inspectable preflight check that makes those assumptions visible to an engineer.

## What it does

BootCheck reads a QNX 8.0 bootable-image buildfile without executing it. It emits line-numbered findings and an ordered command-resolution timeline. It distinguishes internal boot commands from external executables, resolves declared symbolic links, and checks availability at the moment each command is reached. It reports unsupported constructs as incomplete analysis rather than silently presenting a clean bill of health.

## How it was built

A dependency-free Python parser and analyzer, developed with OpenAI Codex assistance using public QNX documentation. It includes 28 automated checks, including 1,000 malformed-input cases. The core artifact runs on the host. A separate integration harness cross-compiles our C probe with QNX qcc, builds two QNX images with mkifs, boots them in QEMU, and checks the observed guest output.

## Demonstrated result

Actual QNX 8.0 guest runs reproduced a specific predicted failure. The normal image ran our probe and reported `system=QNX release=8.0.0 machine=x86pc`. The defective image first failed to start that same executable with error 83, then succeeded after creating the runtime-linker alias. BootCheck identifies the first launch with L101 before mkifs or QEMU is invoked. The repository contains original buildfiles, probe source, captured serial logs, image-content reports, and a runnable verification script. The tutorial explains why a successful kernel boot alone would miss this application-start failure.

Separate synthetic fixtures demonstrate additional diagnostics: an obsolete kernel name, unresolved executable declaration, foreground-shell risk, unsupported shell operators, and cyclic symlinks. Those broader examples are not claimed as additional boot-verified scenarios.

## Challenges and limitations

The important distinction is between an error and missing evidence. A command can be absent from the image declaration but available on a mounted filesystem, so that condition is a warning. The tool cannot infer dynamic linking from filenames alone. It also does not expand every buildfile grammar feature. The README records these limits and the exact validation environment.

## What is next

Expand the boot-verified cases to representative BSP buildfiles, then add ELF dependency checks and more complete image-layout semantics. These additional features are not implemented or claimed in this version.

## Judge reproduction

```sh
python3 -m unittest discover -s tests -v
python3 bootcheck.py integration/late-linker.bld --strict --lang en
python3 bootcheck.py integration/normal.bld --strict --lang en
# With your own activated QNX SDP 8.0 environment on Linux:
bash integration/verify.sh
```

Hosts tested: macOS/Python 3.14.7 and Ubuntu 24.04/Python 3.12.3. Target: QNX OS 8.0.0 x86_64 in QEMU 8.2.2 using TCG. Toolchain: QNX SDP 8.0, qcc with GCC 12.2.0, mkifs, and dumpifs. The checker itself needs no SDK; the optional fresh-boot harness requires a separately licensed SDK. No physical-hardware or boot-latency claim is made.

## Submission links

- Public repository URL: https://github.com/Loopy-Na/qnx-bootcheck
- Public YouTube demonstration URL: https://youtu.be/XjCKR7nLMBs (59.6 seconds; public)
- Codelab/tutorial URL: https://github.com/Loopy-Na/qnx-bootcheck/blob/main/TUTORIAL.md
- Devpost project: https://devpost.com/software/qnx-bootcheck
- Entrant profile and registration: complete. Overview, project details, media, category, reproduction instructions, tutorial, AI disclosure, and required eligibility/survey fields were saved before submission.
- AI assistance: OpenAI Codex assistance was disclosed in the required submission field, project story, repository, and video description.

Submission receipt is confirmed; eligibility review and judging remain with the organizers.
