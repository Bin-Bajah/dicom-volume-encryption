import csv, threading
from pathlib import Path
RES = Path(__file__).resolve().parent.parent / "results"; RES.mkdir(exist_ok=True)
KEYLOG = RES / "keys_nonces.csv"
if not KEYLOG.exists():
    with open(KEYLOG, "w", newline="") as h: csv.writer(h).writerow(["experiment", "patient", "label", "key_hex", "nonce_hex"])
def log_key(exp, pid, label, key, nonce):
    """Append every key and nonce used in an experiment (guideline Sec. 3). Keep this file OUT of GitHub."""
    import io, os
    b = io.StringIO(); csv.writer(b).writerow([exp, pid, label, key.hex(), nonce.hex()])
    fd = os.open(str(KEYLOG), os.O_APPEND | os.O_WRONLY | os.O_BINARY)
    try: os.write(fd, b.getvalue().encode())
    finally: os.close(fd)
SEED_PAIRS_NOISE = 0          # correlation pixel pairs, noise positions, random reference images
SEEDS_CNN = (1, 2, 3, 4, 5)
