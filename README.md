# tracereplay

Replay failed HTTP traces from a JSONL file with a small retry budget.

## Quick start

```console
$ python -m tracereplay failures.jsonl --max-retries 2
login-check    ok       attempts=1 status=200
invoice-sync   failed   attempts=3 status=503 http status 503
```

Install an editable copy from a clone:

```console
git clone https://github.com/uska696/tracereplay.git
cd tracereplay
python -m pip install -e .
```

The CLI reads one JSON object per line. A trace needs at least `url`; `id`,
`method`, `headers`, and `body` are optional.

## Trace format

```json
{"id":"login-check","method":"GET","url":"http://127.0.0.1:8080/ok","headers":{"accept":"application/json"}}
```

Blank lines are ignored. Invalid JSON or a missing `url` stops the run with
exit code 2.

## Options

| Flag | Default | Purpose |
| --- | --- | --- |
| `--max-retries` | `2` | Extra attempts after the first failure. |
| `--timeout` | `5.0` | Per-request timeout in seconds. |
| `--dry-run` | off | Print the parsed trace plan without sending requests. |
| `--json` | off | Emit one JSON result per line. |

Exit codes: `0` when every trace succeeds, `1` when at least one trace fails,
and `2` for input or argument errors.

## How it works

`tracereplay.replay.load_traces` uses `pathlib` to stream the JSONL file and
turns each row into a `Trace`. `replay_trace` calls a transport function up to
`max_retries + 1` times. The default transport uses `urllib.request`; tests
pass a small fake function instead.

A result is successful when the status is between 200 and 399. Exceptions and
other status codes are retried until the budget is spent.

## Development

Run the tests with:

```console
python -m unittest discover -s tests -v
```

The project uses only the Python standard library. Keep the replay loop
deterministic by injecting transports in tests rather than opening sockets.

## Limits

This is a trace replayer, not a load generator. It sends requests in file order,
one at a time, and does not redact headers or bodies. Use a local test endpoint
when trying the CLI for the first time.
