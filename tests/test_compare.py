import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/ads-txt-preflight/scripts/compare.py"
SELLER = "seller.example, Account-AbC, DIRECT, Cert-XyZ\n"


class CompareCLITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.expected = self.root / "expected.txt"
        self.candidate = self.root / "candidate.txt"

    def invoke(self, *paths):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), *map(str, paths)],
            cwd=str(self.root), capture_output=True, text=True, timeout=5,
        )

    def compare(self, expected, candidate):
        self.expected.write_text(expected, encoding="utf-8")
        self.candidate.write_text(candidate, encoding="utf-8")
        return self.invoke(self.expected, self.candidate)

    def test_present_subset_allows_extra_records(self):
        result = self.compare(SELLER, SELLER + "other.example, extra, RESELLER\nCONTACT=help@example.com\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")

    def test_comments_field_edges_case_and_crlf_are_normalized(self):
        expected = "# note\n\tSeller.Example , Account-AbC , DiReCt , Cert-XyZ \t# note\n\nCONTACT = Help, Team\n"
        candidate = "\tseller.example\t,\tAccount-AbC\t,\tDIRECT\t, Cert-XyZ\r\nCONTACT=Help, Team # note\r\n"
        result = self.compare(expected, candidate)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_distinct_records_report_all_expected_line_numbers(self):
        expected = "# note\n" + SELLER + "\n" + SELLER + "CONTACT=Private, Team\n"
        result = self.compare(expected, "")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "Missing records: 2\nExpected lines: 2, 4\nExpected lines: 5\n")
        self.assertEqual(result.stderr, "")
        for value in ("seller.example", "Account-AbC", "Cert-XyZ", "Private"):
            self.assertNotIn(value, result.stdout + result.stderr)

    def test_ids_relationship_and_optional_certification_remain_distinct(self):
        variants = [
            "seller.example, account-abc, DIRECT, Cert-XyZ\n",
            "seller.example, Account-AbC, DIRECT, cert-xyz\n",
            "seller.example, Account-AbC, RESELLER, Cert-XyZ\n",
            "seller.example, Account-AbC, DIRECT\n",
        ]
        for candidate in variants:
            with self.subTest(candidate=candidate):
                result = self.compare(SELLER, candidate)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn("Missing records: 1", result.stdout)

    def test_adding_certification_does_not_replace_uncertified_record(self):
        result = self.compare("seller.example, Account-AbC, DIRECT\n", SELLER)
        self.assertEqual(result.returncode, 1, result.stderr)

    def test_directive_values_include_commas_and_equals(self):
        directive = "CONTACT=Team, support@example.com, key=value\n"
        result = self.compare(SELLER + directive, directive + SELLER)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_directive_names_values_and_internal_spaces_remain_exact(self):
        for directive in ("contact=Team, Help\n", "CONTACT=team, Help\n", "CONTACT=Team,  Help\n"):
            with self.subTest(directive=directive):
                result = self.compare(SELLER + "CONTACT=Team, Help\n", SELLER + directive)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn("Expected lines: 2", result.stdout)

    def test_equals_in_seller_account_is_not_a_directive(self):
        result = self.compare("seller.example, account=value, DIRECT\n", "SELLER.EXAMPLE, account=value, direct\n")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_empty_or_directive_only_baseline_is_ambiguous(self):
        for baseline in ("", "# only comments\n\t\n", "CONTACT=help@example.com\n"):
            with self.subTest(baseline=baseline):
                result = self.compare(baseline, SELLER)
                self.assertEqual(result.returncode, 2)
                self.assertIn("expected: baseline must contain", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_html_and_malformed_records_fail_on_either_side(self):
        invalid = [
            "<!doctype html>\n<html>Private error</html>\n",
            "seller.example, Private, DIRECT,\n",
            "seller.example, Private, DIRECT, cert, extra\n",
            "seller.example, , DIRECT\n",
            "seller.example, Private, UNKNOWN\n",
            "https://seller.example, Private, DIRECT\n",
            "bad..example, Private, DIRECT\n",
            "seller.example.., Private, DIRECT\n",
            "-bad.example, Private, DIRECT\n",
            "CONTACT=\n",
            "BAD NAME=Private\n",
            "Private error page\n",
            "seller.example, Private\x00, DIRECT\n",
            "seller.example, Private value, DIRECT\n",
            "seller.example, Private\tvalue, DIRECT\n",
            "seller.example, Private\u00a0value, DIRECT\n",
            "seller.example, Private, DIRECT, cert value\n",
            "seller.example, Private, DIRECT, cert\tvalue\n",
        ]
        for bad in invalid:
            for side in ("expected", "candidate"):
                with self.subTest(bad=bad, side=side):
                    result = self.compare(SELLER + bad if side == "expected" else SELLER,
                                          SELLER + bad if side == "candidate" else SELLER)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(side + ": line 2:", result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("Private", result.stderr)

    def test_invalid_utf8_fails_on_either_side(self):
        for side in ("expected", "candidate"):
            with self.subTest(side=side):
                self.expected.write_text(SELLER, encoding="utf-8")
                self.candidate.write_text(SELLER, encoding="utf-8")
                path = self.expected if side == "expected" else self.candidate
                path.write_bytes(b"\xffprivate")
                result = self.invoke(self.expected, self.candidate)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn(side + ": cannot read a regular UTF-8 file", result.stderr)
                self.assertNotIn("private", result.stderr)

    def test_missing_file_and_directory_are_rejected(self):
        self.expected.write_text(SELLER, encoding="utf-8")
        for candidate in (self.candidate, self.root):
            with self.subTest(candidate=candidate):
                result = self.invoke(self.expected, candidate)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("candidate:", result.stderr)

    @unittest.skipUnless(hasattr(os, "mkfifo") and hasattr(os, "O_NONBLOCK"), "named pipes need POSIX")
    def test_named_pipe_is_rejected_without_waiting_for_a_writer(self):
        self.expected.write_text(SELLER, encoding="utf-8")
        os.mkfifo(str(self.candidate))
        result = self.invoke(self.expected, self.candidate)
        self.assertEqual(result.returncode, 2)
        self.assertIn("candidate: input must be a regular file", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_wrong_argument_count_is_an_input_error(self):
        for arguments in ((), (self.expected,), (self.expected, self.candidate, "extra")):
            with self.subTest(arguments=arguments):
                result = self.invoke(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "Usage: compare.py EXPECTED CANDIDATE\n")


if __name__ == "__main__":
    unittest.main()
