"""The dashboard's alerts for hay that may have been withdrawn but not logged (UN008).

Dates are fixed and "today" is set with the `today` fixture, so every number here can be
checked by hand against DASH007-DASH011.
"""

import datetime
import re

import pytest
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from .models import BaleCount, Log

# usual gap 12, limit 16 (the 9th shortest, 14, plus 2)
USUAL_GAPS = [12, 12, 12, 14, 12, 12, 15, 12, 12, 12]
JAN_1 = datetime.date(2027, 1, 1)


def days_after(date, days):
    return date + datetime.timedelta(days=days)


def noon(date):
    return timezone.make_aware(datetime.datetime.combine(date, datetime.time(12)))


@pytest.fixture
def today(monkeypatch):
    """Call with a date to make it today."""

    def set_today(date):
        monkeypatch.setattr(timezone, "now", lambda: noon(date))

    return set_today


@pytest.fixture
def first(db):
    return BaleCount.objects.create(name="first", total=0)


def log_hay(hay_type, date, direction="WITHDRAW"):
    Log.objects.create(
        date=noon(date), hay_type=hay_type, direction=direction, amount=20, horse_count=3
    )


def log_history(hay_type, latest, gaps=USUAL_GAPS):
    """Withdrawals with these gaps between them, the last one on `latest`. Returns the dates."""
    dates = [latest]
    for gap in reversed(gaps):
        dates.insert(0, days_after(dates[0], -gap))
    for date in dates:
        log_hay(hay_type, date)
    return dates


def dashboard(client):
    return client.get(reverse("index")).content.decode()


def alert(client):
    """The alert's HTML, or None when there is no alert."""
    found = re.search(r'<div id="missing-alert".*?</div>', dashboard(client), re.DOTALL)
    return found and found.group()


def listed_gaps(client):
    """The HTML of each listed past gap, in page order."""
    return re.findall(r'<div class="missing-gap\b.*?</div>', dashboard(client), re.DOTALL)


def press_nothing_missing(client, html):
    """Submit the Nothing missing form in this piece of the page, as a browser would."""
    assert "Nothing missing" in html
    form = re.search(r'<form[^>]*action="([^"]+)".*?</form>', html, re.DOTALL)
    date = re.search(r'name="date" value="([^"]*)"', form.group())
    response = client.post(form.group(1), {"date": date.group(1)} if date else {})
    assert response.status_code == 302


def days_shown(html):
    """Every "N days" in this piece of the page, in order."""
    return [int(number) for number in re.findall(r"(\d+) days", html)]


# ------------------------------------------------------------ the alert


@pytest.mark.requirement("DASH007", "DASH010", "DASH011")
def test_alert_when_latest_withdrawal_is_over_the_limit(client, first, today):
    log_history(first, JAN_1)
    log_hay(first, days_after(JAN_1, 16), "DEPOSIT")  # a delivery doesn't count
    today(days_after(JAN_1, 17))

    html = alert(client)

    assert html is not None
    assert days_shown(html) == [17, 12]  # since the latest withdrawal, then the usual gap
    assert date_format(JAN_1) in html
    assert f'href="{reverse("log-add")}"' in html
    page = dashboard(client)
    assert page.index("View Usage Chart") < page.index(html[:30])
    assert page.index(html[:30]) < page.index('<table id="hay-table"')


@pytest.mark.requirement("DASH007", "DASH011")
def test_no_alert_at_the_limit(client, first, today):
    log_history(first, JAN_1)
    today(days_after(JAN_1, 16))

    assert alert(client) is None


@pytest.mark.requirement("DASH011")
@pytest.mark.parametrize("gaps", [USUAL_GAPS[:9], None], ids=["9 gaps", "no logs"])
def test_no_alert_with_too_little_history(client, first, today, gaps):
    if gaps:
        log_history(first, JAN_1, gaps)
    today(days_after(JAN_1, 60))

    assert alert(client) is None


@pytest.mark.requirement("DASH011")
def test_gap_that_ended_365_days_before_is_not_used(client, first, today):
    # the ten later gaps add up to 365 days, so the 100-day gap ended 365 days before
    # January 1. Limit 47 (the 9th of ten, 45, plus 2); it would be 50 if the 100 counted.
    log_history(first, JAN_1, [100] + [34] * 8 + [45, 48])
    today(days_after(JAN_1, 48))

    assert alert(client) is not None


