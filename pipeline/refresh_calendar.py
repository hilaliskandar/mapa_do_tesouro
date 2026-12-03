"""Deterministic source-refresh planning; no network or dispatch."""
import argparse
import collections
import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

CADENCES = {"daily", "weekly", "monthly", "monthly_after20", "quarterly"}


def validate(catalog):
    ids = set()
    ZoneInfo(catalog["timezone"])
    for source in catalog["sources"]:
        sid = source["id"]
        if sid in ids:
            raise ValueError(f"duplicate source {sid}")
        ids.add(sid)
        seen = set()
        if not source["schedule"]:
            raise ValueError(f"empty schedule {sid}")
        for rule in source["schedule"]:
            cadence = rule["cadence"]
            weekday = rule["weekday"]
            months = rule["months"]
            if cadence not in CADENCES:
                raise ValueError(cadence)
            if cadence == "daily":
                if weekday is not None:
                    raise ValueError("daily weekday must be null")
            elif type(weekday) is not int or not 0 <= weekday <= 6:
                raise ValueError("invalid weekday")
            if months is not None and (
                not months
                or len(set(months)) != len(months)
                or any(type(month) is not int or not 1 <= month <= 12 for month in months)
            ):
                raise ValueError("invalid months")
            key = (cadence, weekday, tuple(months or []), rule["action"])
            if key in seen:
                raise ValueError("duplicate rule")
            seen.add(key)
    return catalog


def matches(day, rule):
    months = rule["months"]
    cadence = rule["cadence"]
    if months and day.month not in months:
        return False
    if cadence == "daily":
        return True
    if day.weekday() != rule["weekday"]:
        return False
    if cadence == "weekly":
        return True
    if cadence == "monthly":
        return day.day <= 7
    if cadence == "quarterly":
        return day.month in (1, 4, 7, 10) and day.day <= 7
    if cadence == "monthly_after20":
        return 21 <= day.day <= 27
    raise ValueError(cadence)


def plan(catalog, start, end):
    if end < start:
        raise ValueError("end before start")
    validate(catalog)
    tasks = []
    for offset in range((end - start).days + 1):
        day = start + dt.timedelta(days=offset)
        for source in catalog["sources"]:
            actions = sorted(
                {rule["action"] for rule in source["schedule"] if matches(day, rule)}
            )
            if not actions:
                continue
            tasks.append(
                {
                    "date": day.isoformat(),
                    "source": source["id"],
                    "actions": actions,
                    "key": f"{day.isoformat()}:{source['id']}",
                    "enabled": source["enabled"],
                    "dispatch": False,
                }
            )
    return tasks


def summarize(tasks):
    source_days = collections.Counter(task["source"] for task in tasks)
    actions = collections.Counter(
        f"{task['source']}:{action}"
        for task in tasks
        for action in task["actions"]
    )
    days = collections.Counter(task["date"] for task in tasks)
    return {
        "source_days": len(tasks),
        "distinct_days": len(days),
        "action_count": sum(actions.values()),
        "by_source": dict(sorted(source_days.items())),
        "by_source_action": dict(sorted(actions.items())),
        "multiple_actions_same_source_day": sum(
            len(task["actions"]) > 1 for task in tasks
        ),
        "max_sources_per_day": max(days.values(), default=0),
        "dispatch_count": 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--catalog",
        type=Path,
        default=Path("data/catalogs/source_refresh_calendar.json"),
    )
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    catalog = validate(json.loads(args.catalog.read_text(encoding="utf-8")))
    today = dt.datetime.now(ZoneInfo(catalog["timezone"])).date()
    start = dt.date.fromisoformat(args.start) if args.start else today
    end = dt.date.fromisoformat(args.end) if args.end else start
    tasks = plan(catalog, start, end)
    summary = summarize(tasks)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(
            {
                "mode": "dry_run",
                "catalog_version": catalog["version"],
                "start": start.isoformat(),
                "end": end.isoformat(),
                "summary": summary,
                "tasks": tasks,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print("REFRESH_CALENDAR_SUMMARY", json.dumps(summary))


if __name__ == "__main__":
    main()
