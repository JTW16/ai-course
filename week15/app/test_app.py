"""2~6단계 테스트 (Flask 테스트 클라이언트, 젬마 호출은 가짜 함수로 대체).

실행 (week15 폴더에서): python -m unittest discover -s app
"""
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from app import app, init_db
import logic
from extract.gemma_client import GemmaServerError, ImageError
from extract.parser import ParseError

TODAY = date(2026, 11, 17)  # 화요일


def ev(id_, date_=None, time_=None, title="t", place=None, note=""):
    return {"id": id_, "title": title, "date": date_, "time": time_, "place": place, "note": note}


class TestLogic(unittest.TestCase):
    def test_dday(self):
        self.assertEqual(logic.dday("2026-11-17", TODAY), "D-day")
        self.assertEqual(logic.dday("2026-11-18", TODAY), "D-1")
        self.assertEqual(logic.dday("2026-11-27", TODAY), "D-10")
        self.assertEqual(logic.dday("2026-11-15", TODAY), "D+2")
        self.assertEqual(logic.dday(None, TODAY), "D-?")

    def test_format_date(self):
        self.assertEqual(logic.format_date("2026-11-18"), "11/18 (수)")
        self.assertEqual(logic.format_date(None), "?")

    def test_sort(self):
        events = [
            ev(1, "2026-11-10"),            # 지난
            ev(2, None),                    # 날짜 없음
            ev(3, "2026-11-18", "19:00"),   # 내일
            ev(4, "2026-11-17", None),      # 오늘, 시간 없음
            ev(5, "2026-11-17", "09:00"),   # 오늘 아침
            ev(6, "2026-11-16", "23:00"),   # 어제
            ev(7, None),                    # 날짜 없음 (나중에 저장)
        ]
        order = [e["id"] for e in logic.sort_events(events, TODAY)]
        self.assertEqual(order, [5, 4, 3, 7, 2, 6, 1])

    def test_decorate_flags(self):
        past = logic.decorate(ev(1, "2026-11-10", "10:00"), TODAY)
        self.assertTrue(past["is_past"])
        self.assertFalse(past["incomplete"])
        no_time = logic.decorate(ev(2, "2026-11-20"), TODAY)
        self.assertTrue(no_time["incomplete"])
        self.assertEqual(no_time["time_text"], "?")


class TestCalendarUrl(unittest.TestCase):
    def q(self, url):
        parsed = urlparse(url)
        self.assertEqual(f"{parsed.scheme}://{parsed.netloc}{parsed.path}",
                         "https://calendar.google.com/calendar/render")
        return {k: v[0] for k, v in parse_qs(parsed.query).items()}

    def test_date_and_time_one_hour(self):
        q = self.q(logic.calendar_url(ev(1, "2026-11-18", "19:00", "팀플 회의", "강남역 11번 출구", "7시로 바뀜")))
        self.assertEqual(q["action"], "TEMPLATE")
        self.assertEqual(q["text"], "팀플 회의")
        self.assertEqual(q["dates"], "20261118T190000/20261118T200000")
        self.assertEqual(q["ctz"], "Asia/Seoul")
        self.assertEqual(q["location"], "강남역 11번 출구")
        self.assertEqual(q["details"], "7시로 바뀜")

    def test_late_night_crosses_midnight(self):
        q = self.q(logic.calendar_url(ev(1, "2026-12-31", "23:30")))
        self.assertEqual(q["dates"], "20261231T233000/20270101T003000")

    def test_date_only_all_day(self):
        q = self.q(logic.calendar_url(ev(1, "2026-11-30", None, "과제 마감")))
        self.assertEqual(q["dates"], "20261130/20261201")
        self.assertNotIn("ctz", q)
        self.assertNotIn("location", q)

    def test_no_date_no_link(self):
        self.assertIsNone(logic.calendar_url(ev(1, None, "19:00")))

    def test_special_chars_encoded(self):
        url = logic.calendar_url(ev(1, "2026-11-18", None, "A&B #1 / 회의"))
        self.assertNotIn(" ", url)
        self.assertEqual(self.q(url)["text"], "A&B #1 / 회의")


