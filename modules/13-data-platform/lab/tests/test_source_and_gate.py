from datetime import date

from crm_data.ingest import TableResult

from crm_platform.gate import check_batch
from crm_platform.source import LAST_MONTH, build_extract, export, first_day, late_data, read_tables

DAY1, DAY2, DAY3 = date(2026, 7, 1), date(2026, 7, 2), date(2026, 7, 3)


def june(tables, cid):
    return next(r for r in tables["monthly_usage"] if r["customer_id"] == cid and r["month"] == LAST_MONTH)


def test_the_first_extract_is_the_scenario(settings):
    assert first_day(settings) == DAY1
    assert build_extract(settings, DAY1) == read_tables(settings)


def test_late_data_is_reproducible_and_adds_up(settings):
    base = read_tables(settings)
    touched = late_data(read_tables(settings), DAY2)
    assert touched == late_data(read_tables(settings), DAY2)  # same date, same customers
    assert len(touched) == 12
    day2, day3 = build_extract(settings, DAY2), build_extract(settings, DAY3)
    cid = touched[0]
    assert int(june(day2, cid)["active_users"]) < int(june(base, cid)["active_users"])
    assert len(day3["nps_responses"]) == len(base["nps_responses"]) + 24  # day 2's and day 3's answers


def test_a_bad_extract_breaks_the_usage_contract(settings):
    tables = build_extract(settings, DAY2, bad=True)
    rows = [r for r in tables["monthly_usage"] if r["month"] == LAST_MONTH]
    assert sum(int(r["active_users"]) > int(r["seats"]) for r in rows) > len(rows) / 2


def test_export_lands_five_files(settings, lake):
    keys = export(settings, lake, DAY1)
    assert sorted(keys) == lake.keys("landing/2026-07-01/")
    assert len(keys) == 5
    assert lake.folders("landing/") == ["2026-07-01"]


def result(table, rows_in, bad):
    return TableResult(table, rows_in=rows_in, rows_valid=rows_in - bad, rows_quarantined=bad)


def test_gate(settings):
    tables = {"customers", "monthly_usage"}
    good = [result("customers", 1000, 0), result("monthly_usage", 1000, 10)]
    assert all(c.ok for c in check_batch(settings, good, tables, tables, 789, 789))
    assert all(c.ok for c in check_batch(settings, good, tables, tables, 789, None))  # nothing published yet

    checks = check_batch(settings, [result("monthly_usage", 1000, 11)], {"monthly_usage"}, tables, 700, 789)
    failed = {c.name: c.detail for c in checks if not c.ok}
    assert failed == {
        "all tables landed": "missing: customers",
        "monthly_usage: quarantine ≤ 1%": "11 of 1000 rows (1.1%)",
        "customers shrink ≤ 5%": "789 → 700",
    }
