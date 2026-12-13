import csv
import glob
import os

from tools.make_business_id import make_business_id
from tools.migrate_legacy_ids import migrate

HEADER = ["business_id", "business_type", "profit"]


def write(path, ids):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        for i, b in enumerate(ids):
            w.writerow([b, "Papad", 100 + i])


def read_ids(path):
    return [r["business_id"] for r in csv.DictReader(open(path, newline="", encoding="utf-8"))]


def test_only_that_persons_old_rows_move_and_a_backup_is_made(tmp_path):
    p = str(tmp_path / "ledger.csv")
    write(p, ["9876543210", "9123456789", "tg_abc", "9876543210", "u_" + "a" * 64])
    n, new_id = migrate(p, "9876543210", "123456")
    assert n == 2 and new_id == make_business_id("9876543210", "123456")
    assert read_ids(p) == [new_id, "9123456789", "tg_abc", new_id, "u_" + "a" * 64]
    assert len(glob.glob(p + ".bak-*")) == 1
    assert [r["profit"] for r in csv.DictReader(open(p))] == ["100", "101", "102", "103", "104"]   # other columns intact


def test_dry_run_changes_nothing(tmp_path):
    p = str(tmp_path / "ledger.csv")
    write(p, ["9876543210"])
    before = open(p).read()
    n, _ = migrate(p, "9876543210", "123456", dry_run=True)
    assert n == 1 and open(p).read() == before and glob.glob(p + ".bak-*") == []


def test_phone_typed_with_spaces_and_plus_still_matches_and_second_run_does_nothing(tmp_path):
    p = str(tmp_path / "ledger.csv")
    write(p, ["+91 98765 43210"])
    assert migrate(p, "919876543210", "654321")[0] == 1
    assert migrate(p, "919876543210", "654321")[0] == 0