class AppTestCase(unittest.TestCase):
    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        app.config.update(TESTING=True, DB_PATH=self.db_path)
        init_db()
        self.client = app.test_client()
        self.calls = []
        self.fake_result = []
        self._orig_extract = app.config["EXTRACT_FUNC"]
        app.config["EXTRACT_FUNC"] = self.fake_extract
        self._today = patch.object(logic, "today_kst", return_value=TODAY)
        self._today.start()

    def tearDown(self):
        self._today.stop()
        app.config["EXTRACT_FUNC"] = self._orig_extract
        os.remove(self.db_path)

    def fake_extract(self, images, today):
        self.calls.append((len(images), today))
        if isinstance(self.fake_result, Exception):
            raise self.fake_result
        return [dict(e) for e in self.fake_result]

    def rows(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute("SELECT * FROM events ORDER BY id")]
        conn.close()
        return rows

    def insert(self, **kw):
        e = {"title": "t", "date": None, "time": None, "place": None, "note": ""}
        e.update(kw)
        conn = sqlite3.connect(self.db_path)
        with conn:
            cur = conn.execute("INSERT INTO events (title, date, time, place, note) VALUES (?,?,?,?,?)",
                               (e["title"], e["date"], e["time"], e["place"], e["note"]))
        conn.close()
        return cur.lastrowid

    def post_images(self, path, n=1, name="images"):
        data = {name: [(io.BytesIO(b"img%d" % i), f"cap{i}.png") for i in range(n)]}
        return self.client.post(path, data=data, content_type="multipart/form-data")


class TestSaveFlow(AppTestCase):
    """3단계 + 6단계: 사진 올리기·공유받기, 자동 저장, 오류 처리."""

    EVENTS = [
        {"title": "팀플 회의", "date": "2026-11-18", "time": "19:00", "place": "강남역", "note": ""},
        {"title": "과제 마감", "date": "2026-11-20", "time": None, "place": None, "note": ""},
    ]

    def test_upload_saves_all_and_shows_result(self):
        self.fake_result = self.EVENTS
        resp = self.post_images("/upload", n=3)
        self.assertEqual(resp.status_code, 303)
        self.assertEqual(self.calls, [(3, TODAY)])  # 여러 장이 한 번에, 오늘 날짜와 함께
        self.assertEqual([r["title"] for r in self.rows()], ["팀플 회의", "과제 마감"])
        page = self.client.get(resp.headers["Location"]).get_data(as_text=True)
        self.assertIn("저장했어요", page)
        self.assertIn("팀플 회의", page)
        self.assertIn("11/18 (수)", page)
        self.assertIn("캘린더에 추가", page)

    def test_share_uses_same_function(self):
        self.fake_result = self.EVENTS[:1]
        resp = self.post_images("/share", n=2)
        self.assertEqual(resp.status_code, 303)
        self.assertEqual(self.calls, [(2, TODAY)])
        self.assertEqual(len(self.rows()), 1)

    def test_share_get_redirects_home(self):
        self.assertEqual(self.client.get("/share").status_code, 302)

    def test_no_events_saves_nothing(self):
        self.fake_result = []
        resp = self.post_images("/share")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("일정을 찾지 못했어요", resp.get_data(as_text=True))
        self.assertEqual(self.rows(), [])

    def test_no_file(self):
        resp = self.client.post("/upload", data={}, content_type="multipart/form-data")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("사진이 없어요", resp.get_data(as_text=True))
        self.assertEqual(self.calls, [])

    def test_too_many_images(self):
        resp = self.post_images("/upload", n=11)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("10장까지", resp.get_data(as_text=True))
        self.assertEqual(self.calls, [])

    def test_too_large_upload(self):
        old = app.config["MAX_CONTENT_LENGTH"]
        app.config["MAX_CONTENT_LENGTH"] = 1000
        try:
            data = {"images": [(io.BytesIO(b"x" * 5000), "big.png")]}
            resp = self.client.post("/upload", data=data, content_type="multipart/form-data")
        finally:
            app.config["MAX_CONTENT_LENGTH"] = old
        self.assertEqual(resp.status_code, 413)
        self.assertIn("사진이 너무 커요", resp.get_data(as_text=True))
        self.assertEqual(self.rows(), [])

    def test_errors_show_message_and_save_nothing(self):
        cases = [
            (ImageError("bad"), 400, "사진을 읽지 못했어요"),
            (GemmaServerError("down"), 502, "젬마 서버가 응답하지 않아요"),
            (ParseError("bad json"), 502, "젬마의 답을 이해하지 못했어요"),
        ]
        for exc, status, text in cases:
            with self.subTest(exc=type(exc).__name__):
                self.fake_result = exc
                with self.assertLogs(app.logger, level="ERROR") if status == 502 else _nullctx():
                    resp = self.post_images("/share")
                self.assertEqual(resp.status_code, status)
                self.assertIn(text, resp.get_data(as_text=True))
                self.assertEqual(self.rows(), [])

    def test_real_extract_with_bad_image_and_no_server(self):
        """실제 추출 함수: 이미지가 아니면 서버에 보내기 전에 안내가 나온다."""
        app.config["EXTRACT_FUNC"] = self._orig_extract
        resp = self.post_images("/upload")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("사진을 읽지 못했어요", resp.get_data(as_text=True))


