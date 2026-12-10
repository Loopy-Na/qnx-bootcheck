from pathlib import Path
import unittest

from bootcheck import audit
from integration.check_results import FAILURE, PROBE, verify

ROOT = Path(__file__).resolve().parents[1]
NORMAL = (ROOT / "evidence/normal.boot.log").read_text()
LATE = (ROOT / "evidence/late-linker.boot.log").read_text()


class QnxValidationTests(unittest.TestCase):
    def test_recorded_qnx_output_matches_static_diagnostics(self):
        verify(NORMAL, LATE)
        normal = audit((ROOT / "integration/normal.bld").read_text())
        late = audit((ROOT / "integration/late-linker.bld").read_text())
        self.assertEqual(normal["findings"], [])
        self.assertEqual([(f["code"], f["line"]) for f in late["findings"]], [("L101", 8)])

    def test_other_os_is_not_accepted_as_a_qnx_boot(self):
        with self.assertRaises(ValueError):
            verify(NORMAL.replace("system=QNX", "system=Linux"), LATE)

    def test_missing_or_reordered_runtime_evidence_fails(self):
        for bad in (LATE.replace(FAILURE, ""), LATE.replace(PROBE, ""),
                    LATE.replace("BOOTCHECK_AFTER_LINKER", "BOOTCHECK_BEFORE_LINKER")):
            with self.subTest(log=bad), self.assertRaises(ValueError):
                verify(NORMAL, bad)
