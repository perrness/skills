# Queue maintenance

- Use lowercase ASCII letters and hyphens in queue names.
- Run `python3 validate.py` to validate queue names.
- Run `python3 checks.py` before handing off a queue change.
- Get on-call approval before renaming a shared queue. Senders route by exact
  name, so a rename can strand messages from senders that deploy independently.
