"""Data validation against the configured game rules.

Validation never modifies observations. Invalid rows are excluded from the
analysis dataset and every exclusion is reported with its reason.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ..config import GameConfig
from ..data_model import DrawHistory


@dataclass
class Issue:
    severity: str          # "error" (row excluded) | "warning" | "info"
    code: str
    message: str
    key: str | None = None
    source: str | None = None


@dataclass
class ValidationReport:
    total_records: int = 0
    valid_records: int = 0
    issues: list[Issue] = field(default_factory=list)

    def add(self, severity: str, code: str, message: str, key=None, source=None) -> None:
        self.issues.append(Issue(severity, code, message, key, source))

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for i in self.issues:
            out[i.code] = out.get(i.code, 0) + 1
        return out

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "error"]

    def to_dict(self) -> dict:
        return {
            "total_records": self.total_records,
            "valid_records": self.valid_records,
            "issue_counts": self.counts(),
            "issues": [i.__dict__ for i in self.issues[:500]],
            "issues_truncated": len(self.issues) > 500,
        }


def validate_records(records: pd.DataFrame, game: GameConfig) -> tuple[DrawHistory, ValidationReport]:
    """Validate canonical raw records and build a chronological DrawHistory."""
    rep = ValidationReport(total_records=len(records))
    k = game.numbers_per_draw
    keep_rows = []
    nums_out, bonus_out = [], []

    eff_from = pd.Timestamp(game.effective_from) if game.effective_from else None
    eff_until = pd.Timestamp(game.effective_until) if game.effective_until else None
    b_lo = game.bonus.min_number if game.bonus.min_number is not None else game.min_number
    b_hi = game.bonus.max_number if game.bonus.max_number is not None else game.max_number

    for i, row in enumerate(records.itertuples(index=False)):
        key, src = row.key, row.source
        date = row.date
        if pd.isna(date):
            rep.add("error", "missing_date", "date missing or unparseable", key, src)
            continue
        date = pd.Timestamp(date)
        if eff_from is not None and date < eff_from:
            rep.add("info", "outside_effective_period", f"{date.date()} before effective_from", key, src)
            continue
        if eff_until is not None and date > eff_until:
            rep.add("info", "outside_effective_period", f"{date.date()} after effective_until", key, src)
            continue
        nums = row.numbers
        if nums is None or len(nums) == 0:
            rep.add("error", "missing_numbers", "no numbers present", key, src)
            continue
        if any(n is None for n in nums):
            rep.add("error", "unparseable_number", f"non-integer or missing value in {nums}", key, src)
            continue
        if len(nums) != k:
            rep.add("error", "wrong_count", f"expected {k} numbers, found {len(nums)}: {nums}", key, src)
            continue
        if any(n < game.min_number or n > game.max_number for n in nums):
            rep.add("error", "out_of_range", f"numbers {nums} outside [{game.min_number},{game.max_number}]", key, src)
            continue
        if not game.replacement and len(set(nums)) != len(nums):
            rep.add("error", "repeated_number", f"repeated number in draw without replacement: {nums}", key, src)
            continue
        b = None
        if game.bonus.enabled:
            bn = row.bonus
            if bn is None or len(bn) == 0 or any(x is None for x in bn):
                rep.add("warning", "missing_bonus", "bonus missing or unparseable", key, src)
                b = [-1] * game.bonus.count
            elif len(bn) != game.bonus.count:
                rep.add("warning", "bonus_count", f"expected {game.bonus.count} bonus numbers, found {bn}", key, src)
                b = [-1] * game.bonus.count
            elif any(x < b_lo or x > b_hi for x in bn):
                rep.add("warning", "bonus_out_of_range", f"bonus {bn} outside [{b_lo},{b_hi}]", key, src)
                b = [-1] * game.bonus.count
            else:
                if game.bonus.same_pool and set(bn) & set(nums) and not game.replacement:
                    rep.add("warning", "bonus_overlaps_main", f"bonus {bn} duplicates a main number {nums}", key, src)
                b = list(bn)
        keep_rows.append((date, key, src, i))
        nums_out.append(list(nums))
        bonus_out.append(b)

    if not keep_rows:
        rep.valid_records = 0
        empty = DrawHistory(game, np.zeros((0, k), dtype=np.int64), np.array([], dtype="datetime64[ns]"))
        return empty, rep

    order = sorted(range(len(keep_rows)), key=lambda j: (keep_rows[j][0], keep_rows[j][3]))
    # Detect exact duplicates (same key and numbers) and conflicting duplicates.
    seen: dict[str, list[int]] = {}
    final = []
    for j in order:
        date, key, src, _ = keep_rows[j]
        sig = sorted(nums_out[j]) if not game.ordered else nums_out[j]
        if key in seen:
            if seen[key] == sig:
                rep.add("warning", "duplicate_record", "exact duplicate removed from analysis set", key, src)
            else:
                rep.add("error", "conflicting_duplicate",
                        f"key has conflicting numbers {seen[key]} vs {sig}; later record excluded", key, src)
            continue
        seen[key] = sig
        final.append(j)

    dates = np.array([keep_rows[j][0] for j in final], dtype="datetime64[ns]")
    numbers = np.array([nums_out[j] for j in final], dtype=np.int64)
    bonus = np.array([bonus_out[j] for j in final], dtype=np.int64) if game.bonus.enabled else None
    sources = np.array([keep_rows[j][2] for j in final], dtype=object)

    # Temporal sanity checks (informational).
    if len(dates) > 2:
        gaps = np.diff(dates).astype("timedelta64[D]").astype(int)
        med = float(np.median(gaps)) if len(gaps) else 0.0
        long_gaps = np.where(gaps > max(14, 4 * med))[0]
        for g in long_gaps[:50]:
            rep.add("info", "long_gap",
                    f"{gaps[g]} days between {pd.Timestamp(dates[g]).date()} and {pd.Timestamp(dates[g + 1]).date()}")
    rep.valid_records = len(final)
    hist = DrawHistory(game, numbers, dates, bonus, sources)
    if not game.ordered and not hist.is_sorted_by_source():
        rep.add("info", "unordered_source", "source rows are not sorted; draw order retained as reported")
    return hist, rep
