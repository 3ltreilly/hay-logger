"""Find withdrawals that may have been forgotten (UN008, DASH007-DASH011)."""

import datetime
import math

from django.utils import timezone

from .models import AllLogged, Log

FIRST_GAP_END = datetime.date(2026, 5, 1)  # earlier past gaps are not listed
MIN_GAPS = 10  # with fewer there is too little history to know what's usual
EXTRA_DAYS = 2


def withdrawal_dates():
    """Local date of each withdrawal, oldest first; logs a day apart are one withdrawal."""
    logs = Log.objects.filter(direction="WITHDRAW").order_by("date")
    dates = []
    for logged_at in logs.values_list("date", flat=True):
        # dates come back in UTC; the user thinks in local days
        day = timezone.localdate(logged_at)
        if not dates or (day - dates[-1]).days > 1:
            dates.append(day)
    return dates


def usual_gap_and_limit(dates):
    """Usual gap and limit in days as of the last of `dates`; None with too little history."""
    gaps = sorted(
        (end - start).days for start, end in zip(dates, dates[1:]) if (dates[-1] - end).days < 365
    )
    if len(gaps) < MIN_GAPS:
        return None
    usual = gaps[(len(gaps) - 1) // 2]
    # n * 9 / 10, not 0.9 * n, so rounding up is exact
    limit = gaps[math.ceil(len(gaps) * 9 / 10) - 1] + EXTRA_DAYS
    return usual, limit


def is_too_long(start, end, limit, all_logged):
    """Is start to end over the limit, counting from the last "nothing missing" in between?"""
    count_from = max([start, *(date for date in all_logged if start < date <= end)])
    return (end - count_from).days > limit


def missing_log_alerts():
    """Dashboard context: the current alert (or None) and the past gaps, newest first."""
    dates = withdrawal_dates()
    all_logged = list(AllLogged.objects.values_list("date", flat=True))
    today = timezone.localdate()

    # the last gap is still open: it runs from the latest withdrawal to today
    alert = None
    past_gaps = []
    for index, start in enumerate(dates):
        is_open = index == len(dates) - 1
        end = today if is_open else dates[index + 1]
        if not is_open and end < FIRST_GAP_END:
            continue
        # only what was known when the gap started, so later logs don't change the answer
        history = usual_gap_and_limit(dates[: index + 1])
        if history is None:
            continue
        usual, limit = history
        if is_too_long(start, end, limit, all_logged):
            gap = {"start": start, "end": end, "days": (end - start).days, "usual": usual}
            if is_open:
                alert = gap
            else:
                past_gaps.insert(0, gap)
    return {"missing_alert": alert, "missing_gaps": past_gaps}
