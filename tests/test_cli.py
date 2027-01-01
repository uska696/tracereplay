import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from tracereplay.cli import main


class CliTest(unittest.TestCase):
    def test_dry_run_prints_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'traces.jsonl'
            path.write_text('{"id":"one","method":"get","url":"http://127.0.0.1/one"}\n', encoding='utf-8')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main([str(path), '--dry-run'])
        self.assertEqual(code, 0)
        self.assertIn('"id": "one"', output.getvalue())
        self.assertIn('"method": "GET"', output.getvalue())

    def test_empty_log_returns_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'traces.jsonl'
            path.write_text('', encoding='utf-8')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main([str(path), '--dry-run'])
        self.assertEqual(code, 0)
        self.assertEqual(output.getvalue(), '')

    def test_negative_retries_is_argument_error(self) -> None:
        with self.assertRaises(SystemExit) as raised:
            main(['traces.jsonl', '--max-retries', '-1'])
        self.assertEqual(raised.exception.code, 2)

    def test_missing_file_returns_two(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            code = main(['missing.jsonl'])
        self.assertEqual(code, 2)
        self.assertIn('file not found', output.getvalue())


if __name__ == '__main__':
    unittest.main()
