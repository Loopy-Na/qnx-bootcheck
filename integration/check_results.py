"""Check the captured QNX guest output, not only the QEMU process exit code."""
from pathlib import Path
import sys

PROBE = "BOOTCHECK_PROBE system=QNX release=8.0.0 machine=x86pc"
FAILURE = 'Unable to start "bootcheck-probe" (83)'


def verify(normal, late):
    if "Unable to start" in normal or normal.count(PROBE) != 1:
        raise ValueError("The normal image did not run exactly one QNX 8.0 probe.")
    sequences = (
        (normal, ["BOOTCHECK_KERNEL_REACHED", PROBE, "BOOTCHECK_INIT_DONE"]),
        (late, ["BOOTCHECK_BEFORE_LINKER", FAILURE,
                "BOOTCHECK_AFTER_LINKER", PROBE, "BOOTCHECK_INIT_DONE"]),
    )
    for log, markers in sequences:
        position = 0
        for marker in markers:
            found = log.find(marker, position)
            if found < 0:
                raise ValueError(f"Missing or out-of-order QNX output: {marker}")
            position = found + len(marker)
    if late.count(PROBE) != 1 or late.count(FAILURE) != 1:
        raise ValueError("The defect image must fail once, then recover once.")


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    verify((directory / "normal.boot.log").read_text(),
           (directory / "late-linker.boot.log").read_text())
    print("PASS: normal QNX 8.0 boot, predicted linker failure, and recovery verified.")
