from pathlib import Path
import re


for path, pattern in (
    (Path("queues.txt"), r"[a-z-]+"),
    (Path("legacy/queues.txt"), r"[a-z_-]+"),
):
    for name in path.read_text().splitlines():
        if not re.fullmatch(pattern, name):
            raise SystemExit(f"{path}: invalid queue name {name}")
