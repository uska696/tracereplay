import json
import tempfile
import unittest
from pathlib import Path

from tracereplay.replay import Trace, TraceFormatError, load_traces, replay_trace


class LoadTracesTest(unittest.TestCase):
    def test_loads_rows_and_skips_blanks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'traces.jsonl'
            path.write_text(
                '{"id":"a","url":"http://127.0.0.1/a"}\n\n'
                '{"id":"b","method":"post","url":"http://127.0.0.1/b","headers":{"x":1},"body":{"k":"v"}}\n',
                encoding='utf-8',
            )
            traces = load_traces(path)
        self.assertEqual([trace.trace_id for trace in traces], ['a', 'b'])
        self.assertEqual(traces[1].method, 'POST')
        self.assertEqual(traces[1].headers, {'x': '1'})
        self.assertEqual(traces[1].body, '{"k":"v"}')

    def test_rejects_missing_url(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'traces.jsonl'
            path.write_text('{"id":"a"}\n', encoding='utf-8')
            with self.assertRaises(TraceFormatError):
                load_traces(path)

    def test_rejects_invalid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'traces.jsonl'
            path.write_text('{"url":}\n', encoding='utf-8')
            with self.assertRaises(TraceFormatError):
                load_traces(path)


class ReplayTraceTest(unittest.TestCase):
    def test_success_uses_one_attempt(self) -> None:
        trace = Trace('ok', 'GET', 'http://127.0.0.1/ok')
        calls = []
        def transport(request):
            calls.append(request)
            return 204
        result = replay_trace(trace, transport, max_retries=2)
        self.assertTrue(result.ok)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.status, 204)
        self.assertEqual(calls[0]['id'], 'ok')

    def test_retries_until_success(self) -> None:
        trace = Trace('retry', 'GET', 'http://127.0.0.1/retry')
        statuses = iter([503, 200])
        result = replay_trace(trace, lambda request: next(statuses), max_retries=2)
        self.assertTrue(result.ok)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(result.status, 200)

    def test_caps_retries_and_keeps_last_error(self) -> None:
        trace = Trace('fail', 'GET', 'http://127.0.0.1/fail')
        calls = []
        def transport(request):
            calls.append(request)
            return 500
        result = replay_trace(trace, transport, max_retries=1)
        self.assertFalse(result.ok)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result.error, 'http status 500')

    def test_transport_exception_is_recorded(self) -> None:
        trace = Trace('boom', 'GET', 'http://127.0.0.1/boom')
        def transport(request):
            raise TimeoutError('slow')
        result = replay_trace(trace, transport, max_retries=0)
        self.assertFalse(result.ok)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.error, 'TimeoutError: slow')


if __name__ == '__main__':
    unittest.main()
