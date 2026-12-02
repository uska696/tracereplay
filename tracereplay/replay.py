'''Load JSONL HTTP traces and replay them with a bounded retry budget.'''

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


class TraceFormatError(ValueError):
    '''Raised when a JSONL row cannot be converted into a trace.'''


@dataclass(frozen=True)
class Trace:
    trace_id: str
    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    body: str = ''

    def as_request(self) -> dict[str, Any]:
        return {
            'id': self.trace_id,
            'method': self.method,
            'url': self.url,
            'headers': dict(self.headers),
            'body': self.body,
        }


@dataclass(frozen=True)
class ReplayResult:
    trace_id: str
    attempts: int
    status: int | None
    ok: bool
    error: str = ''


Transport = Callable[[dict[str, Any]], int]


def _string_headers(value: Any) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise TraceFormatError('headers must be an object')
    headers: dict[str, str] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise TraceFormatError('header names must be strings')
        headers[key] = str(item)
    return headers


def _body_text(value: Any) -> str:
    if value is None:
        return ''
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def parse_trace(payload: Any, line_no: int) -> Trace:
    if not isinstance(payload, dict):
        raise TraceFormatError(f'line {line_no}: expected a JSON object')
    url = payload.get('url')
    if not isinstance(url, str) or not url:
        raise TraceFormatError(f'line {line_no}: url must be a non-empty string')
    trace_id = str(payload.get('id') or f'line-{line_no}')
    method = str(payload.get('method') or 'GET').upper()
    headers = _string_headers(payload.get('headers'))
    body = _body_text(payload.get('body'))
    return Trace(trace_id=trace_id, method=method, url=url, headers=headers, body=body)


def load_traces(path: Path) -> list[Trace]:
    traces: list[Trace] = []
    with path.open('r', encoding='utf-8') as handle:
        for line_no, raw in enumerate(handle, start=1):
            if not raw.strip():
                continue
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise TraceFormatError(f'line {line_no}: invalid JSON: {exc.msg}') from exc
            traces.append(parse_trace(payload, line_no))
    return traces


def http_transport(request: dict[str, Any], timeout: float = 5.0) -> int:
    data = request['body'].encode('utf-8') if request['body'] else None
    prepared = urllib.request.Request(
        request['url'],
        data=data,
        headers=request['headers'],
        method=request['method'],
    )
    try:
        with urllib.request.urlopen(prepared, timeout=timeout) as response:
            response.read(1)
            return int(response.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)


def replay_trace(trace: Trace, transport: Transport, max_retries: int = 2) -> ReplayResult:
    if max_retries < 0:
        raise ValueError('max_retries must be zero or greater')
    attempts = 0
    last_status: int | None = None
    last_error = ''
    for _ in range(max_retries + 1):
        attempts += 1
        try:
            last_status = int(transport(trace.as_request()))
        except Exception as exc:  # transport failures are data, not crashes
            last_status = None
            last_error = f'{type(exc).__name__}: {exc}'
            continue
        if 200 <= last_status < 400:
            return ReplayResult(trace.trace_id, attempts, last_status, True)
        last_error = f'http status {last_status}'
    return ReplayResult(trace.trace_id, attempts, last_status, False, last_error)


def replay_file(path: Path, transport: Transport, max_retries: int = 2) -> list[ReplayResult]:
    return [replay_trace(trace, transport, max_retries) for trace in load_traces(path)]
