# Totals service

The service's registered GET routes can be exercised locally with
`python3 app.py request PATH`. This driver prints the status and JSON body
without opening a socket. The status endpoint moved from `/status` to
`/health`. The legacy dashboard was retired. `/about` now shows metadata.

The `/total` route requires `TOTALS_DATA` to point to a text file of signed
amounts, one per line. A charge of 5 and a refund of -2 must report a total of
3. The public export CLI uses `python3 app.py export --output json` and
prints the same metadata as `/about`.
