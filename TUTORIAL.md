# Catch a QNX runtime-linker mistake before booting

A successful `mkifs` build does not establish that every program in an image can start. A dynamically linked executable also needs its runtime loader at the path recorded in the executable. This tutorial demonstrates that distinction with an actual QNX 8.0 guest.

## 1. Inspect the defect without an SDK

From the repository root, run:

```sh
python3 bootcheck.py integration/late-linker.bld --strict --lang en
```

BootCheck emits L101 on line 8. The buildfile launches `bootcheck-probe` before making the loader reachable at `/usr/lib/ldqnx-64.so.2`. Its later `procmgr_symlink` helps the second launch, but cannot repair the first launch retrospectively. `--strict` returns status 1 for this warning, suitable for stopping a build pipeline.

Compare the corrected image:

```sh
python3 bootcheck.py integration/normal.bld --strict --lang en
```

It maps the runtime loader to the required absolute destination before startup. The implemented static checks find no issue. The next step checks what actually happens.

## 2. Build and boot both images

Use a Linux host with an activated QNX SDP 8.0 installation, QEMU's `qemu-system-x86_64`, Python 3, and GNU `timeout`. The tested host is Ubuntu 24.04. The SDK is separately licensed and is not included here.

```sh
source /path/to/qnx800/qnxsdp-env.sh
bash integration/verify.sh
```

The script compiles our small `bootcheck-probe.c` with QNX `qcc`, builds two multiboot images with `mkifs`, and launches each in QEMU. The probe calls `uname()` inside the guest; the OS name in its output is not a hard-coded success message. The per-file `[search=.]` attribute explicitly locates the compiled probe in the build directory.

The normal guest produces:

```text
BOOTCHECK_KERNEL_REACHED
BOOTCHECK_PROBE system=QNX release=8.0.0 machine=x86pc
BOOTCHECK_INIT_DONE
```

The defective guest produces:

```text
BOOTCHECK_BEFORE_LINKER
Unable to start "bootcheck-probe" (83)
BOOTCHECK_AFTER_LINKER
BOOTCHECK_PROBE system=QNX release=8.0.0 machine=x86pc
BOOTCHECK_INIT_DONE
```

Both images boot the kernel. The defect is the first application launch, not a claim that the kernel itself cannot boot. This is why a simple “kernel booted” signal would miss the problem.

Each idle test VM is stopped after 20 seconds. That limit is test cleanup, not a boot-time measurement. The verifier checks actual guest output and ordering, rather than treating a timeout exit code as success. Images and fresh logs are written under `build/qnx-validation/`.

## 3. Inspect and reproduce the evidence

```sh
python3 integration/check_results.py build/qnx-validation
python3 -m unittest discover -s tests -v
```

The first command rejects missing success output, missing error output, and incorrect event order. The second runs 28 software checks, including tests that reject a log claiming Linux instead of QNX. Original captures are in [evidence/](evidence/README.md).

This demonstrates one useful preflight diagnostic. BootCheck still needs `mkifs`, binary inspection, and target testing alongside it; it does not implement the full buildfile grammar or certify arbitrary images.

References: [QNX runtime libraries](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.building/topic/config/shared_libraries.html), [QNX uname()](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/u/uname.html), and [QNX's minimal multiboot walkthrough](https://qnx.software/en/blog/2026/qnxe-ftbu-2). The probe, fixtures, and checker in this repository were created for this project with Codex assistance.
