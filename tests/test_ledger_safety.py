"""The ledger must not lose, corrupt or wrongly delete records."""
import glob
import os
import threading

import pandas as pd
import pytest

from utils import file_utils as fu


def rec(biz, n=1):
    return dict(business_id=biz, business_type="Papad", quantity_produced=10, quantity_sold=8, quantity_unsold=2,
                selling_price=10, revenue=80, expenses=50 + n, profit=30 - n, profit_margin=37.5, unsold_rate=20.0)


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(fu, "DATA_FILE", str(tmp_path / "records.csv"))
    monkeypatch.setattr(fu, "_get_worksheet", lambda: None)
    return tmp_path


def run_threads(n, target):
    errors = []

    def wrap(i):
        try:
            target(i)
        except Exception as e:           # a crash in any thread fails the test
            errors.append(repr(e))
    ts = [threading.Thread(target=wrap, args=(i,)) for i in range(n)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return errors


def test_many_simultaneous_saves_lose_nothing(ledger):
    errors = run_threads(60, lambda i: fu.save_record(rec(f"biz{i % 6}", i)))
    assert errors == []
    df = pd.read_csv(fu.DATA_FILE, dtype={"business_id": str})
    assert len(df) == 60                                   # before the fix only about 6 survived
    assert df.groupby("business_id").size().tolist() == [10] * 6


def test_saves_through_the_real_http_app_lose_nothing(ledger):
    import app as flask_app
    app = flask_app.create_app()
    body = lambda i: dict(business_id=f"web{i % 5}", business_type="Papad", quantity_produced=10, quantity_sold=8,
                          selling_price=10, expenses=50)
    codes = []

    def post(i):
        with app.test_client() as c:
            codes.append(c.post("/api/records", json=body(i)).status_code)
    assert run_threads(50, post) == []
    assert codes.count(200) == 50
    assert len(pd.read_csv(fu.DATA_FILE)) == 50


def test_readers_never_see_a_half_written_file(ledger):
    stop = threading.Event()
    seen_errors = []

    def writer():
        for i in range(60):
            fu.save_record(rec("w", i))
        stop.set()

    def reader():
        while not stop.is_set():
            try:
                fu.load_records("w")
            except Exception as e:
                seen_errors.append(repr(e))

    t = threading.Thread(target=writer)
    readers = [threading.Thread(target=reader) for _ in range(4)]
    [x.start() for x in readers]; t.start(); t.join(); [x.join() for x in readers]
    assert seen_errors == []


def test_empty_csv_means_no_records_not_a_crash(ledger):
    open(fu.DATA_FILE, "w").close()                        # zero-byte file
    assert len(fu.load_records("x")) == 0
    fu.save_record(rec("x"))
    assert len(fu.load_records("x")) == 1


def test_no_temp_files_are_left_behind(ledger):
    run_threads(20, lambda i: fu.save_record(rec("t", i)))
    fu.reset_records("t")
    assert glob.glob(os.path.join(os.path.dirname(fu.DATA_FILE), ".ledger-*.tmp")) == []


class FakeSheet:
    """Just enough of a gspread worksheet to prove what we do to it."""
    def __init__(self, ids):
        self.rows = [list(fu.COLUMNS)] + [[i] + [""] * (len(fu.COLUMNS) - 1) for i in ids]
        self.cleared = False
        self.deletes = []

    def get_all_records(self):
        h, *body = self.rows
        return [dict(zip(h, r)) for r in body]

    def col_values(self, n):
        return [r[n - 1] for r in self.rows]

    def append_row(self, values, value_input_option=None):
        assert value_input_option == "RAW"
        self.rows.append(list(values))

    def delete_rows(self, first, last=None):
        last = last or first
        self.deletes.append((first, last))
        del self.rows[first - 1:last]

    def clear(self):
        self.cleared = True
        self.rows = []


def test_reset_deletes_only_that_business_in_the_sheet_and_never_clears_it(ledger, monkeypatch):
    sheet = FakeSheet(["A", "A", "B", "A", "C", "A", "A"])      # rows 2,3 / 5 / 7,8 belong to A
    monkeypatch.setattr(fu, "_get_worksheet", lambda: sheet)
    fu.reset_records("A")
    assert sheet.cleared is False
    assert [r[0] for r in sheet.rows[1:]] == ["B", "C"]
    assert sheet.deletes == [(7, 8), (5, 5), (2, 3)]            # bottom up, neighbouring rows together


def test_sheet_failure_does_not_lose_the_local_copy_or_crash(ledger, monkeypatch):
    class Broken(FakeSheet):
        def append_row(self, *a, **k):
            raise RuntimeError("sheets down")
    monkeypatch.setattr(fu, "_get_worksheet", lambda: Broken([]))
    fu.save_record(rec("z"))
    assert len(pd.read_csv(fu.DATA_FILE)) == 1


def test_formula_like_text_is_sent_to_the_sheet_as_plain_data(ledger, monkeypatch):
    sheet = FakeSheet([])
    monkeypatch.setattr(fu, "_get_worksheet", lambda: sheet)
    fu.save_record(rec("=IMPORTDATA(1)"))                       # append_row asserts value_input_option == "RAW"
    assert sheet.rows[-1][0] == "=IMPORTDATA(1)"


def test_windows_style_file_lock_is_retried_not_fatal(ledger, monkeypatch):
    real, calls = os.replace, {"n": 0}

    def flaky(src, dst):
        calls["n"] += 1
        if calls["n"] <= 3:
            raise PermissionError(13, "file is being used by another process")
        return real(src, dst)
    monkeypatch.setattr(os, "replace", flaky)
    monkeypatch.setattr(fu.time, "sleep", lambda s: None)
    fu.save_record(rec("w"))
    assert len(pd.read_csv(fu.DATA_FILE)) == 1 and calls["n"] > 3


def test_a_file_that_stays_locked_fails_cleanly_without_leftovers(ledger, monkeypatch):
    def locked(src, dst):
        raise PermissionError(13, "locked")
    monkeypatch.setattr(os, "replace", locked)
    monkeypatch.setattr(fu.time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        fu.save_record(rec("w"))
    assert glob.glob(os.path.join(os.path.dirname(fu.DATA_FILE), ".ledger-*.tmp")) == []
