"""Move one person's OLD records (saved under their phone number) to their NEW id (phone + PIN).

    python tools/migrate_legacy_ids.py --csv business_records.csv --phone 9876543210 --pin 123456 --dry-run
    python tools/migrate_legacy_ids.py --csv business_records.csv --phone 9876543210 --pin 123456

Ask the person for their PIN first: it is the one they chose when they logged in with the new page. A backup copy of the file
is written next to it before anything changes. For Google Sheets: File > Download > CSV, run this, then replace the data in
the sheet (or just use Find and replace on that phone number with the id this tool prints).
Only rows whose business_id is exactly that phone number (ignoring spaces, + and dashes) are changed.
"""
import argparse
import csv
import os
import re
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_business_id import make_business_id  # noqa: E402


def migrate(csv_path, phone, pin, dry_run=False):
    new_id = make_business_id(phone, pin)
    want = re.sub(r"\D", "", phone)
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = list(reader)
    if not fields or "business_id" not in fields:
        raise SystemExit("this does not look like the ledger: no business_id column")
    changed = 0
    for r in rows:
        old = r["business_id"].strip()
        if not old.startswith(("u_", "tg_")) and re.sub(r"\D", "", old) == want and old != new_id:
            r["business_id"] = new_id
            changed += 1
    if changed and not dry_run:
        backup = f"{csv_path}.bak-{time.strftime('%Y%m%d%H%M%S')}"
        shutil.copy2(csv_path, backup)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(csv_path)), suffix=".tmp")
        os.close(fd)
        with open(tmp, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        os.replace(tmp, csv_path)
    return changed, new_id


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--phone", required=True)
    ap.add_argument("--pin", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    n, new_id = migrate(a.csv, a.phone, a.pin, a.dry_run)
    print(f"{'would change' if a.dry_run else 'changed'} {n} row(s) -> {new_id}")
