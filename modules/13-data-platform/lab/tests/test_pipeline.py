import logging
from datetime import date

import polars as pl
import pytest

from crm_platform.lake import POINTER
from crm_platform.pipeline import LABEL, changed_customers, run
from crm_platform.scheduler import pending, run_with_retries, tick
from crm_platform.source import export, late_data, read_tables

DAY1, DAY2, DAY3 = date(2026, 7, 1), date(2026, 7, 2), date(2026, 7, 3)


@pytest.fixture
def day1(settings, lake, bus):
    export(settings, lake, DAY1)
    return run(settings, lake, DAY1, bus)


def test_first_run_publishes_and_sends_every_customer(settings, lake, bus, day1):
    assert day1["status"] == "published"
    assert day1["customers"] == 1200
    assert lake.get_json(POINTER)["run"] == "2026-07-01"
    assert len(bus.events) == day1["events"] == 789  # customers alive at the last snapshot
    event = bus.events[0]
    assert event["type"] == "customer.updated"
    assert event["as_of"] == "2026-06-30"
    assert LABEL not in event["features"]  # the label never leaves gold
    assert {"plan", "active_ratio_3m", "last_nps"} <= set(event["features"])
    # lineage: inputs with checksums, outputs, the checks, the code
    assert len(day1["inputs"]) == 5
    assert all(len(i["sha256"]) == 64 for i in day1["inputs"])
    assert "runs/2026-07-01/gold/customer_360.parquet" in day1["outputs"]
    assert lake.get_json("runs/2026-07-01/_run.json")["status"] == "published"
    assert not (settings.work_dir / "2026-07-01").exists()  # scratch space cleaned


def test_next_day_sends_only_the_changed_customers(settings, lake, day1, make_bus):
    export(settings, lake, DAY2)
    bus = make_bus()
    record = run(settings, lake, DAY2, bus)
    touched = set(late_data(read_tables(settings), DAY2))
    assert record["status"] == "published"
    assert {e["customer_id"] for e in bus.events} == touched
    assert lake.get_json(POINTER)["run"] == "2026-07-02"


def test_a_bad_batch_is_stopped_before_gold(settings, lake, day1, caplog, make_bus):
    export(settings, lake, DAY2, bad=True)
    bus = make_bus()
    with caplog.at_level(logging.ERROR):
        record = run(settings, lake, DAY2, bus)
    assert record["status"] == "blocked"
    failed = [c["name"] for c in record["checks"] if not c["ok"]]
    assert failed == ["monthly_usage: quarantine ≤ 1%"]
    assert bus.events == []
    assert lake.get_json(POINTER)["run"] == "2026-07-01"  # still the last good run
    assert not lake.keys("runs/2026-07-02/gold/")
    assert lake.keys("runs/2026-07-02/quarantine/")  # the bad rows, kept for whoever fixes the source
    assert "ALERT run 2026-07-02 blocked" in caplog.text

    # The CRM fixes its export; a manual re-run publishes it.
    export(settings, lake, DAY2)
    assert run(settings, lake, DAY2, make_bus())["status"] == "published"


def test_a_missing_table_is_stopped(settings, lake, bus):
    export(settings, lake, DAY1)
    lake.s3.delete_object(Bucket=lake.bucket, Key="landing/2026-07-01/nps_responses.csv")
    record = run(settings, lake, DAY1, bus)
    assert record["status"] == "blocked"
    assert record["checks"][0] == {"name": "all tables landed", "ok": False, "detail": "missing: nps_responses"}


def test_changed_customers():
    old = pl.DataFrame({"snapshot": [1, 2, 2], "customer_id": ["A", "A", "B"], "x": [0, 1, 1], LABEL: [0, 0, 0]})
    new = pl.DataFrame({"snapshot": [2, 2, 2], "customer_id": ["A", "B", "C"], "x": [1, 2, 1], LABEL: [1, 0, 0]})
    assert changed_customers(new, old)["customer_id"].to_list() == ["B", "C"]  # A's label changed: not a feature
    assert changed_customers(new, None).height == 3


def test_scheduler_runs_each_landed_date_once(settings, lake, bus):
    export(settings, lake, DAY1)
    export(settings, lake, DAY2)
    assert pending(lake) == ["2026-07-01", "2026-07-02"]
    assert [r["status"] for r in tick(settings, lake, bus)] == ["published", "published"]
    assert pending(lake) == []
    assert tick(settings, lake, bus) == []  # idempotent: nothing new, nothing done


def test_scheduler_retries_a_technical_failure(settings, lake, caplog, make_bus):
    export(settings, lake, DAY1)
    sleeps = []
    record = run_with_retries(settings, lake, "2026-07-01", make_bus(fail_flush=1), sleeps.append)
    assert record["status"] == "published"
    assert sleeps == [2]
    # A failure on every attempt: logged as an ALERT, the date stays pending for the next tick.
    export(settings, lake, DAY3)
    with caplog.at_level(logging.ERROR):
        assert run_with_retries(settings, lake, "2026-07-03", make_bus(fail_flush=9), sleeps.append) is None
    assert "ALERT run 2026-07-03 failed 2 times" in caplog.text
    assert pending(lake) == ["2026-07-03"]
