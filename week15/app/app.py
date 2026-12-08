"""캡처일정 Flask 앱.

실행: python app/app.py  (README.md 참고)
"""
import os
import sqlite3
import sys

from flask import (Flask, abort, redirect, render_template, request,
                   send_from_directory, url_for)

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)
sys.path.insert(0, os.path.dirname(APP_DIR))  # week15/ → extract 패키지

from extract.gemma_client import GemmaServerError, ImageError  # noqa: E402
from extract.main import extract_schedules  # noqa: E402
from extract.parser import ParseError, clean_date, clean_time  # noqa: E402
import logic  # noqa: E402

MAX_IMAGES = 10
MAX_UPLOAD_MB = 50

app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["DB_PATH"] = os.path.join(APP_DIR, "schedule.db")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
# 테스트에서 젬마 호출을 가짜로 바꿀 수 있게 함수 자체를 설정에 둔다.
app.config["EXTRACT_FUNC"] = extract_schedules


# ---------------------------------------------------------------- DB

def get_db():
    conn = sqlite3.connect(app.config["DB_PATH"])
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                date TEXT,
                time TEXT,
                place TEXT,
                note TEXT NOT NULL DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    conn.close()


def fetch_events(ids=None):
    conn = get_db()
    try:
        if ids is None:
            rows = conn.execute("SELECT * FROM events").fetchall()
        elif not ids:
            rows = []
        else:
            marks = ",".join("?" * len(ids))
            rows = conn.execute(
                f"SELECT * FROM events WHERE id IN ({marks}) ORDER BY id", ids
            ).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def fetch_event(event_id):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
    finally:
        conn.close()
    return dict(row) if row else None


def save_events(events):
    """일정 여러 개를 한 트랜잭션으로 저장하고 새 id 목록을 돌려준다."""
    conn = get_db()
    ids = []
    try:
        with conn:
            for ev in events:
                cur = conn.execute(
                    "INSERT INTO events (title, date, time, place, note) VALUES (?, ?, ?, ?, ?)",
                    (ev["title"], ev["date"], ev["time"], ev["place"], ev["note"] or ""),
                )
                ids.append(cur.lastrowid)
    finally:
        conn.close()
    return ids


# ---------------------------------------------------------------- 추출·저장 (F1~F3, F7)

class UserFacingError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def read_images(files):
    images = []
    for f in files:
        if not f or not f.filename:
            continue
        data = f.read()
        if data:
            images.append(data)
    if not images:
        raise UserFacingError("사진이 없어요. 캡처를 골라 주세요.")
    if len(images) > MAX_IMAGES:
        raise UserFacingError(f"사진은 한 번에 {MAX_IMAGES}장까지 보낼 수 있어요.")
    return images


def extract_and_save(files):
    """/upload와 /share가 함께 쓰는 함수. 저장한 일정 id 목록을 돌려준다.

    실패하면 UserFacingError를 올리고 아무것도 저장하지 않는다.
    """
    images = read_images(files)
    try:
        events = app.config["EXTRACT_FUNC"](images, logic.today_kst())
    except ImageError:
        raise UserFacingError("사진을 읽지 못했어요. 이미지 파일인지 확인해 주세요.")
    except GemmaServerError:
        app.logger.exception("젬마 서버 오류")
        raise UserFacingError("젬마 서버가 응답하지 않아요. 잠시 뒤 다시 시도해 주세요.", 502)
    except ParseError:
        app.logger.exception("젬마 답 해석 실패")
        raise UserFacingError("젬마의 답을 이해하지 못했어요. 다시 시도해 주세요.", 502)
    return save_events(events)


def handle_images():
    try:
        ids = extract_and_save(request.files.getlist("images"))
    except UserFacingError as e:
        return render_template("message.html", title="저장하지 못했어요",
                               message=e.message), e.status
    if not ids:
        return render_template("message.html", title="일정을 찾지 못했어요",
                               message="캡처에서 날짜나 약속을 찾지 못해 아무것도 저장하지 않았어요.")
    # 새로고침해도 다시 저장되지 않게 결과 화면으로 보낸다.
    return redirect(url_for("result", ids=",".join(map(str, ids))), code=303)


@app.route("/upload", methods=["POST"])
def upload():
    return handle_images()


@app.route("/share", methods=["GET", "POST"])
def share():
    if request.method == "GET":  # 공유 화면을 새로고침하거나 주소로 직접 연 경우
        return redirect(url_for("index"))
    return handle_images()


@app.errorhandler(413)
def too_large(_e):
    return render_template("message.html", title="사진이 너무 커요",
                           message=f"한 번에 {MAX_UPLOAD_MB}MB까지 보낼 수 있어요. 장수를 줄여 주세요."), 413


# ---------------------------------------------------------------- 화면 (F3~F5, F8)

def safe_next(default):
    """수정·삭제 뒤 돌아갈 주소. 이 사이트 안의 경로만 허용한다."""
    target = request.values.get("next", "")
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return default


@app.route("/")
def index():
    today = logic.today_kst()
    events = [logic.decorate(e, today) for e in logic.sort_events(fetch_events(), today)]
    return render_template("index.html", events=events)


@app.route("/result")
def result():
    ids = [int(x) for x in request.args.get("ids", "").split(",") if x.strip().isdigit()]
    today = logic.today_kst()
    events = [logic.decorate(e, today) for e in fetch_events(ids)]
    return render_template("result.html", events=events, here=request.full_path)


@app.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
def edit(event_id):
    event = fetch_event(event_id)
    if event is None:
        abort(404)
    back = safe_next(url_for("index"))

    if request.method == "POST":
        form = request.form
        updated = {
            "title": form.get("title", "").strip() or "제목 없음",
            "date": clean_date(form.get("date")),
            "time": clean_time(form.get("time")),
            "place": form.get("place", "").strip() or None,
            "note": form.get("note", "").strip(),
        }
        conn = get_db()
        try:
            with conn:
                conn.execute(
                    "UPDATE events SET title=?, date=?, time=?, place=?, note=? WHERE id=?",
                    (updated["title"], updated["date"], updated["time"],
                     updated["place"], updated["note"], event_id),
                )
        finally:
            conn.close()
        return redirect(back, code=303)

    return render_template("edit.html", event=event, back=back)


@app.route("/events/<int:event_id>/delete", methods=["POST"])
def delete(event_id):
    conn = get_db()
    try:
        with conn:
            conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
    finally:
        conn.close()
    return redirect(safe_next(url_for("index")), code=303)


@app.errorhandler(404)
def not_found(_e):
    return render_template("message.html", title="찾을 수 없어요",
                           message="이미 삭제된 일정이거나 없는 주소예요."), 404


# ---------------------------------------------------------------- PWA (F6)

@app.route("/service-worker.js")
def service_worker():
    # 루트 경로에서 제공해야 서비스 워커가 사이트 전체(/)를 담당한다.
    resp = send_from_directory(app.static_folder, "service-worker.js",
                               mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.route("/manifest.json")
def manifest():
    return send_from_directory(app.static_folder, "manifest.json",
                               mimetype="application/manifest+json")


init_db()

if __name__ == "__main__":
    # debug=True는 ngrok으로 공개될 때 디버거가 노출되므로 끈다.
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=False)
