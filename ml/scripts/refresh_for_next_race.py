"""One-command weekend refresh for the next Grand Prix.

Runs the recurring chores in order:
  1. (re)fetch the in-progress season from Jolpica  -> ml/data/raw/*.parquet
  2. confirm the next-race snapshot when available -> web/public/data/prediction_feed.json
  3. (optional) regenerate the accuracy backtest    -> ml/models/live_metrics.json

After the finale, look ahead one season. A missing calendar defers only the
next forecast. Fetch, validation and publication errors still fail the job.

Run from the repo root (macOS needs libomp — see ml/scripts/fix_libomp_macos.sh):
    python ml/scripts/refresh_for_next_race.py                 # fetch + snapshot
    python ml/scripts/refresh_for_next_race.py --backtest      # + refresh the accuracy bar
    python ml/scripts/refresh_for_next_race.py --no-fetch      # use cached data (skip Jolpica)
    python ml/scripts/refresh_for_next_race.py --asof 2026-07-02
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ML_DIR = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ML_DIR))
sys.path.insert(0, str(SCRIPTS))

from src.data import cache, jolpica  # noqa: E402

_ENDPOINTS = {
    "results": jolpica.get_race_results,
    "qualifying": jolpica.get_qualifying,
    "driver_standings": jolpica.get_driver_standings,
    "constructor_standings": jolpica.get_constructor_standings,
    "schedule": jolpica.get_schedule,
}


CALENDAR = ML_DIR.parent / "web/public/data/calendar.json"


def save_schedule(year, frame):
    """Publish a complete, timed calendar only. Never erase a better seed."""
    path = cache.RAW_DIR / f"schedule_{year}.parquet"
    if frame.empty:
        print(f"  No schedule returned for {year}. Keeping any cached calendar.")
        return
    if not frame["season"].eq(year).all() or sorted(frame["round"]) != list(range(1, len(frame) + 1)):
        raise ValueError(f"Invalid schedule rounds for {year}")
    if frame[["date", "race_start_at", "qualifying_start_at"]].isna().any().any():
        print(f"  Waiting for complete {year} session times.")
        return
    frame = frame.sort_values("round").reset_index(drop=True)
    starts = pd.to_datetime(frame["race_start_at"], utc=True)
    qualifying = pd.to_datetime(frame["qualifying_start_at"], utc=True)
    if (not starts.is_monotonic_increasing or not starts.is_unique
            or not starts.dt.year.eq(year).all()
            or not starts.dt.strftime("%Y-%m-%d").eq(frame["date"]).all()
            or not (qualifying < starts).all()):
        raise ValueError(f"Inconsistent calendar timestamps for {year}")
    previous = None
    if path.exists():
        previous = pd.read_parquet(path).sort_values("round").reset_index(drop=True)
        if len(frame) < len(previous):
            raise ValueError(f"Refusing truncated schedule for {year}")
        keys = ["circuit_id", "race_start_at", "qualifying_start_at"]
        if set(keys).issubset(previous) and previous[keys].equals(frame[keys]):
            frame = previous
        elif "circuit_id" in previous:
            prior = previous.set_index(["circuit_id", "date"])
            for field in ("sprint_start_at", "sprint_qualifying_start_at", "local_date"):
                if field in previous:
                    keys = pd.MultiIndex.from_frame(frame[["circuit_id", "date"]])
                    fallback = pd.Series(prior[field].reindex(keys).values)
                    frame[field] = frame[field].fillna(fallback) if field in frame else fallback
    cache.RAW_DIR.mkdir(parents=True, exist_ok=True)
    if frame is not previous:
        frame.to_parquet(path, index=False)
    calendar = json.loads(CALENDAR.read_text(encoding="utf-8")) if CALENDAR.exists() else []
    if not calendar or year >= calendar[0]["season"]:
        records = json.loads(frame.to_json(orient="records"))
        if records == calendar:
            return
        CALENDAR.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def discover_next_season(asof):
    today = date.fromisoformat(asof)
    path = cache.RAW_DIR / f"schedule_{today.year}.parquet"
    if not path.exists():
        return
    calendar = pd.read_parquet(path)
    if calendar.empty or pd.to_datetime(calendar["date"]).max().date() >= today:
        return
    year = today.year + 1
    save_schedule(year, jolpica.get_schedule(year))


def _fetch(seasons) -> None:
    for s in seasons:
        for name, fn in _ENDPOINTS.items():
            if name == "schedule":
                df = fn(s)
                save_schedule(s, df)
            else:
                df = cache.cached(f"{name}_{s}", lambda fn=fn, s=s: fn(s), refresh=True)
            print(f"  {name}_{s} rows={len(df)}")


def _precompute(asof: str) -> None:
    import precompute_confirmed  # sibling script
    precompute_confirmed.main(asof)


def _backtest() -> None:
    from backtest_live import _podium_backtest, _quali_backtest  # sibling script
    from src.features.build_features import build_feature_table
    payload = {"podium": _podium_backtest(build_feature_table()), "quali": _quali_backtest()}
    out = ML_DIR / "models" / "live_metrics.json"
    out.write_text(json.dumps(payload, indent=2))
    print(f"  wrote {out.relative_to(ML_DIR.parent)}")
    _saved_evaluation()


def _saved_evaluation() -> None:
    from check_qualifying import _load_history
    from src.pipeline.evaluation import evaluate_saved
    from src.publication.race_results import export_race_results
    data_root = ML_DIR.parent / 'web/public/data'
    metrics = evaluate_saved(data_root, _load_history()['results'])
    (ML_DIR / 'models/saved_forecast_metrics.json').write_text(json.dumps(metrics, indent=2))
    index_path = data_root / 'predictions/index.json'
    if index_path.exists():
        export_race_results(ML_DIR / 'data/raw', data_root,
                            json.loads(index_path.read_text(encoding='utf-8')), dry_run=False)


def run_refresh(
    *,
    asof: str,
    seasons,
    no_fetch: bool,
    no_snapshot: bool,
    backtest: bool,
    fetch_step=_fetch,
    precompute_step=_precompute,
    backtest_step=_backtest,
) -> None:
    """Run every Monday responsibility, preserving completed independent work.

    Snapshot generation is intentionally isolated from the accuracy backtest. If it
    fails, the backtest still runs and the caller receives the original failure only
    after all independent work has completed. The workflow's always-run publisher
    then saves fetched data and metrics before re-reporting the job failure.
    """

    failures: list[tuple[str, BaseException]] = []
    if no_fetch:
        print("[1/3] Skipping fetch (--no-fetch).")
    else:
        print(f"[1/3] Fetching {seasons} from Jolpica …")
        try:
            fetch_step(seasons)
            if date.fromisoformat(asof).year in seasons:
                discover_next_season(asof)
        except BaseException as exc:
            failures.append(("fetch", exc))
            print(f"  fetch failed: {exc}")

    if no_snapshot:
        print("[2/3] Skipping next-race snapshot (--no-snapshot).")
    else:
        print("[2/3] Precomputing next-race snapshot …")
        try:
            precompute_step(asof)
        except BaseException as exc:
            failures.append(("snapshot", exc))
            print(f"  snapshot failed: {exc}")

    if backtest:
        print("[3/3] Regenerating accuracy backtest (a few minutes) …")
        try:
            backtest_step()
        except BaseException as exc:
            failures.append(("backtest", exc))
            print(f"  backtest failed: {exc}")
    else:
        print("[3/3] Skipping backtest (pass --backtest to refresh the accuracy bar).")

    if failures:
        summary = "; ".join(f"{name}: {exc}" for name, exc in failures)
        raise RuntimeError(f"Monday refresh completed with failures: {summary}")
    print("Done.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default=date.today().isoformat(),
                    help="as-of date (YYYY-MM-DD); defaults to today")
    ap.add_argument("--seasons", type=int, nargs="*", default=None,
                    help="seasons to refresh (default: current year)")
    ap.add_argument("--no-fetch", action="store_true", help="use cached data, skip Jolpica")
    ap.add_argument("--no-snapshot", action="store_true",
                    help="skip the next-race snapshot (e.g. the Monday accuracy-bar job)")
    ap.add_argument("--backtest", action="store_true",
                    help="also regenerate live_metrics.json for the accuracy bar (slow)")
    args = ap.parse_args()

    run_refresh(
        asof=args.asof,
        seasons=args.seasons or [date.fromisoformat(args.asof).year],
        no_fetch=args.no_fetch,
        no_snapshot=args.no_snapshot,
        backtest=args.backtest,
    )


if __name__ == "__main__":
    main()