class TestListEditDelete(AppTestCase):
    """4단계 + 5단계: 목록, D-day, 수정·삭제, 캘린더 버튼."""

    def test_list_order_dday_and_past(self):
        self.insert(title="예전 약속", date="2026-11-10", time="10:00")
        self.insert(title="날짜 모름")
        self.insert(title="내일 회의", date="2026-11-18", time="19:00", place="강남역")
        self.insert(title="오늘 마감", date="2026-11-17")
        page = self.client.get("/").get_data(as_text=True)
        pos = [page.index(t) for t in ["오늘 마감", "내일 회의", "날짜 모름", "예전 약속"]]
        self.assertEqual(pos, sorted(pos))
        self.assertIn("D-day", page)
        self.assertIn("D-1", page)
        self.assertIn("D+7", page)
        self.assertIn("D-?", page)
        self.assertIn('class="divider"', page)  # 지난 일정 구분선
        self.assertIn("card past", page)
        self.assertLess(page.index("날짜 모름"), page.index('class="divider"'))

    def test_empty_list(self):
        self.assertIn("아직 저장한 일정이 없어요", self.client.get("/").get_data(as_text=True))

    def test_edit_updates_db(self):
        eid = self.insert(title="팀플", date="2026-11-18", time="18:00", place="강남")
        form = self.client.get(f"/events/{eid}/edit").get_data(as_text=True)
        self.assertIn('value="18:00"', form)
        resp = self.client.post(f"/events/{eid}/edit?next=/result?ids={eid}", data={
            "title": "팀플 회의", "date": "2026-11-19", "time": "19:00", "place": "", "note": "장소 미정"})
        self.assertEqual(resp.status_code, 303)
        self.assertEqual(resp.headers["Location"], f"/result?ids={eid}")
        row = self.rows()[0]
        self.assertEqual((row["title"], row["date"], row["time"], row["place"], row["note"]),
                         ("팀플 회의", "2026-11-19", "19:00", None, "장소 미정"))

    def test_edit_invalid_values_become_null(self):
        eid = self.insert(date="2026-11-18", time="18:00")
        self.client.post(f"/events/{eid}/edit", data={"title": "", "date": "모레", "time": "7시"})
        row = self.rows()[0]
        self.assertEqual((row["title"], row["date"], row["time"]), ("제목 없음", None, None))

    def test_edit_rejects_external_next(self):
        eid = self.insert()
        resp = self.client.post(f"/events/{eid}/edit?next=//evil.example", data={"title": "a"})
        self.assertEqual(resp.headers["Location"], "/")

    def test_delete(self):
        a, b = self.insert(title="A"), self.insert(title="B")
        resp = self.client.post(f"/events/{a}/delete?next=/result?ids={a},{b}")
        self.assertEqual(resp.status_code, 303)
        self.assertEqual([r["title"] for r in self.rows()], ["B"])
        page = self.client.get(resp.headers["Location"]).get_data(as_text=True)
        self.assertNotIn(">A<", page)
        self.assertIn(">B<", page)

    def test_missing_event_404(self):
        self.assertEqual(self.client.get("/events/999/edit").status_code, 404)

    def test_calendar_buttons(self):
        self.insert(title="시간 있음", date="2026-11-18", time="19:00")
        self.insert(title="날짜만", date="2026-11-20")
        self.insert(title="날짜 없음")
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("dates=20261118T190000/20261118T200000", page)
        self.assertIn("dates=20261120/20261121", page)
        self.assertEqual(page.count("data-need-date>"), 1)  # 날짜 없는 일정의 버튼만


class TestPwa(AppTestCase):
    def test_service_worker_at_root(self):
        resp = self.client.get("/service-worker.js")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("javascript", resp.content_type)
        self.assertIn("fetch", resp.get_data(as_text=True))
        resp.close()

    def test_manifest(self):
        resp = self.client.get("/manifest.json")
        m = resp.get_json(force=True)
        resp.close()
        self.assertEqual(m["start_url"], "/")
        self.assertEqual(m["display"], "standalone")
        self.assertEqual(m["share_target"]["action"], "/share")
        self.assertEqual(m["share_target"]["params"]["files"][0]["name"], "images")
        sizes = {i["sizes"] for i in m["icons"]}
        self.assertTrue({"192x192", "512x512"} <= sizes)
        for icon in m["icons"]:
            r = self.client.get(icon["src"])
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.data.startswith(b"\x89PNG"))
            r.close()

    def test_index_registers_sw(self):
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("serviceWorker.register('/service-worker.js')", page)
        self.assertIn('rel="manifest"', page)


class _nullctx:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


if __name__ == "__main__":
    unittest.main()
