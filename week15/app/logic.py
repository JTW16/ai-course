"""목록 정렬, D-day, 캘린더 링크 (SPEC 4-4, 7장 캘린더 링크 규칙).

Flask와 DB에 의존하지 않는 순수 함수만 둔다. 테스트는 app/test_app.py.
"""
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote, urlencode

# 한국은 서머타임이 없으므로 고정 +09:00으로 충분하다 (윈도우에 tzdata가 없어도 동작).
KST = timezone(timedelta(hours=9), "Asia/Seoul")
WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]
CALENDAR_BASE = "https://calendar.google.com/calendar/render"


def today_kst():
    return datetime.now(KST).date()


def to_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def dday(date_str, today):
    """'D-day', 'D-3', 'D+2'. 날짜가 없으면 'D-?'."""
    d = to_date(date_str)
    if d is None:
        return "D-?"
    diff = (d - today).days
    if diff == 0:
        return "D-day"
    return f"D-{diff}" if diff > 0 else f"D+{-diff}"


def format_date(date_str):
    """'2026-11-18' → '11/18 (수)'. 없으면 '?'."""
    d = to_date(date_str)
    if d is None:
        return "?"
    return f"{d.month}/{d.day} ({WEEKDAYS[d.weekday()]})"


def calendar_url(event):
    """구글 캘린더 새 일정 링크. 날짜가 없으면 None.

    - 날짜+시간: 그 시각부터 1시간
    - 날짜만: 종일 일정 (종료일은 다음 날)
    """
    d = to_date(event.get("date"))
    if d is None:
        return None

    params = {"action": "TEMPLATE", "text": event.get("title") or "일정"}
    time_str = event.get("time")
    if time_str:
        hour, minute = map(int, time_str.split(":"))
        start = datetime(d.year, d.month, d.day, hour, minute)
        end = start + timedelta(hours=1)
        params["dates"] = f"{start:%Y%m%dT%H%M%S}/{end:%Y%m%dT%H%M%S}"
        params["ctz"] = "Asia/Seoul"
    else:
        params["dates"] = f"{d:%Y%m%d}/{d + timedelta(days=1):%Y%m%d}"
    if event.get("place"):
        params["location"] = event["place"]
    if event.get("note"):
        params["details"] = event["note"]
    return CALENDAR_BASE + "?" + urlencode(params, quote_via=quote, safe="/")


def decorate(event, today):
    """템플릿에서 쓸 표시용 값을 붙인 dict."""
    ev = dict(event)
    d = to_date(ev.get("date"))
    ev["dday"] = dday(ev.get("date"), today)
    ev["date_text"] = format_date(ev.get("date"))
    ev["time_text"] = ev.get("time") or "?"
    ev["place_text"] = ev.get("place") or "?"
    ev["is_past"] = d is not None and d < today
    ev["is_today"] = d == today
    ev["incomplete"] = not ev.get("date") or not ev.get("time")  # S1
    ev["calendar_url"] = calendar_url(ev)
    return ev


def sort_events(events, today):
    """다가오는 일정(가까운 순) → 날짜 없는 일정(최근 저장 순) → 지난 일정(최근 순)."""
    upcoming, undated, past = [], [], []
    for ev in events:
        d = to_date(ev.get("date"))
        if d is None:
            undated.append(ev)
        elif d >= today:
            upcoming.append(ev)
        else:
            past.append(ev)
    # 같은 날 안에서는 시간 순, 시간 없는 일정은 그날의 끝에
    upcoming.sort(key=lambda e: (e["date"], e.get("time") or "99:99", e.get("id") or 0))
    undated.sort(key=lambda e: e.get("id") or 0, reverse=True)
    past.sort(key=lambda e: (e["date"], e.get("time") or "99:99"), reverse=True)
    return upcoming + undated + past
