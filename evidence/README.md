# Recorded QNX integration evidence

Captured on 2026-12-10. These are actual tool and guest outputs, not invented transcripts.

- Host: Ubuntu 24.04 x86_64 in Docker on an arm64 macOS computer.
- Checker: Python 3.12.3 on Linux; also tested with Python 3.14.7 on macOS.
- Target: QNX OS 8.0.0, x86_64 image, QEMU 8.2.2 using TCG software emulation.
- Toolchain: licensed QNX SDP 8.0, `qcc -Vgcc_ntox86_64` (GCC 12.2.0), `mkifs`, and `dumpifs`.
- VM: one virtual CPU, 256 MB RAM, serial output, no guest networking.

`normal.boot.log` shows the compiled probe reporting `system=QNX release=8.0.0 machine=x86pc` after the kernel starts. `late-linker.boot.log` shows error 83 before the runtime-linker alias exists, followed by a successful execution after `procmgr_symlink` creates it. BootCheck reports L101 on the first execution line in that same defective buildfile.

The `.contents.log` files record `dumpifs` image contents and checksums. Generated IFS images and proprietary QNX binaries are deliberately excluded from this repository; reproduce them with your own authorized SDK.

The QEMU timeout stops the idle VM after the startup script has run. Its termination message is expected; exit status 124 by itself is not proof of a successful boot. `integration/check_results.py` instead verifies the guest's output markers and their order. The raw logs retain the virtual platform's ACPI/PCID notices. No boot-latency or physical-hardware performance claim is made.

`linux-tests.log` records the host test run. Unit tests that read these logs verify existing evidence; `bash integration/verify.sh` creates a new boot test.
