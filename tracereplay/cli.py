'''Command-line entry point for tracereplay.'''

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from functools import partial
from pathlib import Path
from typing import Sequence

from .replay import TraceFormatError, http_transport, load_traces, replay_trace


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='tracereplay',
        description='Replay HTTP traces from a JSONL file with capped retries.',
    )
    parser.add_argument('log', type=Path, help='JSONL file containing failed traces')
    parser.add_argument('--max-retries', type=int, default=2, help='extra attempts after a failure')
    parser.add_argument('--timeout', type=float, default=5.0, help='per-request timeout in seconds')
    parser.add_argument('--dry-run', action='store_true', help='print parsed traces without sending')
    parser.add_argument('--json', action='store_true', dest='as_json', help='print results as JSONL')
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.max_retries < 0:
        parser.error('--max-retries must be zero or greater')
    if args.timeout <= 0:
        parser.error('--timeout must be greater than zero')
    try:
        traces = load_traces(args.log)
    except FileNotFoundError:
        print(f'tracereplay: file not found: {args.log}', file=sys.stderr)
        return 2
    except TraceFormatError as exc:
        print(f'tracereplay: {exc}', file=sys.stderr)
        return 2
    if args.dry_run:
        for trace in traces:
            print(json.dumps(trace.as_request(), sort_keys=True))
        return 0
    transport = partial(http_transport, timeout=args.timeout)
    results = [replay_trace(trace, transport, args.max_retries) for trace in traces]
    if args.as_json:
        for result in results:
            print(json.dumps(asdict(result), sort_keys=True))
    else:
        for result in results:
            state = 'ok' if result.ok else 'failed'
            status = '-' if result.status is None else str(result.status)
            detail = f'\t{result.error}' if result.error else ''
            print(f'{result.trace_id}\t{state}\tattempts={result.attempts}\tstatus={status}{detail}')
    return 0 if all(result.ok for result in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
