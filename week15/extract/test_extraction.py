"""1단계 테스트: JSON 파싱, 날짜·시간 검사, 일정 없음, 이미지 변환, 서버 오류.

실행 (week15 폴더에서): python -m unittest discover -s extract -t .
"""
import io
import unittest
from datetime import date
from unittest.mock import MagicMock

from openai import APIConnectionError
from PIL import Image

from extract.gemma_client import GemmaClient, GemmaServerError, ImageError, MAX_SIDE, to_jpeg
from extract.main import build_prompt, extract_schedules, today_text
from extract.parser import (ParseError, parse_gemma_response, process_events,
                            validate_and_clean_event)


def png_bytes(size=(100, 80), mode="RGBA"):
    buf = io.BytesIO()
    Image.new(mode, size, "white").save(buf, format="PNG")
    return buf.getvalue()


class FakeClient:
    def __init__(self, reply):
        self.reply = reply
        self.prompt = None
        self.images = None

    def extract_raw_text(self, image_bytes_list, prompt):
        self.images, self.prompt = image_bytes_list, prompt
        return self.reply


class TestParse(unittest.TestCase):
    def test_code_block(self):
        raw = 'Here:\n```json\n{"events": [{"title": "A", "date": "2026-01-01", "time": "12:00"}]}\n```\n끝'
        self.assertEqual(parse_gemma_response(raw)["events"][0]["title"], "A")

    def test_plain_json(self):
        self.assertEqual(parse_gemma_response('{"events": []}'), {"events": []})

    def test_text_around_json(self):
        raw = '결과입니다 {"events": [{"title": "B", "note": "{괄호}"}]} 이상입니다'
        self.assertEqual(parse_gemma_response(raw)["events"][0]["note"], "{괄호}")

    def test_no_json(self):
        with self.assertRaises(ParseError):
            parse_gemma_response("일정이 없습니다")

    def test_broken_json(self):
        with self.assertRaises(ParseError):
            process_events('{"events": [{"title": }')

    def test_empty_events(self):
        self.assertEqual(process_events('{"events": []}'), [])

    def test_bare_list(self):
        self.assertEqual(len(process_events('[{"title": "C"}]')), 1)

    def test_multiple_events(self):
        raw = '{"events": [{"title": "A", "date": "2026-11-18"}, {"title": "B", "date": "2026-11-20"}]}'
        self.assertEqual([e["title"] for e in process_events(raw)], ["A", "B"])


class TestValidate(unittest.TestCase):
    def test_valid(self):
        ev = validate_and_clean_event({"title": "회의", "date": "2026-12-08", "time": "14:30",
                                       "place": "강남역", "note": "중요"})
        self.assertEqual((ev["date"], ev["time"], ev["place"]), ("2026-12-08", "14:30", "강남역"))

    def test_bad_formats_become_none(self):
        for bad_date in ["26-12-08", "2026/12/08", "2026-02-30", "내일", 20261208]:
            self.assertIsNone(validate_and_clean_event({"date": bad_date})["date"], bad_date)
        for bad_time in ["2:30 PM", "24:00", "12:60", "오후 3시", "1230"]:
            self.assertIsNone(validate_and_clean_event({"time": bad_time})["time"], bad_time)

    def test_single_digit_hour_padded(self):
        self.assertEqual(validate_and_clean_event({"time": "9:05"})["time"], "09:05")

    def test_missing_fields(self):
        ev = validate_and_clean_event({"date": "null", "place": "", "note": None})
        self.assertEqual(ev, {"title": "제목 없음", "date": None, "time": None, "place": None, "note": ""})


class TestPromptAndFlow(unittest.TestCase):
    def test_today_text(self):
        self.assertEqual(today_text(date(2026, 12, 8)), "2026년 12월 8일 (화), 2026-12-08")

    def test_prompt_has_rules(self):
        p = build_prompt(date(2026, 11, 16))
        for word in ["2026-11-16", "최종 합의", "메시지를 보낸 날", "null", "JSON만"]:
            self.assertIn(word, p)

    def test_extract_with_fake_client(self):
        fake = FakeClient('{"events": [{"title": "팀플 회의", "date": "2026-11-18", "time": "7:00 PM", "place": "강남역"}]}')
        events = extract_schedules([b"a", b"b"], date(2026, 11, 16), client=fake)
        self.assertEqual(len(fake.images), 2)
        self.assertEqual(events[0]["date"], "2026-11-18")
        self.assertIsNone(events[0]["time"])  # 형식이 틀리면 null


class TestGemmaClient(unittest.TestCase):
    def test_to_jpeg_converts_and_shrinks(self):
        out = to_jpeg(png_bytes((5000, 1000)))
        img = Image.open(io.BytesIO(out))
        self.assertEqual(img.format, "JPEG")
        self.assertEqual(max(img.size), MAX_SIDE)

    def test_to_jpeg_rejects_non_image(self):
        with self.assertRaises(ImageError):
            to_jpeg(b"not an image")

    def test_request_shape(self):
        client = GemmaClient(api_key="x")
        client.client = MagicMock()
        client.client.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content='{"events": []}'))]
        self.assertEqual(client.extract_raw_text([png_bytes(), png_bytes()], "P"), '{"events": []}')
        kwargs = client.client.chat.completions.create.call_args.kwargs
        self.assertEqual(kwargs["model"], "gemma4")
        parts = kwargs["messages"][0]["content"]
        self.assertEqual([p["type"] for p in parts], ["text", "image_url", "image_url"])
        self.assertTrue(parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))

    def test_connection_error(self):
        client = GemmaClient(api_key="x")
        client.client = MagicMock()
        client.client.chat.completions.create.side_effect = APIConnectionError(request=MagicMock())
        with self.assertRaises(GemmaServerError):
            client.extract_raw_text([png_bytes()], "P")


if __name__ == "__main__":
    unittest.main()
