# Laundry Dashboard

A Mistral Studio app for tracking washing machine and laundry basket statuses and estimating attic collection timing from seasonal laundry history.

## Features

- Editable washer statuses, basket statuses, and locations.
- Basket status and location tracking.
- Laundry hang-up and collection timestamps.
- Collection estimates from average completed-cycle durations for the same season, with an overall-average fallback.
- Dashboard-only upcoming, due, and overdue indicators; due starts at the estimate and overdue starts one hour later.

## Development

```bash
bun run install-all
mistral dev
```

Run checks with `bun run check`, web tests with `bun run test`, and Python tests with `bash tools/uv.sh run --all-packages pytest`.