@pytest.mark.requirement("DASH010")
def test_second_cutting_the_next_day_is_the_same_withdrawal(client, first, today):
    second = BaleCount.objects.create(name="second", total=0)
    for date in log_history(first, JAN_1):
        log_hay(second, days_after(date, 1))
    today(days_after(JAN_1, 17))

    # dated the first day (17 days, not 16) and no 1-day gaps (usual still 12)
    assert days_shown(alert(client) or "") == [17, 12]


# ------------------------------------------------------------ past gaps


@pytest.mark.requirement("DASH008")
def test_past_gap_stays_listed_after_later_hay_is_logged(client, first, today):
    log_history(first, JAN_1)
    log_hay(first, datetime.date(2027, 1, 21))
    today(datetime.date(2027, 1, 22))

    [gap] = listed_gaps(client)
    assert days_shown(gap) == [20]
    assert date_format(JAN_1) in gap
    assert date_format(datetime.date(2027, 1, 21)) in gap
    assert f'href="{reverse("log-add")}"' in gap

    log_hay(first, datetime.date(2027, 1, 30))
    today(datetime.date(2027, 1, 31))
    assert [days_shown(gap) for gap in listed_gaps(client)] == [[20]]


@pytest.mark.requirement("DASH008")
def test_withdrawal_dated_inside_the_gap_removes_it(client, first, today):
    log_history(first, JAN_1)
    log_hay(first, datetime.date(2027, 1, 21))
    today(datetime.date(2027, 1, 22))
    assert len(listed_gaps(client)) == 1

    log_hay(first, datetime.date(2027, 1, 11))

    assert listed_gaps(client) == []


@pytest.mark.requirement("DASH008")
@pytest.mark.parametrize(
    "gap_end, listed", [(datetime.date(2026, 4, 30), 0), (datetime.date(2026, 5, 1), 1)]
)
def test_only_gaps_ending_on_or_after_may_1_2026_are_listed(client, first, today, gap_end, listed):
    log_history(first, days_after(gap_end, -20))
    log_hay(first, gap_end)
    today(days_after(gap_end, 1))

    assert len(listed_gaps(client)) == listed


@pytest.mark.requirement("DASH008", "DASH009")
@pytest.mark.parametrize("pressed, left", [(0, [20]), (1, [25])], ids=["newer", "older"])
def test_gaps_are_newest_first_and_cleared_one_at_a_time(client, first, today, pressed, left):
    log_history(first, JAN_1)
    log_hay(first, datetime.date(2027, 1, 21))  # 20 days
    log_hay(first, datetime.date(2027, 2, 15))  # 25 days
    today(datetime.date(2027, 2, 16))
    gaps = listed_gaps(client)
    assert [days_shown(gap) for gap in gaps] == [[25], [20]]

    press_nothing_missing(client, gaps[pressed])

    assert [days_shown(gap) for gap in listed_gaps(client)] == [left]


# ------------------------------------------------------------ Nothing missing


@pytest.mark.requirement("DASH009")
def test_nothing_missing_restarts_the_alerts_count(client, first, today):
    log_history(first, JAN_1)
    today(days_after(JAN_1, 17))
    press_nothing_missing(client, alert(client) or "")
    assert alert(client) is None

    today(days_after(JAN_1, 17 + 16))
    assert alert(client) is None

    today(days_after(JAN_1, 17 + 17))
    assert days_shown(alert(client) or "") == [34, 12]


@pytest.mark.requirement("DASH009")
def test_gap_is_not_listed_when_hay_is_withdrawn_soon_after_nothing_missing(client, first, today):
    log_history(first, JAN_1)
    today(days_after(JAN_1, 17))
    press_nothing_missing(client, alert(client) or "")

    log_hay(first, days_after(JAN_1, 22))
    today(days_after(JAN_1, 23))

    assert listed_gaps(client) == []


@pytest.mark.requirement("DASH009")
def test_opening_the_buttons_address_records_nothing(client, first, today):
    log_history(first, JAN_1)
    today(days_after(JAN_1, 17))
    before = alert(client)
    assert before is not None

    client.get(re.search(r'action="([^"]+)"', before).group(1))

    assert alert(client) is not None
