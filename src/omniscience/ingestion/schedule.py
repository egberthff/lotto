"""Draw schedule utilities (when to check for newly published results).

Ultra Lotto 6/58 is drawn on scheduled weekdays at a fixed local time. The
schedule is configuration; the validator additionally reports historical draws
on unexpected weekdays (schedules have changed in the past and holidays shift
draws), so the configuration can be checked against the data itself.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

WEEKDAY_NAMES = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]


def parse_weekdays(names: list[str | int]) -> list[int]:
    out = []
    for n in names:
        if isinstance(n, int):
            out.append(n)
        else:
            out.append(WEEKDAY_NAMES.index(str(n).strip().upper()[:3]))
    return sorted(set(out))


class DrawSchedule:
    def __init__(self, weekdays: list[str | int], draw_time: str = "21:00", utc_offset_hours: float = 8.0,
                 check_delay_minutes: int = 60):
        self.weekdays = parse_weekdays(weekdays)
        hh, mm = (int(x) for x in draw_time.split(":"))
        self.draw_hour, self.draw_minute = hh, mm
        self.tz = timezone(timedelta(hours=utc_offset_hours))
        self.check_delay = timedelta(minutes=check_delay_minutes)

    @classmethod
    def from_config(cls, cfg: dict) -> "DrawSchedule":
        return cls(cfg.get("weekdays", ["TUE", "FRI", "SUN"]), cfg.get("draw_time", "21:00"),
                   float(cfg.get("utc_offset_hours", 8)), int(cfg.get("check_delay_minutes", 60)))

    def next_draw(self, now: datetime | None = None) -> datetime:
        now = (now or datetime.now(timezone.utc)).astimezone(self.tz)
        for add in range(0, 8):
            day = (now + timedelta(days=add)).date()
            if day.weekday() in self.weekdays:
                dt = datetime(day.year, day.month, day.day, self.draw_hour, self.draw_minute, tzinfo=self.tz)
                if dt > now:
                    return dt
        raise RuntimeError("no scheduled draw day configured")

    def last_draw(self, now: datetime | None = None) -> datetime:
        now = (now or datetime.now(timezone.utc)).astimezone(self.tz)
        for sub in range(0, 8):
            day = (now - timedelta(days=sub)).date()
            if day.weekday() in self.weekdays:
                dt = datetime(day.year, day.month, day.day, self.draw_hour, self.draw_minute, tzinfo=self.tz)
                if dt <= now:
                    return dt
        raise RuntimeError("no scheduled draw day configured")

    def next_check(self, now: datetime | None = None) -> datetime:
        return self.next_draw(now) + self.check_delay


def weekday_profile(dates: np.ndarray) -> dict[str, int]:
    c = Counter(pd.DatetimeIndex(dates).day_of_week)
    return {WEEKDAY_NAMES[d]: int(c.get(d, 0)) for d in range(7)}


def missing_scheduled_dates(dates: np.ndarray, weekdays: list[int], start=None, end=None) -> list[str]:
    """Scheduled draw dates within the data span that have no record (holidays, gaps in the archive)."""
    if len(dates) == 0:
        return []
    di = pd.DatetimeIndex(dates).normalize()
    start = pd.Timestamp(start) if start else di.min()
    end = pd.Timestamp(end) if end else di.max()
    rng = pd.date_range(start, end, freq="D")
    expected = rng[rng.day_of_week.isin(weekdays)]
    have = set(di)
    return [str(d.date()) for d in expected if d not in have]
