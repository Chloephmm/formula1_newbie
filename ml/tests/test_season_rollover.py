from datetime import datetime, timezone

import pandas as pd

from test_pipeline_integration import _load_script


def test_official_opener_and_grid():
    script = _load_script("precompute_confirmed")
    event = script.build_next_event("2026-12-07", observed_at=datetime(2026, 12, 7, tzinfo=timezone.utc))
    assert (event["season"], event["round"], event["circuit_id"]) == (2027, 1, "bahrain")
    assert event["qualifying_start_at"] == "2027-03-13T16:00:00Z"
    assert len(event["roster"]) == 22
    assert {r["code"] for r in event["roster"] if r["constructor_id"] == "haas"} == {"BEA", "CAM"}
    assert not event["roster_source"]["provisional"]


def test_no_calendar_skips_only_snapshot(monkeypatch, tmp_path):
    import precompute_confirmed
    monkeypatch.setattr(precompute_confirmed, "DATA_ROOT", tmp_path)
    refresh = _load_script("refresh_for_next_race")
    calls = []
    refresh.run_refresh(asof="2099-12-24", seasons=[2099], no_fetch=True,
                        no_snapshot=False, backtest=True, backtest_step=lambda: calls.append("metrics"))
    assert calls == ["metrics"]


def test_empty_refresh_preserves_cache(tmp_path, monkeypatch):
    refresh = _load_script("refresh_for_next_race")
    monkeypatch.setattr(refresh.cache, "RAW_DIR", tmp_path)
    path = tmp_path / "schedule_2030.parquet"
    pd.DataFrame([{"season": 2030, "round": 1}]).to_parquet(path)
    original = path.read_bytes()
    monkeypatch.setattr(refresh, "_ENDPOINTS", {"schedule": lambda year: pd.DataFrame()})
    refresh._fetch([2030])
    assert path.read_bytes() == original


def test_discovers_next_year_only_after_finale(monkeypatch, tmp_path):
    refresh = _load_script("refresh_for_next_race")
    monkeypatch.setattr(refresh.cache, "RAW_DIR", tmp_path)
    calls = []
    monkeypatch.setattr(refresh.jolpica, "get_schedule", lambda year: calls.append(year) or pd.DataFrame())
    pd.DataFrame([{"date": "2030-12-08"}]).to_parquet(tmp_path / "schedule_2030.parquet")
    refresh.discover_next_season("2030-12-08")
    assert not calls
    refresh.discover_next_season("2030-12-09")
    assert calls == [2031]


def test_next_calendar_reaches_web_and_model_without_future_results(tmp_path, monkeypatch):
    import json
    from src.model import event_forecast

    refresh = _load_script("refresh_for_next_race")
    monkeypatch.setattr(refresh.cache, "RAW_DIR", tmp_path)
    monkeypatch.setattr(event_forecast, "RAW", tmp_path)
    monkeypatch.setattr(refresh, "CALENDAR", tmp_path / "calendar.json")
    pd.DataFrame([{"date": "2030-12-08"}]).to_parquet(tmp_path / "schedule_2030.parquet")
    event = dict(season=2031, round=1, date="2031-03-16", race_name="Australian Grand Prix",
                 circuit_id="albert_park", circuit_name="Albert Park", locality="Melbourne",
                 country="Australia", race_start_at="2031-03-16T05:00:00Z",
                 qualifying_start_at="2031-03-15T05:00:00Z", schedule_source="jolpica",
                 schedule_updated_at="2030-12-09T00:00:00Z")
    monkeypatch.setattr(refresh.jolpica, "get_schedule", lambda year: pd.DataFrame([event]))
    refresh.discover_next_season("2030-12-09")
    assert event_forecast.next_race("2030-12-09")["season"] == 2031
    assert json.loads(refresh.CALENDAR.read_text())[0]["race_name"] == event["race_name"]
    assert not (tmp_path / "results_2031.parquet").exists()


def test_accuracy_advances_with_results():
    backtest = _load_script("backtest_live")
    assert backtest.windows(pd.DataFrame({"season": [2027, 2028]})) == [
        ("2026-2028", 2026), ("2027-2028", 2027), ("2028 only", 2028)
    ]


def test_monitor_uses_timed_seed_if_source_has_no_qualifying(tmp_path):
    monitor = _load_script("check_qualifying")
    event = {"season": 2031, "round": 1, "circuit_id": "bahrain"}
    row = dict(event, race_start_at="2031-03-16T15:00:00Z", qualifying_start_at="2031-03-15T16:00:00Z")
    pd.DataFrame([row]).to_parquet(tmp_path / "schedule_2031.parquet")
    partial = pd.DataFrame([dict(row, qualifying_start_at=None)])
    for response in [partial, pd.DataFrame()]:
        assert monitor.active_schedule_row(response, event, tmp_path).iloc[0].to_dict() == row
