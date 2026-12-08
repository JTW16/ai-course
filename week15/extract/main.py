"""이미지 → 젬마4 → 일정 목록 (SPEC 5장)."""
from datetime import date

from .gemma_client import GemmaClient
from .parser import process_events

WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]

PROMPT_TEMPLATE = """너는 메신저 대화 캡처에서 약속·마감 같은 일정을 뽑아 JSON으로 정리하는 도우미다.
오늘은 {today}이다.

첨부한 캡처(여러 장이면 이어진 하나의 대화)를 읽고, 아래 형식의 JSON만 답하라.

{{"events": [{{"title": "팀플 회의", "date": "2026-11-18", "time": "19:00", "place": "강남역", "note": "처음엔 6시였다가 7시로 바뀜"}}]}}

필드 규칙
- title: 짧은 제목. 대화에 없으면 내용으로 짐작해서 쓴다.
- date: "YYYY-MM-DD". 모르면 null.
- time: 24시간제 "HH:MM". 오후 7시는 "19:00". 모르면 null.
- place: 장소 이름. 모르면 null.
- note: 참고할 내용 한 줄. 없으면 "".

지켜야 할 규칙
1. 최종 합의된 내용을 고른다. 중간에 바뀐 시간이나 장소는 마지막 것을 쓴다.
2. "내일", "다음 주 화요일" 같은 상대 날짜는 오늘이 아니라 그 메시지를 보낸 날 기준으로 계산한다. 화면에 날짜 구분선(예: "2026년 11월 16일")이나 "어제" 표시가 있으면 그것을 쓰고, 없으면 오늘 기준으로 한다.
3. 연도가 없으면 오늘 이후로 가장 가까운 날짜의 연도를 쓴다.
4. 화면에 없는 정보는 지어내지 말고 null로 둔다.
5. 일정이 여러 개면 모두 넣는다. 일정이 없으면 {{"events": []}}.
6. 설명 없이 JSON만 답한다."""


def today_text(today=None):
    """예: '2026년 12월 8일 (화), 2026-12-08'"""
    today = today or date.today()
    return (f"{today.year}년 {today.month}월 {today.day}일 "
            f"({WEEKDAYS[today.weekday()]}), {today.isoformat()}")


def build_prompt(today=None):
    return PROMPT_TEMPLATE.format(today=today_text(today))


def extract_schedules(image_bytes_list, today=None, api_key=None, client=None):
    """캡처 이미지 바이트 목록을 받아 검사를 마친 일정 dict 목록을 돌려준다.

    일정이 없으면 []. 실패하면 예외를 그대로 올린다.
      - gemma_client.ImageError: 사진을 열 수 없음
      - gemma_client.GemmaServerError: 서버 접속 실패·오류
      - parser.ParseError: 답에서 JSON을 읽지 못함
    """
    client = client or GemmaClient(api_key=api_key)
    raw_text = client.extract_raw_text(image_bytes_list, build_prompt(today))
    return process_events(raw_text)
