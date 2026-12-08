"""젬마 답에서 JSON 꺼내기와 값 검사 (SPEC 5-4)."""
import json
import re
from datetime import datetime


class ParseError(ValueError):
    """젬마 답에서 일정 JSON을 읽지 못했을 때."""


_CODE_BLOCK = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def parse_gemma_response(raw_text):
    """답 텍스트에서 JSON 객체를 꺼낸다. 코드 블록과 앞뒤 설명은 무시한다."""
    if not raw_text:
        raise ParseError("빈 답")
    text = raw_text.strip()
    match = _CODE_BLOCK.search(text)
    if match:
        text = match.group(1)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 앞뒤에 설명이 붙은 경우: 첫 '{'부터 마지막 '}'까지
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError as e:
            raise ParseError(f"JSON 해석 실패: {e}") from e
    raise ParseError("답에서 JSON을 찾지 못함")


def _clean_text(value):
    """문자열이 아니거나 비었거나 'null' 같은 값이면 None."""
    if value is None:
        return None
    value = str(value).strip()
    if value.lower() in ("", "null", "none", "?", "없음", "미정"):
        return None
    return value


def clean_date(value):
    value = _clean_text(value)
    if value is None or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:  # 2026-02-30 같은 없는 날짜
        return None
    return value


def clean_time(value):
    value = _clean_text(value)
    if value is None:
        return None
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", value)
    if not m:
        return None
    hour, minute = int(m.group(1)), int(m.group(2))
    if hour > 23 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def validate_and_clean_event(event):
    """일정 하나의 칸을 검사한다. 형식이 틀린 날짜·시간은 None으로 바꾼다."""
    return {
        "title": _clean_text(event.get("title")) or "제목 없음",
        "date": clean_date(event.get("date")),
        "time": clean_time(event.get("time")),
        "place": _clean_text(event.get("place")),
        "note": _clean_text(event.get("note")) or "",
    }


def process_events(raw_text):
    """답 텍스트 → 검사를 마친 일정 목록. 일정이 없으면 []."""
    data = parse_gemma_response(raw_text)
    if isinstance(data, list):  # {"events": ...} 없이 배열만 온 경우
        events = data
    elif isinstance(data, dict):
        events = data.get("events", [])
    else:
        raise ParseError("JSON 형식이 다름")

    if not isinstance(events, list):
        raise ParseError("events가 배열이 아님")

    return [validate_and_clean_event(ev) for ev in events if isinstance(ev, dict)]
