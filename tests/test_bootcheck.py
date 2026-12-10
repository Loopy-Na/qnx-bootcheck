import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import random

from bootcheck import audit, main, resolve

ROOT = Path(__file__).resolve().parents[1]
BASE = (ROOT / "examples/working.bld").read_text()


class BootCheckTests(unittest.TestCase):
    def codes(self, source):
        return {f["code"] for f in audit(source)["findings"]}

    def test_working_image_has_no_findings(self):
        result = audit(BASE)
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["wait_budget_seconds"], 4)
        self.assertEqual(result["timeline"][-1]["resolution"], "/proc/boot/esh")

    def test_defective_image_detects_distinct_faults(self):
        result = audit((ROOT / "examples/broken.bld").read_text())
        self.assertTrue({"B103", "L101", "F201", "F103", "S101", "S201"}
                        <= {f["code"] for f in result["findings"]})
        self.assertEqual(result["wait_budget_seconds"], 40)

    def test_quoted_operators_comments_and_brackets_are_data(self):
        source = BASE.replace('display_msg "준비 완료"',
                              'display_msg "문자 # ] | ; && > <" # 주석')
        self.assertEqual(audit(source)["findings"], [])

    def test_command_substitution_inside_explicit_shell_is_not_executed(self):
        source = BASE.replace('display_msg "준비 완료"',
                              'esh -c "echo $(uname -r)"')
        self.assertEqual(audit(source)["findings"], [])

    def test_local_attributes_do_not_leak(self):
        source = BASE.replace("libc.so", "[type=link] /test=/proc/boot/esh\nlibc.so")
        self.assertEqual(audit(source)["findings"], [])

    def test_standalone_attributes_persist(self):
        source = BASE + "\n[type=link]\n/a=/b\n/b=/a\n"
        self.assertIn("F103", self.codes(source))

    def test_linker_symlink_must_exist_before_first_executable(self):
        source = BASE.replace("/usr/lib/ldqnx-64.so.2=ldqnx-64.so.2", "ldqnx-64.so.2")
        late = source.replace('display_msg "준비 완료"',
                              'procmgr_symlink ../../proc/boot/ldqnx-64.so.2 /usr/lib/ldqnx-64.so.2')
        self.assertIn("L101", self.codes(late))
        early = source.replace("    devc-con", "    procmgr_symlink ../../proc/boot/ldqnx-64.so.2 /usr/lib/ldqnx-64.so.2\n    devc-con")
        self.assertNotIn("L101", self.codes(early))

    def test_alias_directory_resolves(self):
        source = BASE.replace("PATH=/proc/boot", "PATH=/bin")
        source = source.replace("libc.so", "[type=link] /bin=/proc/boot\nlibc.so")
        self.assertEqual(audit(source)["findings"], [])

    def test_wrong_path_does_not_match_by_basename(self):
        self.assertIn("F201", self.codes(BASE.replace("PATH=/proc/boot", "PATH=/wrong")))

    def test_process_local_path_does_not_leak_to_next_command(self):
        source = BASE.replace("devc-con -n9", "PATH=/wrong devc-con -n9")
        missing = [f for f in audit(source)["findings"] if f["code"] == "F201"]
        self.assertEqual(len(missing), 1)
        self.assertIn("devc-con", missing[0]["message"])

    def test_multiple_script_files_preserve_execution_order(self):
        source = BASE + '\n[+script] .later = {\nwaitfor /dev/ready 1.5\n}\n'
        self.assertEqual(audit(source)["wait_budget_seconds"], 5.5)
        self.assertEqual(audit(source)["timeline"][-1]["command"], "waitfor")

    def test_external_waitfor_is_not_internal(self):
        source = BASE.replace("reopen /dev/con1 4", "[+external] waitfor /dev/con1 4 0.1")
        result = audit(source)
        self.assertEqual(result["wait_budget_seconds"], 0)
        self.assertIn("F201", {f["code"] for f in result["findings"]})
        self.assertNotIn("S102", {f["code"] for f in result["findings"]})

    def test_invalid_timeouts(self):
        for timeout in ("-1", "nan", "inf", "1.25", "abc"):
            with self.subTest(timeout=timeout):
                self.assertIn("S103", self.codes(BASE.replace("/dev/con1 4", f"/dev/con1 {timeout}")))

    def test_defaults_for_reopen(self):
        result = audit(BASE.replace("reopen /dev/con1 4", "reopen"))
        self.assertEqual(result["waits"][0]["path"], "/dev/console")
        self.assertEqual(result["wait_budget_seconds"], 5)

    def test_missing_waitfor_path(self):
        self.assertIn("S102", self.codes(BASE.replace("reopen /dev/con1 4", "waitfor")))

    def test_link_cycles_and_relative_target(self):
        self.assertIsNone(resolve("/a/file", {"/a": "/b", "/b": "/a"}))
        self.assertEqual(resolve("/bin/esh", {"/bin": "proc/boot"}), "/proc/boot/esh")
        self.assertIsNone(resolve("/a", {"/a": "/a/a"}))

    def test_inline_data_is_not_interpreted(self):
        result = audit(BASE + '\n/etc/config = {\nunquoted " data {\n[invalid attribute\n}\n')
        self.assertEqual(result["findings"], [])

    def test_parse_failure_is_not_clean(self):
        for suffix in ('\n[bad', '\n/etc/a = {\n', '\nfoo="unterminated', '\n}'):
            with self.subTest(suffix=suffix):
                self.assertEqual(audit(BASE + suffix)["coverage"], "일부 구문 미확인")

    def test_external_scripts_and_includes_are_unknown(self):
        for suffix in ('\n[+script] file=host.sh', '\n[include=another.bld]'):
            with self.subTest(suffix=suffix):
                self.assertEqual(audit(BASE + suffix)["coverage"], "일부 구문 미확인")

    def test_variable_paths_are_unknown(self):
        result = audit(BASE.replace("PATH=/proc/boot", "PATH=$BOOT_PATH"))
        self.assertEqual(result["coverage"], "일부 구문 미확인")

    def test_main_exit_codes_and_json(self):
        for fixture, expected in (("working.bld", 0), ("broken.bld", 1)):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main([str(ROOT / "examples" / fixture), "--json"])
            self.assertEqual(code, expected)
            self.assertEqual(json.loads(output.getvalue())["tool"], "QNX BootCheck")

    def test_input_error_and_unresolved_input_exit_two(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.bld"
            path.write_text(BASE + '\n[+script] extra=host.sh')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(path)]), 2)
            path.write_bytes(b"\xff")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(path)]), 2)

    def test_large_timeout_is_unknown_not_a_crash(self):
        result = audit(BASE.replace("/dev/con1 4", "/dev/con1 " + "9" * 5000))
        self.assertIn("P110", {f["code"] for f in result["findings"]})

    def test_deterministic_malformed_inputs_do_not_crash(self):
        rng = random.Random(20261210)
        for _ in range(1000):
            source = "".join(rng.choices("abc []{}=\\\"'#&|;\n\t$0123", k=rng.randrange(1, 200)))
            result = audit(source)
            self.assertIn("findings", result)

    def test_english_report_has_translated_findings(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main([str(ROOT / "examples/broken.bld"), "--lang", "en"])
        self.assertEqual(code, 1)
        self.assertIn("QNX 8.0 uses the kernel name", output.getvalue())


if __name__ == "__main__":
    unittest.main()
