# tracereplay

Replay failed HTTP traces from a JSONL file with a capped retry budget.

python -m tracereplay failures.jsonl --max-retries 2
